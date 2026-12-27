"""Compact, relevant project context; conversation histories never become task prompts."""
import json
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .agent_manager import Capability
from .database import utcnow


def require_project(db, project_id):
    row = db.execute('SELECT * FROM projects WHERE id=?', (project_id,)).fetchone()
    if row is None:
        raise HTTPException(404, 'Project not found')
    return dict(row)


class ContextInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    key: str = Field(min_length=1, max_length=100, pattern=r'^[a-zA-Z0-9:_-]+$')
    kind: Literal['requirements', 'decision', 'contract']
    summary: str = Field(min_length=1, max_length=800)
    value: dict | list | str
    capabilities: list[Capability] = Field(default_factory=list, max_length=16)

    @field_validator('value')
    @classmethod
    def bound_value(cls, value):
        if len(json.dumps(value, allow_nan=False)) > 8000:
            raise ValueError('Context value must fit within 8000 characters')
        return value


class ProjectContext:
    def put(self, db, project_id, key, kind, summary, value, capabilities=(), source_task_id=None):
        require_project(db, project_id)
        db.execute('''INSERT INTO project_context VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(project_id, key) DO UPDATE SET kind=excluded.kind, summary=excluded.summary,
                   value=excluded.value, capabilities=excluded.capabilities, source_task_id=excluded.source_task_id,
                   updated_at=excluded.updated_at''',
                   (project_id, key, kind, summary[:800], json.dumps(value, allow_nan=False),
                    json.dumps(list(capabilities)), source_task_id, utcnow()))

    def read(self, db, project_id, capability=None, dependencies=()):
        project = require_project(db, project_id)
        entries = [{'key': 'project-requirements', 'kind': 'requirements',
                    'summary': (project['prompt'] or project['description'] or project['name'])[:800]}]
        for row in db.execute('SELECT * FROM project_context WHERE project_id=? ORDER BY updated_at DESC, key', (project_id,)):
            scopes = json.loads(row['capabilities'])
            if capability is not None:
                if row['kind'] == 'task_result' and row['source_task_id'] not in dependencies:
                    continue
                if row['kind'] != 'task_result' and scopes and capability not in scopes:
                    continue
            entry = {'key': row['key'], 'kind': row['kind'], 'summary': row['summary'], 'updated_at': row['updated_at']}
            if row['kind'] != 'requirements' and (capability is None or row['kind'] != 'task_result'):
                entry['value'] = json.loads(row['value'])
            if row['source_task_id']:
                entry['source_task_id'] = row['source_task_id']
            entries.append(entry)
            if len(entries) >= 13:
                break
        return {'project_id': project_id, 'summary': '\n'.join(e['summary'] for e in entries)[:2400], 'entries': entries}
