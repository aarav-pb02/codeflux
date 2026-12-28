from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from .collaboration import CollaborationOptions, create_demo
from .communication import MessageInput, MessageType
from .database import connect
from .project_context import ContextInput, require_project


class MembershipInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    agent_id: str = Field(min_length=1, max_length=100)


class DependenciesInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    depends_on: list[str] = Field(max_length=32)


def communication_router(engine):
    router = APIRouter(prefix='/api')

    @router.get('/projects/{project_id}/agents')
    def members(project_id: str):
        with connect(engine.database) as db:
            require_project(db, project_id)
            return [row['agent_id'] for row in db.execute('SELECT agent_id FROM project_agents WHERE project_id=? ORDER BY agent_id', (project_id,))]

    @router.post('/projects/{project_id}/agents')
    async def join(project_id: str, value: MembershipInput):
        async with engine.lock:
            with connect(engine.database) as db:
                require_project(db, project_id)
                agent = engine.agents.get(db, value.agent_id)
                if agent['provider'] != 'simulated' and not engine.providers.available(agent['provider']):
                    raise HTTPException(409, 'Provider unavailable/unauthenticated; detect providers before adding this agent')
                db.execute('INSERT OR IGNORE INTO project_agents VALUES (?,?)', (project_id, value.agent_id))
        await engine.changed({'type': 'communication.membership', 'project_id': project_id, 'simulated': agent['provider'] == 'simulated'})
        return {'project_id': project_id, 'agent_id': value.agent_id}

    @router.get('/messages')
    def messages(project_id: str = Query(min_length=1), agent_id: str | None = None, type: MessageType | None = None, correlation_id: str | None = None):
        return engine.communication.list(project_id, agent_id, type, correlation_id)

    @router.post('/projects/{project_id}/messages', status_code=201)
    async def send(project_id: str, value: MessageInput):
        if value.type not in ('direct', 'broadcast', 'question', 'reply'):
            raise HTTPException(422, 'User messages may be direct, broadcast, question or reply')
        return await engine.communication.send(project_id, 'user', value)

    @router.get('/communication/waiting')
    def waiting(project_id: str | None = None):
        with connect(engine.database) as db:
            if project_id:
                require_project(db, project_id)
            query = 'SELECT w.*,a.name AS agent_name,p.name AS project_name FROM agent_waits w JOIN projects p ON p.id=w.project_id LEFT JOIN agents a ON a.id=w.agent_id'
            return [dict(row) for row in db.execute(query + (' WHERE w.project_id=?' if project_id else ''), (project_id,) if project_id else ())]

    @router.get('/projects/{project_id}/context')
    def context(project_id: str, agent_id: str | None = None, capability: str | None = None):
        with connect(engine.database) as db:
            if agent_id and agent_id != 'user':
                engine.communication.participant(db, project_id, agent_id)
                agent = engine.agents.get(db, agent_id)
                if capability is None:
                    capability = agent['capabilities'][0]
                elif capability not in agent['capabilities']:
                    raise HTTPException(422, 'Context capability must belong to the selected agent')
            return engine.context.read(db, project_id, capability)

    @router.put('/projects/{project_id}/context')
    async def put_context(project_id: str, value: ContextInput):
        if value.key.startswith('task:') or value.key == 'project-requirements':
            raise HTTPException(422, 'This context key is reserved for persisted requirements or task results')
        async with engine.lock:
            with connect(engine.database) as db:
                engine.context.put(db, project_id, **value.model_dump())
        await engine.changed({'type': 'context.updated', 'project_id': project_id, 'simulated': True})
        return {'project_id': project_id, 'key': value.key}

    @router.patch('/tasks/{task_id}/dependencies')
    async def dependencies(task_id: str, value: DependenciesInput):
        return await engine.dependencies(task_id, value.depends_on)

    @router.post('/collaboration-demo', status_code=201)
    async def demo(options: CollaborationOptions = CollaborationOptions()):
        return await create_demo(engine, options)

    return router
