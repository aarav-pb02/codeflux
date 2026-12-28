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
    first_provider: str = Field(default='codex', pattern='^(codex|claude|antigravity)$')
    second_provider: str = Field(default='codex', pattern='^(codex|claude|antigravity)$')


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
            db.execute('INSERT INTO projects VALUES (?,?,?,?,?,?,?)', (identity, 'Real CLI full-stack collaboration', 'Backend + Frontend split across real CLI agents with explicit Git integration approvals', 'Build a full-stack calculator web app: Backend (API + static host) and Frontend (HTML/CSS/JS UI) built by separate real agents.', 'active', timestamp, timestamp))
            first = engine.agents.save(db, AgentInput(name=f'Backend ({value.first_provider})', provider=value.first_provider, capabilities=['backend']))
            second = engine.agents.save(db, AgentInput(name=f'Frontend ({value.second_provider})', provider=value.second_provider, capabilities=['frontend']))
            db.execute("UPDATE agents SET status='idle' WHERE id IN (?,?)", (first['id'], second['id']))
            db.executemany('INSERT INTO project_agents VALUES (?,?)', [(identity,first['id']),(identity,second['id'])])
        path = Path(tempfile.mkdtemp(prefix='real-', dir=manager.demo_root))
        await manager.git.text(path, 'init', '-b', 'main')
        (path/'README.md').write_text('# Real CLI full-stack collaboration\n\nBackend and Frontend are built by separate real agents and require explicit approval to merge.\n', encoding='utf-8')
        blob = await manager.git.text(path, 'hash-object', '-w', '--no-filters', '--stdin', input=(path/'README.md').read_bytes())
        await manager.git.text(path, 'update-index', '--add', '--cacheinfo', f'100644,{blob},README.md')
        tree = await manager.git.text(path,'write-tree')
        head = await manager.git.text(path,'commit-tree',tree,input=b'Initialize real collaboration repository\n',env={'GIT_AUTHOR_NAME':'Codeflux demo','GIT_AUTHOR_EMAIL':'demo@codeflux.invalid','GIT_COMMITTER_NAME':'Codeflux demo','GIT_COMMITTER_EMAIL':'demo@codeflux.invalid'})
        await manager.git.text(path,'update-ref','refs/heads/main',head,'0'*len(head))
        repository = await manager.authorize(identity, RepositoryInput(path=str(path), authorize=True))
        prompt = f'''Split this full-stack web app cleanly with peer agent {second['id']}. YOUR role is Backend: write ONLY backend_api.py and test_backend.py using plain Python stdlib (http.server, json, pathlib). backend_api.py must serve static files from ./frontend (GET / -> ./frontend/index.html, plus /styles.css and /app.js safely with no path traversal) and expose JSON endpoints GET /api/health and POST /api/calculate accepting {{"a": number, "b": number, "op": "add"|"sub"|"mul"|"div"}} returning {{"result": number}} or 400 JSON {{"error": "..."}} (including zero division). Write unittest tests in test_backend.py. You MUST delegate the Frontend to agent {second['id']} capability frontend: include the exact API routes and JSON request/response contract in the delegation prompt, asking agent {second['id']} to write ONLY frontend/index.html, frontend/styles.css, and frontend/app.js implementing a clean calculator UI calling POST /api/calculate, and to send you a direct message summarizing the UI and any backend contract feedback. Set status=continue and wait_for_message=true after delegating. On your next turn, adjust backend_api.py if needed for full frontend compatibility before completing. Never claim tests ran. Agent {second['id']} must write ONLY frontend/index.html, frontend/styles.css, and frontend/app.js in its own workspace and message agent {first['id']} back. Do not send duplicate delegations. Both branches will be approved and merged together.'''
        with connect(engine.database) as db:
            task = engine._insert(db, TaskInput(title='Real collaboration · Backend API', prompt=prompt, capability='backend',project_id=identity,agent_id=first['id'],execution_provider=value.first_provider,auto_submit=True,real_options={'max_turns':4,'max_tokens':100000,'timeout_seconds':300,'response_timeout':180,'max_delegations':1}))
    engine.wake.set(); await engine.changed()
    return {'project_id':identity,'repository':repository,'agents':[first['id'],second['id']],'task':task,'simulated':False}
