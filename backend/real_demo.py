"""A real-provider collaboration starter; generated code/results are never prefilled."""
from pathlib import Path
import tempfile
from uuid import uuid4
from fastapi import HTTPException
from pydantic import BaseModel, Field
from .agent_manager import AgentInput
from .database import connect, utcnow
from .workspace_manager import RepositoryInput


class RealDemoInput(BaseModel):
    first_provider: str = Field(default='codex', pattern='^(codex|claude)$')
    second_provider: str = Field(default='codex', pattern='^(codex|claude)$')


async def real_demo(engine, value):
    from .scheduler import TaskInput
    await engine.providers.refresh()
    for provider in (value.first_provider, value.second_provider):
        if not engine.providers.available(provider):
            raise HTTPException(409, f'{provider} unavailable/unauthenticated; check Providers and run its supported login')
    manager = engine.workspaces
    if not (await manager.git.available())['available']: raise HTTPException(503, 'Git unavailable')
    async with engine.lock:
        with connect(engine.database) as db:
            if db.execute("SELECT 1 FROM tasks WHERE title LIKE 'Real collaboration%' AND status IN ('queued','running')").fetchone():
                raise HTTPException(409, 'A real collaboration demo is already running')
            identity, timestamp = str(uuid4()), utcnow()
            db.execute('INSERT INTO projects VALUES (?,?,?,?,?,?,?)', (identity, 'Real CLI collaboration', 'Actual authenticated coding, delegated peer review and explicit Git approvals', 'Implement and review a tiny calculator using actual CLI agents.', 'active', timestamp, timestamp))
            first = engine.agents.save(db, AgentInput(name=f'Real builder ({value.first_provider})', provider=value.first_provider, capabilities=['backend']))
            second = engine.agents.save(db, AgentInput(name=f'Real reviewer ({value.second_provider})', provider=value.second_provider, capabilities=['testing']))
            db.execute("UPDATE agents SET status='idle' WHERE id IN (?,?)", (first['id'], second['id']))
            db.executemany('INSERT INTO project_agents VALUES (?,?)', [(identity,first['id']),(identity,second['id'])])
        path = Path(tempfile.mkdtemp(prefix='real-', dir=manager.demo_root))
        await manager.git.text(path, 'init', '-b', 'main')
        (path/'README.md').write_text('# Real CLI calculator collaboration\n\nNo implementation is prefilled. Model-generated contributions require explicit approval.\n', encoding='utf-8')
        blob = await manager.git.text(path, 'hash-object', '-w', '--no-filters', '--stdin', input=(path/'README.md').read_bytes())
        await manager.git.text(path, 'update-index', '--add', '--cacheinfo', f'100644,{blob},README.md')
        tree = await manager.git.text(path,'write-tree')
        head = await manager.git.text(path,'commit-tree',tree,input=b'Initialize real collaboration repository\n',env={'GIT_AUTHOR_NAME':'Codeflux demo','GIT_AUTHOR_EMAIL':'demo@codeflux.invalid','GIT_COMMITTER_NAME':'Codeflux demo','GIT_COMMITTER_EMAIL':'demo@codeflux.invalid'})
        await manager.git.text(path,'update-ref','refs/heads/main',head,'0'*len(head))
        repository = await manager.authorize(identity, RepositoryInput(path=str(path), authorize=True))
        prompt = f'''Implement calculator.py with add(a,b) and divide(a,b) (raise ValueError for zero divisor). Use plain Python, no external libraries. You MUST actually delegate peer review to agent {second['id']} capability testing. In the delegation prompt include your complete generated calculator.py source and request the reviewer create test_calculator.py using unittest covering addition, division and zero division, and send you a direct review containing concrete findings. Write only calculator.py in your workspace. Set status=continue and wait_for_message=true after delegating. On your next turn, use the actual reviewer message to fix any reported issues before completing. Never claim tests ran. The reviewer must write only test_calculator.py in its own workspace and message agent {first['id']} with its review. Complete only after receiving that review. Do not send duplicate delegations. Both contributions will require user approval before integration.'''
        with connect(engine.database) as db:
            task = engine._insert(db, TaskInput(title='Real collaboration · implement and delegate review', prompt=prompt, capability='backend',project_id=identity,agent_id=first['id'],execution_provider=value.first_provider,auto_submit=True,real_options={'max_turns':4,'max_tokens':100000,'timeout_seconds':300,'response_timeout':60,'max_delegations':1}))
    engine.wake.set(); await engine.changed()
    return {'project_id':identity,'repository':repository,'agents':[first['id'],second['id']],'task':task,'simulated':False}
