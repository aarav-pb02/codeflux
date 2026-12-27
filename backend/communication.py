"""Persistent local message bus. Inbox consumption is atomic and at most once per recipient."""
import asyncio
import math
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .database import connect, utcnow
from .project_context import ProjectContext, require_project

MessageType = Literal['direct', 'broadcast', 'question', 'reply', 'progress', 'handoff']


class MessageInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    recipient: str | None = Field(default=None, max_length=100)
    type: MessageType = 'direct'
    content: str = Field(min_length=1, max_length=4000)
    correlation_id: str | None = Field(default=None, max_length=100)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=150)


class CommunicationBus:
    def __init__(self, database, activity):
        self.database, self.activity = database, activity
        self.lock = asyncio.Lock()
        self.wake = asyncio.Event()
        self.inboxes: dict[tuple[str, str], asyncio.Event] = {}
        self.error = None
        self.context = ProjectContext()

    def participant(self, db, project_id, agent_id):
        require_project(db, project_id)
        if agent_id != 'user' and not db.execute('SELECT 1 FROM project_agents WHERE project_id=? AND agent_id=?', (project_id, agent_id)).fetchone():
            raise HTTPException(403, 'Agent is not a member of this project')

    def channel(self, project_id, agent_id, task_id=None, cancelled=None):
        return AgentCommunication(self, project_id, agent_id, task_id, cancelled)

    async def start(self):
        with connect(self.database) as db:
            db.execute('DELETE FROM agent_waits')
        self.worker = asyncio.create_task(self._deliver(), name='conflux-message-bus')
        self.wake.set()

    async def close(self):
        self.worker.cancel()
        await asyncio.gather(self.worker, return_exceptions=True)

    async def send(self, project_id, sender, value: MessageInput):
        async with self.lock:
            with connect(self.database) as db:
                self.participant(db, project_id, sender)
                if value.type == 'broadcast':
                    if value.recipient is not None:
                        raise HTTPException(422, 'Broadcast recipient must be empty')
                elif value.recipient is None:
                    raise HTTPException(422, 'This message type requires a recipient')
                else:
                    self.participant(db, project_id, value.recipient)
                    if value.recipient == sender and value.type != 'handoff':
                        raise HTTPException(422, 'Messages to self are not allowed')
                parent = None
                if value.correlation_id:
                    parent = db.execute('SELECT * FROM messages WHERE id=? AND project_id=?', (value.correlation_id, project_id)).fetchone()
                    if parent is None:
                        raise HTTPException(422, 'Correlation must reference a message in the same project')
                if value.type == 'reply':
                    if parent is None or parent['type'] != 'question' or parent['recipient'] != sender or parent['sender'] != value.recipient:
                        raise HTTPException(422, 'Replies must answer a question addressed to this sender')
                if value.idempotency_key:
                    existing = db.execute('SELECT * FROM messages WHERE project_id=? AND sender=? AND idempotency_key=?', (project_id, sender, value.idempotency_key)).fetchone()
                    if existing:
                        if any(existing[field] != getattr(value, field) for field in ('recipient', 'type', 'content')) or (parent and existing['correlation_id'] != parent['correlation_id']) or (not parent and existing['correlation_id'] != existing['id']):
                            raise HTTPException(409, 'Idempotency key was already used for different message content')
                        self.wake.set()
                        return dict(existing)
                if db.execute('SELECT COUNT(*) FROM messages WHERE project_id=?', (project_id,)).fetchone()[0] >= 10000:
                    raise HTTPException(409, 'Project message limit reached (10000); no automatic message loops are permitted')
                message_id = str(uuid4())
                correlation = parent['correlation_id'] if parent else message_id
                db.execute('INSERT INTO messages (id,project_id,sender,recipient,type,content,timestamp,correlation_id,idempotency_key) VALUES (?,?,?,?,?,?,?,?,?)',
                           (message_id, project_id, sender, value.recipient, value.type, value.content, utcnow(), correlation, value.idempotency_key))
                recipients = [value.recipient] if value.type != 'broadcast' else [r[0] for r in db.execute('SELECT agent_id FROM project_agents WHERE project_id=? AND agent_id!=?', (project_id, sender))]
                if value.type == 'broadcast' and sender != 'user':
                    recipients.append('user')
                db.executemany('INSERT INTO message_deliveries (message_id,agent_id) VALUES (?,?)', [(message_id, recipient) for recipient in recipients])
                result = dict(db.execute('SELECT * FROM messages WHERE id=?', (message_id,)).fetchone())
        self.wake.set()
        await self.activity.publish({'type': 'communication.sent', 'project_id': project_id, 'message_id': message_id, 'simulated': True})
        return result

    async def _deliver(self):
        while True:
            await self.wake.wait()
            self.wake.clear()
            try:
                async with self.lock:
                    with connect(self.database) as db:
                        rows = db.execute('SELECT d.message_id,d.agent_id,m.project_id FROM message_deliveries d JOIN messages m ON m.id=d.message_id WHERE d.delivered_at IS NULL').fetchall()
                        db.execute('UPDATE message_deliveries SET delivered_at=? WHERE delivered_at IS NULL', (utcnow(),))
                    for row in rows:
                        event = self.inboxes.get((row['project_id'], row['agent_id']))
                        if event:
                            event.set()
                self.error = None
                if rows:
                    await self.activity.publish({'type': 'communication.delivered', 'simulated': True})
            except asyncio.CancelledError:
                raise
            except Exception as error:
                self.error = str(error)
                await self.activity.publish({'type': 'communication.error', 'message': str(error), 'simulated': True})

    def list(self, project_id, agent_id=None, message_type=None, correlation_id=None):
        with connect(self.database) as db:
            require_project(db, project_id)
            clauses, args = ['m.project_id=?'], [project_id]
            if agent_id:
                self.participant(db, project_id, agent_id)
                clauses.append('(m.sender=? OR m.recipient=? OR EXISTS (SELECT 1 FROM message_deliveries d WHERE d.message_id=m.id AND d.agent_id=?))')
                args.extend([agent_id] * 3)
            if message_type:
                clauses.append('m.type=?'); args.append(message_type)
            if correlation_id:
                clauses.append('m.correlation_id=?'); args.append(correlation_id)
            return [dict(row) for row in db.execute('SELECT m.* FROM messages m WHERE ' + ' AND '.join(clauses) + ' ORDER BY m.sequence DESC LIMIT 200', args)]

    async def receive(self, project_id, agent_id, timeout=5, types=None, correlation_id=None, sender=None, task_id=None, cancelled=None):
        if not math.isfinite(timeout) or not 0 <= timeout <= 60:
            raise ValueError('Receive timeout must be between 0 and 60 seconds')
        deadline = asyncio.get_running_loop().time() + timeout
        event = self.inboxes.setdefault((project_id, agent_id), asyncio.Event())
        waiting = False
        try:
            while True:
                if cancelled is not None and cancelled.is_set():
                    raise asyncio.CancelledError
                async with self.lock:
                    with connect(self.database) as db:
                        self.participant(db, project_id, agent_id)
                        clauses, args = ['m.project_id=?', 'd.agent_id=?', 'd.delivered_at IS NOT NULL', 'd.consumed_at IS NULL'], [project_id, agent_id]
                        if types:
                            clauses.append('m.type IN (' + ','.join('?' for _ in types) + ')'); args.extend(types)
                        if correlation_id:
                            clauses.append('m.correlation_id=?'); args.append(correlation_id)
                        if sender:
                            clauses.append('m.sender=?'); args.append(sender)
                        row = db.execute('SELECT m.* FROM messages m JOIN message_deliveries d ON d.message_id=m.id WHERE ' + ' AND '.join(clauses) + ' ORDER BY m.sequence LIMIT 1', args).fetchone()
                        if row is not None:
                            db.execute('UPDATE message_deliveries SET consumed_at=? WHERE message_id=? AND agent_id=? AND consumed_at IS NULL', (utcnow(), row['id'], agent_id))
                            return dict(row)
                        remaining = deadline - asyncio.get_running_loop().time()
                        if remaining <= 0:
                            raise TimeoutError('Timed out waiting for a project message')
                        event.clear()
                        if not waiting:
                            db.execute('INSERT INTO agent_waits VALUES (?,?,?,?,?,?) ON CONFLICT(project_id,agent_id) DO UPDATE SET task_id=excluded.task_id,correlation_id=excluded.correlation_id,started_at=excluded.started_at,timeout_seconds=excluded.timeout_seconds',
                                       (project_id, agent_id, task_id, correlation_id, utcnow(), timeout))
                            if task_id:
                                db.execute("UPDATE agents SET status='blocked' WHERE id=? AND status='working'", (agent_id,))
                            waiting = True
                if waiting:
                    await self.activity.publish({'type': 'communication.waiting', 'project_id': project_id, 'simulated': True})
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    raise TimeoutError('Timed out waiting for a project message')
                notified = asyncio.create_task(event.wait())
                stop = asyncio.create_task(cancelled.wait()) if cancelled is not None else None
                watchers = {notified, stop} if stop is not None else {notified}
                try:
                    done, _ = await asyncio.wait(watchers, timeout=remaining, return_when=asyncio.FIRST_COMPLETED)
                    if not done:
                        raise TimeoutError('Timed out waiting for a project message')
                    if stop is not None and stop in done:
                        raise asyncio.CancelledError
                finally:
                    for watcher in watchers:
                        watcher.cancel()
                    await asyncio.gather(*watchers, return_exceptions=True)
        finally:
            if waiting:
                with connect(self.database) as db:
                    db.execute('DELETE FROM agent_waits WHERE project_id=? AND agent_id=?', (project_id, agent_id))
                    if task_id:
                        db.execute("UPDATE agents SET status='working' WHERE id=? AND status='blocked' AND EXISTS (SELECT 1 FROM tasks WHERE id=? AND status='running')", (agent_id, task_id))
                await self.activity.publish({'type': 'communication.resumed', 'project_id': project_id, 'simulated': True})


class AgentCommunication:
    """Bound identity/project interface usable by future provider adapters."""
    def __init__(self, bus, project_id, agent_id, task_id=None, cancelled=None):
        self.bus, self.project_id, self.agent_id = bus, project_id, agent_id
        self.task_id, self.cancelled = task_id, cancelled

    async def send(self, recipient, content, message_type='direct', correlation_id=None, idempotency_key=None):
        return await self.bus.send(self.project_id, self.agent_id, MessageInput(recipient=recipient, content=content, type=message_type, correlation_id=correlation_id, idempotency_key=idempotency_key))

    async def receive(self, timeout=5, types=None, correlation_id=None, sender=None):
        return await self.bus.receive(self.project_id, self.agent_id, timeout, types, correlation_id, sender, self.task_id, self.cancelled)

    async def reply(self, question, content):
        if question['project_id'] != self.project_id:
            raise ValueError('Cannot reply across projects')
        return await self.send(question['sender'], content, 'reply', question['id'], f'reply:{question["id"]}:{self.agent_id}')

    async def request(self, recipient, content, timeout=5):
        question = await self.send(recipient, content, 'question', idempotency_key=f'request:{self.task_id or uuid4()}:{uuid4()}')
        response = await self.receive(timeout, ['reply'], question['correlation_id'], recipient)
        return question, response

    async def put_context(self, key, kind, summary, value, capabilities=()):
        with connect(self.bus.database) as db:
            self.bus.participant(db, self.project_id, self.agent_id)
            self.bus.context.put(db, self.project_id, key, kind, summary, value, capabilities, self.task_id)
        await self.bus.activity.publish({'type': 'context.updated', 'project_id': self.project_id, 'simulated': True})
