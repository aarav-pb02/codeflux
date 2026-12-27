"""Persistent agent configuration. Runtime states are owned by the scheduler."""
import json
from uuid import uuid4
from typing import Annotated, Literal
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator
from .database import utcnow

Capability = Annotated[str, Field(pattern=r'^[a-z][a-z0-9_-]{0,39}$')]
ProviderName = Literal['simulated', 'codex', 'claude', 'antigravity', 'freebuff']


class AgentInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    provider: ProviderName = 'simulated'
    capabilities: list[Capability] = Field(min_length=1, max_length=16)
    enabled: StrictBool = True


class AgentPatch(AgentInput):
    name: str = Field(default=None, min_length=1, max_length=100)
    provider: ProviderName = None
    capabilities: list[Capability] = Field(default=None, min_length=1, max_length=16)
    enabled: StrictBool = None

    @field_validator('name', 'provider', 'capabilities', 'enabled', mode='before')
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError('Field cannot be null')
        return value


def agent_dict(row):
    result = dict(row)
    result['capabilities'] = json.loads(result['capabilities'])
    result['enabled'] = bool(result['enabled'])
    result['simulated'] = result['provider'] == 'simulated'
    return result


class AgentManager:
    def list(self, db):
        return [agent_dict(row) for row in db.execute('SELECT * FROM agents ORDER BY created_at, id')]

    def get(self, db, agent_id):
        row = db.execute('SELECT * FROM agents WHERE id=?', (agent_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Agent not found')
        return agent_dict(row)

    def save(self, db, value: AgentInput, agent_id=None):
        if agent_id and (self.get(db, agent_id)['status'] == 'working' or db.execute("SELECT 1 FROM tasks WHERE agent_id=? AND status='running'", (agent_id,)).fetchone()):
            raise HTTPException(409, 'Cancel the running task before configuring or disabling this agent')
        timestamp = utcnow()
        status = 'disabled' if not value.enabled else 'idle' if value.provider == 'simulated' else 'blocked'
        capabilities = json.dumps(sorted(set(value.capabilities)))
        if agent_id:
            db.execute('UPDATE agents SET name=?, provider=?, capabilities=?, enabled=?, status=?, updated_at=? WHERE id=?',
                       (value.name, value.provider, capabilities, value.enabled, status, timestamp, agent_id))
        else:
            agent_id = str(uuid4())
            db.execute('INSERT INTO agents VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                       (agent_id, value.name, value.provider, capabilities, value.enabled, status, timestamp, timestamp))
        return self.get(db, agent_id)
