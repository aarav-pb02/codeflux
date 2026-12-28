"""Single-process asyncio scheduler with transactional claims and bounded manual retries."""
import asyncio
import json
import logging
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from .agent_manager import AgentInput, AgentManager, Capability
from .database import connect, record_event, utcnow
from .providers import ProviderAdapter, SimulatedProvider
from .collaboration import CollaborationOptions
from .communication import CommunicationBus, MessageInput
from .dependencies import decorate_dependencies, propagate_failures, set_dependencies
from .workspace_manager import WorkspaceManager, FileChange
from .agent_protocol import RealOptions
from .real_providers import ProviderRegistry


class TaskInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, allow_inf_nan=False)
    title: str = Field(min_length=1, max_length=200)
    prompt: str = Field(default='', max_length=20000)
    capability: Capability
    project_id: str | None = Field(default=None, max_length=100)
    agent_id: str | None = Field(default=None, max_length=100)
    duration_seconds: float = Field(default=6, ge=0.2, le=60)
    failure_mode: Literal['none', 'once', 'always'] = 'none'
    max_attempts: int = Field(default=3, ge=1, le=5, strict=True)
    depends_on: list[str] = Field(default_factory=list, max_length=32)
    workflow: Literal['standard', 'calculator_backend', 'calculator_frontend', 'calculator_testing'] = 'standard'
    collaboration: CollaborationOptions = Field(default_factory=CollaborationOptions)
    file_changes: list[FileChange] = Field(default_factory=list, max_length=20)
    auto_submit: StrictBool = False
    execution_provider: str = Field(default='simulated', pattern='^(simulated|codex|claude|antigravity)$')
    real_options: RealOptions = Field(default_factory=RealOptions)


class Assignment(BaseModel):
    model_config = ConfigDict(extra='forbid')
    agent_id: str | None = Field(max_length=100)


def task_dict(row):
    result = dict(row)
    result['result'] = json.loads(result['result']) if result['result'] else None
    result['simulated'] = result.get('execution_provider', 'simulated') == 'simulated'
    if 'real_options' in result:
        result['real_options'] = json.loads(result['real_options'])
    if 'collaboration' in result:
        result['collaboration'] = json.loads(result['collaboration'])
    if 'file_changes' in result:
        result['file_changes'] = json.loads(result['file_changes'])
        result['auto_submit'] = bool(result['auto_submit'])
    return result


class Scheduler:
    concurrency = 4

    def __init__(self, database, bus, authorized_roots=()):
        self.database = database
        self.bus = bus
        self.agents = AgentManager()
        self.provider: ProviderAdapter = SimulatedProvider()
        self.lock = asyncio.Lock()
        self.wake = asyncio.Event()
        self.jobs: dict[str, asyncio.Task] = {}
        self.cancellations: dict[str, asyncio.Event] = {}
        self.stopping = False
        self.error: str | None = None
        self.communication = CommunicationBus(database, bus)
        self.context = self.communication.context
        self.workspaces = WorkspaceManager(database, bus, authorized_roots)
        self.providers = ProviderRegistry(database, self.workspaces.storage)
        self.workspaces.delegate = self.delegate

    def get(self, db, task_id):
        row = db.execute('SELECT * FROM tasks WHERE id=?', (task_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Task not found')
        return decorate_dependencies(db, [task_dict(row)])[0]

    def list(self):
        with connect(self.database) as db:
            return decorate_dependencies(db, [task_dict(row) for row in db.execute('SELECT * FROM tasks ORDER BY created_at DESC, id DESC LIMIT 200')])

    async def start(self):
        await self.providers.refresh()
        with connect(self.database) as db:
            timestamp = utcnow()
            interrupted = db.execute("SELECT id, title, project_id FROM tasks WHERE status='running'").fetchall()
            db.execute("UPDATE tasks SET status='interrupted', error='Server stopped during execution; retry manually', message='Execution interrupted by server stop', finished_at=?, updated_at=? WHERE status='running'", (timestamp, timestamp))
            db.execute("UPDATE task_attempts SET status='interrupted', error='Server stopped during execution; retry manually', finished_at=? WHERE status='running'", (timestamp,))
            db.execute("UPDATE agents SET status=CASE WHEN enabled=0 THEN 'disabled' WHEN provider!='simulated' THEN 'blocked' ELSE 'idle' END, updated_at=? WHERE status IN ('working','blocked')", (timestamp,))
            for task in interrupted:
                record_event(db, 'task.interrupted', f'Recovered interrupted task: {task["title"]}', task['project_id'])
            db.execute("UPDATE provider_runs SET status='interrupted',finished_at=? WHERE status='running'", (timestamp,))
            for name in ('codex', 'claude', 'antigravity'):
                db.execute("UPDATE agents SET status=? WHERE provider=? AND enabled=1 AND status IN ('idle','blocked','failed')", ('idle' if self.providers.available(name) else 'blocked',name))
        await self.workspaces.recover()
        await self.communication.start()
        self.dispatcher = asyncio.create_task(self._loop(), name='conflux-scheduler')
        self.wake.set()

    async def close(self):
        self.stopping = True
        self.dispatcher.cancel()
        for job in tuple(self.jobs.values()):
            job.cancel()
        await asyncio.gather(self.dispatcher, *tuple(self.jobs.values()), return_exceptions=True)
        # A job cancelled before its coroutine starts cannot run its finally block.
        with connect(self.database) as db:
            timestamp = utcnow()
            db.execute("UPDATE tasks SET status='interrupted', error='Server stopped during execution; retry manually', message='Execution interrupted by server stop', finished_at=?, updated_at=? WHERE status='running'", (timestamp, timestamp))
            db.execute("UPDATE task_attempts SET status='interrupted', error='Server stopped during execution; retry manually', finished_at=? WHERE status='running'", (timestamp,))
            db.execute("UPDATE agents SET status=CASE WHEN enabled=0 THEN 'disabled' WHEN provider!='simulated' THEN 'blocked' ELSE 'idle' END, updated_at=? WHERE status IN ('working','blocked')", (timestamp,))
        self.jobs.clear()
        self.cancellations.clear()
        await self.communication.close()

    async def changed(self, event=None):
        await self.bus.publish(event or {'type': 'engine.changed'})

    async def save_agent(self, value, agent_id=None, partial=False):
        async with self.lock:
            with connect(self.database) as db:
                if partial:
                    current = self.agents.get(db, agent_id)
                    value = AgentInput(**{**{key: current[key] for key in AgentInput.model_fields}, **value.model_dump(exclude_unset=True)})
                agent = self.agents.save(db, value, agent_id)
                if value.provider != 'simulated' and value.enabled and self.providers.available(value.provider):
                    db.execute("UPDATE agents SET status='idle' WHERE id=?", (agent['id'],))
                    agent = self.agents.get(db, agent['id'])
                event = record_event(db, 'agent.configured' if agent_id else 'agent.registered', f'{value.provider} agent {agent["name"]} {agent["status"]}')
        self.wake.set()
        await self.changed(event)
        return agent

    def _validate_assignment(self, db, agent_id, capability):
        if agent_id is not None and capability not in self.agents.get(db, agent_id)['capabilities']:
            raise HTTPException(422, 'Assigned agent does not have the required capability')

    def _insert(self, db, value):
        if value.project_id is not None and not db.execute('SELECT 1 FROM projects WHERE id=?', (value.project_id,)).fetchone():
            raise HTTPException(404, 'Project not found')
        self._validate_assignment(db, value.agent_id, value.capability)
        if value.execution_provider != 'simulated':
            if value.project_id is None or not db.execute('SELECT 1 FROM repositories WHERE project_id=?', (value.project_id,)).fetchone():
                raise HTTPException(422, 'Real execution requires an authorized project repository')
            if value.workflow != 'standard' or value.file_changes or value.failure_mode != 'none':
                raise HTTPException(422, 'Real tasks cannot use simulated workflows, scripted file_changes or controlled failures')
            if value.agent_id and self.agents.get(db, value.agent_id)['provider'] != value.execution_provider:
                raise HTTPException(422, 'Assigned agent provider does not match execution_provider')
            for path in value.real_options.context_paths:
                from .safe_files import editable
                editable(path)
        if value.file_changes or value.auto_submit:
            if value.project_id is None or not db.execute('SELECT 1 FROM repositories WHERE project_id=?', (value.project_id,)).fetchone():
                raise HTTPException(422, 'File changes and contribution submission require an authorized project repository')
        if len({item.path.casefold() for item in value.file_changes}) != len(value.file_changes):
            raise HTTPException(422, 'A task may change each file path only once')
        if value.workflow != 'standard':
            expected = value.workflow.removeprefix('calculator_')
            if value.project_id is None or value.agent_id is None or value.capability != ('testing' if expected == 'testing' else expected):
                raise HTTPException(422, 'Calculator workflows require a project, explicit capable agent and matching capability')
            if expected != 'testing' and (not value.collaboration.peer_agent_id or value.collaboration.peer_agent_id == value.agent_id):
                raise HTTPException(422, 'Calculator request/reply requires a distinct project peer agent')
            if value.collaboration.peer_agent_id:
                self.communication.participant(db, value.project_id, value.collaboration.peer_agent_id)
        task_id, timestamp = str(uuid4()), utcnow()
        db.execute('''INSERT INTO tasks (id, project_id, title, prompt, capability, requested_agent_id,
                   status, max_attempts, duration_seconds, failure_mode, created_at, updated_at, message)
                   VALUES (?, ?, ?, ?, ?, ?, 'queued', ?, ?, ?, ?, ?, 'SIMULATED: waiting for a matching available agent')''',
                   (task_id, value.project_id, value.title, value.prompt, value.capability, value.agent_id,
                    value.max_attempts, value.duration_seconds, value.failure_mode, timestamp, timestamp))
        db.execute('UPDATE tasks SET workflow=?, collaboration=? WHERE id=?', (value.workflow, value.collaboration.model_dump_json(), task_id))
        db.execute('UPDATE tasks SET file_changes=?,auto_submit=? WHERE id=?', (json.dumps([item.model_dump() for item in value.file_changes]), value.auto_submit, task_id))
        db.execute('UPDATE tasks SET execution_provider=?,real_options=?,message=? WHERE id=?', (value.execution_provider, value.real_options.model_dump_json(), ('SIMULATED' if value.execution_provider == 'simulated' else f'REAL {value.execution_provider}') + ': waiting for available matching agent', task_id))
        set_dependencies(db, task_id, value.project_id, value.depends_on)
        if value.project_id and value.agent_id:
            db.execute('INSERT OR IGNORE INTO project_agents VALUES (?,?)', (value.project_id, value.agent_id))
        record_event(db, 'task.queued', f'{value.execution_provider}: queued {value.title}', value.project_id)
        return self.get(db, task_id)

    async def delegate(self, parent, value, options):
        async with self.lock:
            with connect(self.database) as db:
                current = self.get(db, parent['id'])
                if current['status'] != 'running' or current['parent_task_id']:
                    raise HTTPException(409, 'Delegation requires a running root task; delegated tasks cannot redelegate')
                count = db.execute('SELECT COUNT(*) FROM tasks WHERE parent_task_id=?', (parent['id'],)).fetchone()[0]
                if count >= options.max_delegations:
                    raise HTTPException(409, 'Persistent delegation limit reached, including prior attempts')
                self.communication.participant(db, parent['project_id'], value.agent_id)
                agent = self.agents.get(db, value.agent_id)
                if agent['id'] == parent['agent_id'] or agent['provider'] == 'simulated' or not agent['enabled']:
                    raise HTTPException(422, 'Delegation requires a different enabled real project agent')
                child = self._insert(db, TaskInput(title=value.title, prompt=value.prompt, capability=value.capability, agent_id=value.agent_id,
                    project_id=parent['project_id'], execution_provider=agent['provider'], max_attempts=1,
                    auto_submit=parent['auto_submit'], real_options=options.model_copy(update={'max_delegations': 0})))
                db.execute('UPDATE tasks SET parent_task_id=? WHERE id=?', (parent['id'], child['id']))
        await self.communication.send(parent['project_id'], parent['agent_id'], MessageInput(recipient=value.agent_id, type='handoff', content=f'Delegated task {child["id"]}: {value.prompt}', idempotency_key=f'delegate:{child["id"]}'))
        self.wake.set(); await self.changed()
        return child['id']

    async def create(self, value: TaskInput):
        async with self.lock:
            with connect(self.database) as db:
                if db.execute("SELECT COUNT(*) FROM tasks WHERE status='queued'").fetchone()[0] >= 1000:
                    raise HTTPException(409, 'Queue limit reached (1000). Cancel or finish existing tasks first')
                task = self._insert(db, value)
        self.wake.set()
        await self.changed()
        return task

    async def demo(self):
        async with self.lock:
            with connect(self.database) as db:
                if db.execute("SELECT 1 FROM tasks WHERE title LIKE 'Demo · %' AND status IN ('queued','running')").fetchone():
                    raise HTTPException(409, 'A simulated demo is already queued or running')
                agents = self.agents.list(db)
                requirements = [('frontend', 'Build dashboard'), ('backend', 'Design API'), ('database', 'Model storage'), ('testing', 'Verify behavior')]

                def allocate(index, used):
                    if index == len(requirements):
                        return []
                    for agent in agents:
                        if agent['id'] not in used and agent['enabled'] and agent['provider'] == 'simulated' and requirements[index][0] in agent['capabilities']:
                            rest = allocate(index + 1, used | {agent['id']})
                            if rest is not None:
                                return [agent, *rest]
                    return None

                assigned = allocate(0, set())
                if assigned is None:
                    raise HTTPException(409, 'Demo requires four distinct enabled simulated agents covering frontend, backend, database and testing')
                values = [TaskInput(title=f'Demo · {title}', capability=capability, agent_id=agent['id'])
                          for (capability, title), agent in zip(requirements, assigned)]
                if db.execute("SELECT COUNT(*) FROM tasks WHERE status='queued'").fetchone()[0] > 996:
                    raise HTTPException(409, 'Demo requires four free queue slots')
                tasks = [self._insert(db, value) for value in values]
        self.wake.set()
        await self.changed()
        return tasks

    async def control(self, task_id, action, agent_id=None):
        async with self.lock:
            with connect(self.database) as db:
                task = self.get(db, task_id)
                timestamp = utcnow()
                if action == 'cancel':
                    if task['status'] not in ('queued', 'running'):
                        raise HTTPException(409, f'Cannot cancel a {task["status"]} task')
                    db.execute("UPDATE tasks SET status='cancelled', message='Cancelled by user', finished_at=?, updated_at=? WHERE id=?", (timestamp, timestamp, task_id))
                    db.execute("UPDATE task_attempts SET status='cancelled', finished_at=? WHERE task_id=? AND status='running'", (timestamp, task_id))
                elif action == 'retry':
                    if task_id in self.jobs:
                        raise HTTPException(409, 'Cancellation is still finishing; retry again shortly')
                    if task['status'] not in ('failed', 'cancelled', 'interrupted'):
                        raise HTTPException(409, 'Only failed, cancelled or interrupted tasks can be retried')
                    if task['attempts'] >= task['max_attempts']:
                        raise HTTPException(409, 'Maximum attempts reached; no automatic retries are performed')
                    if any(dep['status'] in ('failed', 'cancelled', 'interrupted') for dep in task['dependencies']):
                        raise HTTPException(409, 'Complete or retry failed prerequisites before retrying this task')
                    db.execute("UPDATE tasks SET status='queued', progress=0, agent_id=NULL, result=NULL, error=NULL, started_at=NULL, finished_at=NULL, message='Manual retry queued', updated_at=? WHERE id=?", (timestamp, task_id))
                elif action in ('assign', 'start'):
                    if task['status'] != 'queued':
                        raise HTTPException(409, f'Cannot {action} a {task["status"]} task')
                    if action == 'assign':
                        if agent_id and self.agents.get(db, agent_id)['provider'] != task['execution_provider']:
                            raise HTTPException(422, 'Assigned agent provider does not match task execution_provider')
                        self._validate_assignment(db, agent_id, task['capability'])
                        db.execute('UPDATE tasks SET requested_agent_id=?, updated_at=? WHERE id=?', (agent_id, timestamp, task_id))
                        if task['project_id'] and agent_id:
                            db.execute('INSERT OR IGNORE INTO project_agents VALUES (?,?)', (task['project_id'], agent_id))
                event = record_event(db, f'task.{action}', f'{task["execution_provider"]}: {action} {task["title"]}', task['project_id'])
                result = self.get(db, task_id)
            if action == 'cancel' and task_id in self.cancellations:
                self.cancellations[task_id].set()
                if task_id in self.jobs: self.jobs[task_id].cancel()
            cancelled_job = self.jobs.get(task_id) if action == 'cancel' else None
        if cancelled_job is not None:
            await asyncio.gather(cancelled_job, return_exceptions=True)
        self.wake.set()
        await self.changed(event)
        return result

    async def dependencies(self, task_id, prerequisites):
        async with self.lock:
            with connect(self.database) as db:
                task = self.get(db, task_id)
                if task['status'] != 'queued':
                    raise HTTPException(409, 'Only queued task dependencies can be changed')
                set_dependencies(db, task_id, task['project_id'], prerequisites)
                result = self.get(db, task_id)
        self.wake.set()
        await self.changed()
        return result

    async def _loop(self):
        while True:
            await self.wake.wait()
            self.wake.clear()
            try:
                await self._dispatch()
                self.error = None
            except asyncio.CancelledError:
                raise
            except Exception as error:
                self.error = str(error)
                logging.getLogger(__name__).exception('Scheduler dispatch failed')
                await self.changed({'type': 'engine.error', 'message': str(error), 'simulated': True})

    async def _dispatch(self):
        events = []
        claimed = []
        async with self.lock:
            if self.stopping:
                return
            with connect(self.database) as db:
                events.extend(propagate_failures(db))
                agents = self.agents.list(db)
                for row in db.execute("SELECT * FROM tasks WHERE status='queued' ORDER BY created_at, id").fetchall():
                    if len(self.jobs) + len(claimed) >= self.concurrency:
                        break
                    task = self.get(db, row['id'])
                    if task['id'] in self.jobs:
                        continue
                    if any(dep['status'] != 'completed' for dep in task['dependencies']):
                        db.execute("UPDATE tasks SET message='Waiting for prerequisites' WHERE id=?", (task['id'],))
                        continue
                    agent = next((a for a in agents if a['enabled'] and a['status'] in ('idle', 'failed')
                                  and a['provider'] == task['execution_provider'] and (self.provider.availability()[0] if a['provider'] == 'simulated' else self.providers.available(a['provider']))
                                  and task['capability'] in a['capabilities']
                                  and (not task['requested_agent_id'] or a['id'] == task['requested_agent_id'])), None)
                    if agent is None:
                        continue
                    timestamp = utcnow()
                    claim = db.execute("UPDATE tasks SET status='running', agent_id=?, attempts=attempts+1, started_at=?, updated_at=?, message=? WHERE id=? AND status='queued' AND attempts<max_attempts",
                                       (agent['id'], timestamp, timestamp, ('SIMULATED' if task['simulated'] else 'REAL '+task['execution_provider'])+': starting', task['id']))
                    if not claim.rowcount:
                        continue
                    db.execute("UPDATE agents SET status='working', updated_at=? WHERE id=?", (timestamp, agent['id']))
                    if task['project_id']:
                        db.execute('INSERT OR IGNORE INTO project_agents VALUES (?,?)', (task['project_id'], agent['id']))
                    agent['status'] = 'working'
                    task = self.get(db, task['id'])
                    db.execute("INSERT INTO task_attempts (task_id, attempt, agent_id, status, started_at) VALUES (?, ?, ?, 'running', ?)",
                               (task['id'], task['attempts'], agent['id'], timestamp))
                    events.append(record_event(db, 'task.started', f'{"SIMULATED" if task["simulated"] else "REAL " + task["execution_provider"]}: {agent["name"]} started {task["title"]}', task['project_id']))
                    claimed.append(task)
            # Start only after every claim and audit entry committed successfully.
            for task in claimed:
                self.cancellations[task['id']] = asyncio.Event()
                self.jobs[task['id']] = asyncio.create_task(self._run(task), name=f'simulated-{task["id"]}')
        for event in events:
            await self.changed(event)

    async def _run(self, task):
        task_id = task['id']
        channel = self.communication.channel(task['project_id'], task['agent_id'], task_id, self.cancellations[task_id]) if task['project_id'] else None
        progress_root = None
        progress_sequence = 0
        workspace = None

        async def progress(value, message):
            nonlocal progress_root, progress_sequence
            progress_sequence += 1
            async with self.lock:
                with connect(self.database) as db:
                    updated = db.execute("UPDATE tasks SET progress=?, message=?, updated_at=? WHERE id=? AND status='running' AND attempts=?",
                                         (value, message, utcnow(), task_id, task['attempts']))
                    if not updated.rowcount:
                        raise asyncio.CancelledError
            await self.changed({'type': 'task.progress', 'task_id': task_id, 'progress': value, 'simulated': task['simulated']})
            if channel is not None:
                posted = await channel.send('user', f'{task["title"]}: {value}% — {message}', 'progress', progress_root, f'progress:{task_id}:{task["attempts"]}:{value if task["simulated"] else progress_sequence}')
                progress_root = posted['correlation_id']

        status, result, error = 'completed', None, None
        try:
            workspace = await self.workspaces.create(task)
            if self.cancellations[task_id].is_set():
                raise asyncio.CancelledError
            context = {'entries': [], 'handoffs': [], 'prerequisite_results': []}
            if channel is not None:
                with connect(self.database) as db:
                    context.update(self.context.read(db, task['project_id'], task['capability'], task['depends_on']))
                    prerequisites = [self.get(db, prerequisite) for prerequisite in task['depends_on']]
                for prerequisite in prerequisites:
                    handed = await self.communication.send(task['project_id'], prerequisite['agent_id'], MessageInput(recipient=task['agent_id'], type='handoff', content=json.dumps({'task_id': prerequisite['id'], 'summary': prerequisite['result']['summary'][:700], 'context_key': f'task:{prerequisite["id"]}'}, ensure_ascii=False), idempotency_key=f'handoff:{prerequisite["id"]}:{task_id}:{task["attempts"]}'))
                    context['handoffs'].append(await channel.receive(3, ['handoff'], handed['correlation_id']))
                    keys = ('summary', 'contract', 'used_contract', 'request', 'preview_result', 'validation', 'capability')
                    context['prerequisite_results'].append({'id': prerequisite['id'], 'result': {key: prerequisite['result'][key] for key in keys if key in prerequisite['result']}})
            selected = self.provider if task['simulated'] else self.providers
            result = await selected.execute(task, progress, self.cancellations[task_id], communication=channel, context=context, workspace=workspace)
        except asyncio.CancelledError:
            status = 'interrupted' if self.stopping else 'cancelled'
            error = 'Server stopped during execution; retry manually' if self.stopping else None
        except Exception as failure:
            from .real_process import redact
            status, error = 'failed', redact(str(failure) or type(failure).__name__)
        finally:
            if workspace is not None:
                try:
                    await self.workspaces.mark_task(workspace.id, status, error)
                except Exception as failure:
                    status, error = 'failed', f'Workspace finalization failed; worktree retained: {failure}'
            async with self.lock:
                with connect(self.database) as db:
                    current = self.get(db, task_id)
                    if current['status'] == 'running' and current['attempts'] == task['attempts']:
                        timestamp = utcnow()
                        encoded = json.dumps(result) if result is not None else None
                        db.execute('UPDATE tasks SET status=?, result=?, error=?, message=?, finished_at=?, updated_at=? WHERE id=?',
                                   (status, encoded, error, f'{"SIMULATED" if task["simulated"] else "REAL " + task["execution_provider"]}: {status}', timestamp, timestamp, task_id))
                        db.execute('UPDATE task_attempts SET status=?, result=?, error=?, finished_at=? WHERE task_id=? AND attempt=?',
                                   (status, encoded, error, timestamp, task_id, task['attempts']))
                        if status == 'completed' and current['project_id']:
                            self.context.put(db, current['project_id'], f'task:{task_id}', 'task_result', result['summary'], {'summary': result['summary']}, [task['capability']], task_id)
                        record_event(db, f'task.{status}', f'{"SIMULATED" if task["simulated"] else "REAL " + task["execution_provider"]}: {task["title"]} {status}' + (f': {error}' if error else ''), task['project_id'])
                    db.execute("UPDATE agents SET status=?, updated_at=? WHERE id=? AND status IN ('working','blocked')",
                               ('failed' if status == 'failed' else 'idle', utcnow(), task['agent_id']))
                self.jobs.pop(task_id, None)
                self.cancellations.pop(task_id, None)
            self.wake.set()
            await self.changed()
