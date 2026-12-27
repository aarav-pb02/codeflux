from fastapi import APIRouter, HTTPException

from .agent_manager import AgentInput, AgentPatch
from .database import connect
from .providers import provider_availability
from .scheduler import Assignment, TaskInput, task_dict


def engine_router(engine):
    router = APIRouter(prefix='/api')

    @router.get('/providers')
    def providers():
        return provider_availability()

    @router.get('/agents')
    def agents():
        with connect(engine.database) as db:
            return engine.agents.list(db)

    @router.post('/agents', status_code=201)
    async def register(value: AgentInput):
        return await engine.save_agent(value)

    @router.patch('/agents/{agent_id}')
    async def configure(agent_id: str, value: AgentPatch):
        if not value.model_fields_set:
            raise HTTPException(422, 'Provide at least one agent field')
        return await engine.save_agent(value, agent_id, partial=True)

    @router.get('/tasks')
    def tasks():
        return engine.list()

    @router.post('/tasks', status_code=201)
    async def create(value: TaskInput):
        return await engine.create(value)

    @router.post('/demo', status_code=201)
    async def demo():
        return await engine.demo()

    @router.get('/tasks/{task_id}')
    def task(task_id: str):
        with connect(engine.database) as db:
            result = engine.get(db, task_id)
            result['history'] = []
            for row in db.execute('SELECT * FROM task_attempts WHERE task_id=? ORDER BY attempt', (task_id,)):
                result['history'].append(task_dict(row))
            return result

    @router.patch('/tasks/{task_id}/assignment')
    async def assign(task_id: str, value: Assignment):
        return await engine.control(task_id, 'assign', value.agent_id)

    @router.post('/tasks/{task_id}/start')
    async def start(task_id: str):
        return await engine.control(task_id, 'start')

    @router.post('/tasks/{task_id}/cancel')
    async def cancel(task_id: str):
        return await engine.control(task_id, 'cancel')

    @router.post('/tasks/{task_id}/retry')
    async def retry(task_id: str):
        return await engine.control(task_id, 'retry')

    return router
