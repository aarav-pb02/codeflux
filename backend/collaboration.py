"""Calculator simulation whose contract and handoffs flow through the durable bus."""
import asyncio
import json
import math
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .database import connect, utcnow

Operation = Literal['add', 'subtract', 'multiply', 'divide']


class CollaborationOptions(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    peer_agent_id: str | None = Field(default=None, max_length=100)
    timeout_seconds: float = Field(default=5, ge=0.05, le=30)
    response_delay: float = Field(default=0.6, ge=0, le=3)
    endpoint: str = Field(default='/api/calculate', pattern=r'^/api/[a-zA-Z0-9/_-]{1,80}$')
    operation: Operation = 'add'
    a: float = 7
    b: float = 3


def calculate(operation, a, b):
    if operation == 'add':
        result = a + b
    elif operation == 'subtract':
        result = a - b
    elif operation == 'multiply':
        result = a * b
    elif operation == 'divide' and b != 0:
        result = a / b
    else:
        raise ValueError('Division by zero or unsupported calculator operation')
    if not math.isfinite(result):
        raise ValueError('Calculator result must be finite')
    return result


async def delay(seconds, cancelled):
    try:
        await asyncio.wait_for(cancelled.wait(), timeout=seconds)
        raise asyncio.CancelledError
    except asyncio.TimeoutError:
        pass


async def execute_collaboration(task, communication, context, cancelled, progress):
    workflow = task.get('workflow', 'standard')
    if workflow == 'standard':
        return {}
    if communication is None:
        raise ValueError('Collaboration requires a project-scoped agent channel')
    options = task['collaboration']
    peer = options.get('peer_agent_id')
    if workflow == 'calculator_backend':
        await progress(5, 'SIMULATED: defining calculator contract from shared context')
        settings = next((entry.get('value', {}) for entry in context['entries'] if entry['key'] == 'calculator-settings'), {})
        contract = {'endpoint': settings.get('endpoint', options['endpoint']), 'method': 'POST',
                    'operations': ['add', 'subtract', 'multiply', 'divide'],
                    'request': {'operation': 'string', 'a': 'number', 'b': 'number'}, 'response': {'result': 'number'}}
        await communication.put_context('calculator-api', 'contract', f'Calculator API: POST {contract["endpoint"]}', contract, ['frontend', 'backend', 'testing'])
        question = await communication.receive(options['timeout_seconds'], ['question'], sender=peer)
        await delay(options['response_delay'], cancelled)
        reply = await communication.reply(question, json.dumps(contract))
        return {'contract': contract, 'question_id': question['id'], 'reply_id': reply['id']}
    if workflow == 'calculator_frontend':
        await progress(5, 'SIMULATED: requesting API contract from backend agent')
        question, reply = await communication.request(peer, json.dumps({'request': 'calculator_contract', 'operation': options['operation']}), options['timeout_seconds'])
        contract = json.loads(reply['content'])
        if contract.get('method') != 'POST' or not isinstance(contract.get('endpoint'), str) or options['operation'] not in contract.get('operations', []):
            raise ValueError('Received calculator contract does not support the requested operation')
        payload = {'operation': options['operation'], 'a': options['a'], 'b': options['b']}
        return {'used_contract': contract, 'question_id': question['id'], 'reply_id': reply['id'],
                'request': {'url': contract['endpoint'], 'method': contract['method'], 'body': payload},
                'preview_result': calculate(**payload), 'note': 'Frontend request is derived from the received reply, not a real HTTP calculator.'}
    results = context.get('prerequisite_results', [])
    backend = next((item['result'] for item in results if item['result'] and 'contract' in item['result']), None)
    frontend = next((item['result'] for item in results if item['result'] and 'used_contract' in item['result']), None)
    if not backend or not frontend or len(context.get('handoffs', [])) != len(task['depends_on']):
        raise ValueError('Testing requires completed backend/frontend results and delivered prerequisite handoffs')
    payload = frontend['request']['body']
    if frontend['used_contract'] != backend['contract'] or frontend['request']['url'] != backend['contract']['endpoint'] or frontend['preview_result'] != calculate(**payload):
        raise ValueError('Calculator validation failed: received contract or result does not match prerequisite results')
    return {'validation': {'passed': True, 'expected': calculate(**payload), 'actual': frontend['preview_result'], 'endpoint': frontend['request']['url']},
            'validated_task_ids': [item['id'] for item in results], 'handoff_message_ids': [message['id'] for message in context['handoffs']]}


async def create_demo(engine, options: CollaborationOptions):
    from .scheduler import TaskInput
    from uuid import uuid4

    async with engine.lock:
        with connect(engine.database) as db:
            if db.execute("SELECT 1 FROM tasks WHERE workflow!='standard' AND status IN ('queued','running')").fetchone():
                raise HTTPException(409, 'A calculator collaboration demo is already active')
            if db.execute("SELECT COUNT(*) FROM tasks WHERE status='queued'").fetchone()[0] > 997:
                raise HTTPException(409, 'Collaboration demo requires three free queue slots')
            agents = engine.agents.list(db)
            chosen = {}
            for capability in ('backend', 'frontend', 'testing'):
                agent = next((a for a in agents if a['enabled'] and a['provider'] == 'simulated' and capability in a['capabilities'] and a['id'] not in chosen.values()), None)
                if agent is None:
                    raise HTTPException(409, 'Calculator demo requires distinct enabled simulated backend, frontend and testing agents')
                chosen[capability] = agent['id']
            project_id, timestamp = str(uuid4()), utcnow()
            db.execute('INSERT INTO projects VALUES (?,?,?,?,?,?,?)', (project_id, 'Simulated calculator collaboration', 'Phase 3: actual project-scoped messages and dependencies', 'Define a calculator contract, request it through the message bus, and validate the derived request and result.', 'active', timestamp, timestamp))
            db.executemany('INSERT INTO project_agents VALUES (?,?)', [(project_id, agent) for agent in chosen.values()])
            engine.context.put(db, project_id, 'calculator-settings', 'decision', f'Use {options.endpoint} for calculator requests', {'endpoint': options.endpoint}, ['backend'])
            backend_options = options.model_copy(update={'peer_agent_id': chosen['frontend']})
            frontend_options = options.model_copy(update={'peer_agent_id': chosen['backend']})
            backend = engine._insert(db, TaskInput(title='Calculator · define backend contract', capability='backend', project_id=project_id, agent_id=chosen['backend'], workflow='calculator_backend', collaboration=backend_options, duration_seconds=0.6))
            frontend = engine._insert(db, TaskInput(title='Calculator · consume received contract', capability='frontend', project_id=project_id, agent_id=chosen['frontend'], workflow='calculator_frontend', collaboration=frontend_options, duration_seconds=0.6))
            testing = engine._insert(db, TaskInput(title='Calculator · validate both results', capability='testing', project_id=project_id, agent_id=chosen['testing'], workflow='calculator_testing', depends_on=[backend['id'], frontend['id']], duration_seconds=0.4))
    engine.wake.set()
    await engine.changed({'type': 'collaboration.created', 'project_id': project_id, 'simulated': True})
    return {'project_id': project_id, 'tasks': [backend, frontend, testing]}
