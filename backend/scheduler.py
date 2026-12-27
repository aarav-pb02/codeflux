"""Single-process asyncio scheduler with transactional claims and bounded manual retries."""
import asyncio
import json
import logging
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .agent_manager import AgentInput, AgentManager, Capability
from .database import connect, record_event, utcnow
from .providers import ProviderAdapter, SimulatedProvider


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


class Assignment(BaseModel):
    model_config = ConfigDict(extra='forbid')
    agent_id: str | None = Field(max_length=100)


def task_dict(row):
    result = dict(row)
    result['result'] = json.loads(result['result']) if result['result'] else None
    result['simulated'] = True
    return result


class Scheduler:
    concurrency = 4

    def __init__(self, database, bus):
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

    def get(self, db, task_id):
        row = db.execute('SELECT * FROM tasks WHERE id=?', (task_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Task not found')
        return task_dict(row)

    def list(self):
        with connect(self.database) as db:
            return [task_dict(row) for row in db.execute('SELECT * FROM tasks ORDER BY created_at DESC, id DESC LIMIT 200')]

    async def start(self):
        with connect(self.database) as db:
            timestamp = utcnow()
            interrupted = db.execute("SELECT id, title, project_id FROM tasks WHERE status='running'").fetchall()
            db.execute("UPDATE tasks SET status='interrupted', error='Server stopped during simulation; retry manually', message='SIMULATED: interrupted by server stop', finished_at=?, updated_at=? WHERE status='running'", (timestamp, timestamp))
            db.execute("UPDATE task_attempts SET status='interrupted', error='Server stopped during simulation; retry manually', finished_at=? WHERE status='running'", (timestamp,))
            db.execute("UPDATE agents SET status=CASE WHEN enabled=0 THEN 'disabled' WHEN provider!='simulated' THEN 'blocked' ELSE 'idle' END, updated_at=? WHERE status='working'", (timestamp,))
            for task in interrupted:
                record_event(db, 'task.interrupted', f'SIMULATED: recovered interrupted task: {task["title"]}', task['project_id'])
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
            db.execute("UPDATE tasks SET status='interrupted', error='Server stopped during simulation; retry manually', message='SIMULATED: interrupted by server stop', finished_at=?, updated_at=? WHERE status='running'", (timestamp, timestamp))
            db.execute("UPDATE task_attempts SET status='interrupted', error='Server stopped during simulation; retry manually', finished_at=? WHERE status='running'", (timestamp,))
            db.execute("UPDATE agents SET status='idle', updated_at=? WHERE status='working'", (timestamp,))
        self.jobs.clear()
        self.cancellations.clear()

    async def changed(self, event=None):
        await self.bus.publish(event or {'type': 'engine.changed', 'simulated': True})

    async def save_agent(self, value, agent_id=None, partial=False):
        async with self.lock:
            with connect(self.database) as db:
                if partial:
                    current = self.agents.get(db, agent_id)
                    value = AgentInput(**{**{key: current[key] for key in AgentInput.model_fields}, **value.model_dump(exclude_unset=True)})
                agent = self.agents.save(db, value, agent_id)
                event = record_event(db, 'agent.configured' if agent_id else 'agent.registered', f'SIMULATED engine: agent {agent["name"]} {agent["status"]}')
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
        task_id, timestamp = str(uuid4()), utcnow()
        db.execute('''INSERT INTO tasks (id, project_id, title, prompt, capability, requested_agent_id,
                   status, max_attempts, duration_seconds, failure_mode, created_at, updated_at, message)
                   VALUES (?, ?, ?, ?, ?, ?, 'queued', ?, ?, ?, ?, ?, 'SIMULATED: waiting for a matching available agent')''',
                   (task_id, value.project_id, value.title, value.prompt, value.capability, value.agent_id,
                    value.max_attempts, value.duration_seconds, value.failure_mode, timestamp, timestamp))
        record_event(db, 'task.queued', f'SIMULATED: queued {value.title}', value.project_id)
        return self.get(db, task_id)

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
                    db.execute("UPDATE tasks SET status='cancelled', message='SIMULATED: cancelled by user', finished_at=?, updated_at=? WHERE id=?", (timestamp, timestamp, task_id))
                    db.execute("UPDATE task_attempts SET status='cancelled', finished_at=? WHERE task_id=? AND status='running'", (timestamp, task_id))
                elif action == 'retry':
                    if task_id in self.jobs:
                        raise HTTPException(409, 'Cancellation is still finishing; retry again shortly')
                    if task['status'] not in ('failed', 'cancelled', 'interrupted'):
                        raise HTTPException(409, 'Only failed, cancelled or interrupted tasks can be retried')
                    if task['attempts'] >= task['max_attempts']:
                        raise HTTPException(409, 'Maximum attempts reached; no automatic retries are performed')
                    db.execute("UPDATE tasks SET status='queued', progress=0, agent_id=NULL, result=NULL, error=NULL, started_at=NULL, finished_at=NULL, message='SIMULATED: manual retry queued', updated_at=? WHERE id=?", (timestamp, task_id))
                elif action in ('assign', 'start'):
                    if task['status'] != 'queued':
                        raise HTTPException(409, f'Cannot {action} a {task["status"]} task')
                    if action == 'assign':
                        self._validate_assignment(db, agent_id, task['capability'])
                        db.execute('UPDATE tasks SET requested_agent_id=?, updated_at=? WHERE id=?', (agent_id, timestamp, task_id))
                event = record_event(db, f'task.{action}', f'SIMULATED: {action} {task["title"]}', task['project_id'])
                result = self.get(db, task_id)
            if action == 'cancel' and task_id in self.cancellations:
                await self.provider.cancel(self.cancellations[task_id])
            cancelled_job = self.jobs.get(task_id) if action == 'cancel' else None
        if cancelled_job is not None:
            await asyncio.gather(cancelled_job, return_exceptions=True)
        self.wake.set()
        await self.changed(event)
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
                agents = self.agents.list(db)
                for row in db.execute("SELECT * FROM tasks WHERE status='queued' ORDER BY created_at, id").fetchall():
                    if len(self.jobs) + len(claimed) >= self.concurrency:
                        break
                    task = task_dict(row)
                    if task['id'] in self.jobs:
                        continue
                    agent = next((a for a in agents if a['enabled'] and a['status'] in ('idle', 'failed')
                                  and a['provider'] == 'simulated' and self.provider.availability()[0]
                                  and task['capability'] in a['capabilities']
                                  and (not task['requested_agent_id'] or a['id'] == task['requested_agent_id'])), None)
                    if agent is None:
                        continue
                    timestamp = utcnow()
                    claim = db.execute("UPDATE tasks SET status='running', agent_id=?, attempts=attempts+1, started_at=?, updated_at=?, message='SIMULATED: starting' WHERE id=? AND status='queued' AND attempts<max_attempts",
                                       (agent['id'], timestamp, timestamp, task['id']))
                    if not claim.rowcount:
                        continue
                    db.execute("UPDATE agents SET status='working', updated_at=? WHERE id=?", (timestamp, agent['id']))
                    agent['status'] = 'working'
                    task = self.get(db, task['id'])
                    db.execute("INSERT INTO task_attempts (task_id, attempt, agent_id, status, started_at) VALUES (?, ?, ?, 'running', ?)",
                               (task['id'], task['attempts'], agent['id'], timestamp))
                    events.append(record_event(db, 'task.started', f'SIMULATED: {agent["name"]} started {task["title"]}', task['project_id']))
                    claimed.append(task)
            # Start only after every claim and audit entry committed successfully.
            for task in claimed:
                self.cancellations[task['id']] = asyncio.Event()
                self.jobs[task['id']] = asyncio.create_task(self._run(task), name=f'simulated-{task["id"]}')
        for event in events:
            await self.changed(event)

    async def _run(self, task):
        task_id = task['id']

        async def progress(value, message):
            async with self.lock:
                with connect(self.database) as db:
                    updated = db.execute("UPDATE tasks SET progress=?, message=?, updated_at=? WHERE id=? AND status='running' AND attempts=?",
                                         (value, message, utcnow(), task_id, task['attempts']))
                    if not updated.rowcount:
                        raise asyncio.CancelledError
            await self.changed({'type': 'task.progress', 'task_id': task_id, 'progress': value, 'simulated': True})

        status, result, error = 'completed', None, None
        try:
            result = await self.provider.execute(task, progress, self.cancellations[task_id])
        except asyncio.CancelledError:
            status = 'interrupted' if self.stopping else 'cancelled'
            error = 'Server stopped during simulation; retry manually' if self.stopping else None
        except Exception as failure:
            status, error = 'failed', str(failure)
        finally:
            async with self.lock:
                with connect(self.database) as db:
                    current = self.get(db, task_id)
                    if current['status'] == 'running' and current['attempts'] == task['attempts']:
                        timestamp = utcnow()
                        encoded = json.dumps(result) if result is not None else None
                        db.execute('UPDATE tasks SET status=?, result=?, error=?, message=?, finished_at=?, updated_at=? WHERE id=?',
                                   (status, encoded, error, f'SIMULATED: {status}', timestamp, timestamp, task_id))
                        db.execute('UPDATE task_attempts SET status=?, result=?, error=?, finished_at=? WHERE task_id=? AND attempt=?',
                                   (status, encoded, error, timestamp, task_id, task['attempts']))
                        record_event(db, f'task.{status}', f'SIMULATED: {task["title"]} {status}' + (f': {error}' if error else ''), task['project_id'])
                    db.execute("UPDATE agents SET status=?, updated_at=? WHERE id=? AND status='working'",
                               ('failed' if status == 'failed' else 'idle', utcnow(), task['agent_id']))
                self.jobs.pop(task_id, None)
                self.cancellations.pop(task_id, None)
            self.wake.set()
            await self.changed()
