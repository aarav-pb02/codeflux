"""Actual local Git demo. Verification executes only a structurally verified fixed demo function."""
import ast
import json
from pathlib import Path
import tempfile
from uuid import uuid4

from fastapi import HTTPException

from .collaboration import CollaborationOptions
from .database import connect, utcnow
from .safe_files import SafeFiles
from .workspace_manager import RepositoryInput, object_id

CALCULATOR = '''def calculate(operation, a, b):
    if operation == "add":
        return a + b
    if operation == "subtract":
        return a - b
    if operation == "multiply":
        return a * b
    if operation == "divide" and b != 0:
        return a / b
    raise ValueError("Unsupported operation or division by zero")
'''


async def create_workspace_demo(engine):
    from .scheduler import TaskInput
    manager = engine.workspaces
    async with engine.lock:
        available = await manager.git.available()
        if not available['available']:
            raise HTTPException(503, available['error'])
        with connect(engine.database) as db:
            if db.execute("SELECT 1 FROM tasks t JOIN repositories r ON r.project_id=t.project_id WHERE r.is_demo=1 AND t.status IN ('queued','running')").fetchone():
                raise HTTPException(409, 'A Git workspace demo is already running')
            agents = engine.agents.list(db)
            pair = next(((a, b) for a in agents for b in agents if a['id'] != b['id'] and a['enabled'] and b['enabled'] and a['provider'] == b['provider'] == 'simulated' and 'backend' in a['capabilities'] and 'frontend' in b['capabilities']), None)
            if pair is None:
                raise HTTPException(409, 'Enable distinct simulated backend and frontend agents for the workspace demo')
            if db.execute("SELECT COUNT(*) FROM tasks WHERE status='queued'").fetchone()[0] > 998:
                raise HTTPException(409, 'Workspace demo requires two free queue slots')
            project_id, timestamp = str(uuid4()), utcnow()
            db.execute('INSERT INTO projects VALUES (?,?,?,?,?,?,?)', (project_id, 'Git workspace isolation demo', 'Actual retained temporary repository; merging requires explicit review', 'Create frontend/backend files in separate worktrees and exchange the calculator API contract.', 'active', timestamp, timestamp))
            db.executemany('INSERT INTO project_agents VALUES (?,?)', [(project_id, agent['id']) for agent in pair])
        path = Path(tempfile.mkdtemp(prefix='git-demo-', dir=manager.demo_root))
        await manager.git.text(path, 'init', '-b', 'main')
        files = {'README.md': '# Codeflux isolated Git demo\n\nAgent changes require explicit user approval before integration.\n', 'shared.txt': 'Initial shared content\n'}
        safe = SafeFiles(path)
        for name, content in files.items():
            safe.write(name, content.encode(), 'missing')
            blob = await manager.git.text(path, 'hash-object', '-w', '--no-filters', '--stdin', input=content.encode())
            await manager.git.text(path, 'update-index', '--add', '--cacheinfo', f'100644,{blob},{name}')
        tree = await manager.git.text(path, 'write-tree')
        initial = object_id(await manager.git.text(path, 'commit-tree', tree, input=b'Initialize disposable local workspace demo\n', env={'GIT_AUTHOR_NAME': 'Codeflux demo', 'GIT_AUTHOR_EMAIL': 'demo@codeflux.invalid', 'GIT_COMMITTER_NAME': 'Codeflux demo', 'GIT_COMMITTER_EMAIL': 'demo@codeflux.invalid'}))
        await manager.git.text(path, 'update-ref', 'refs/heads/main', initial, '0' * len(initial))
        repo = await manager.authorize(project_id, RepositoryInput(path=str(path), authorize=True), is_demo=True)
        with connect(engine.database) as db:
            engine.context.put(db, project_id, 'calculator-settings', 'decision', 'Use the calculator API contract for the Git demo', {'endpoint': '/api/calculate'}, ['backend'])
            backend = engine._insert(db, TaskInput(title='Git demo · backend files', capability='backend', project_id=project_id, agent_id=pair[0]['id'], workflow='calculator_backend', collaboration=CollaborationOptions(peer_agent_id=pair[1]['id']), duration_seconds=1, auto_submit=True))
            frontend = engine._insert(db, TaskInput(title='Git demo · frontend files', capability='frontend', project_id=project_id, agent_id=pair[1]['id'], workflow='calculator_frontend', collaboration=CollaborationOptions(peer_agent_id=pair[0]['id']), duration_seconds=1, auto_submit=True))
    engine.wake.set()
    await engine.changed()
    return {'project_id': project_id, 'repository': repo, 'tasks': [backend, frontend]}


async def verify_workspace_demo(manager, repository_id):
    repo = manager.repository(repository_id)
    if not repo['is_demo']:
        raise HTTPException(403, 'Automatic verification is restricted to managed demo repositories')
    head = await manager.head(repo, repo['integration_branch'])
    tree = await manager.tree(repo, head)
    required = ('backend/calculator.py', 'backend/contract.json', 'frontend/client.json', 'frontend/index.html')
    if any(path not in tree for path in required):
        raise HTTPException(409, 'Approve and merge both demo contributions before combined verification')
    source = tree['backend/calculator.py']['data'].decode('utf-8')
    try:
        parsed = ast.parse(source)
        if ast.dump(parsed, include_attributes=False) != ast.dump(ast.parse(CALCULATOR), include_attributes=False):
            raise ValueError('Backend code differs from the fixed safe demo function; arbitrary repository code will not execute')
        namespace = {'__builtins__': {}, 'ValueError': ValueError}
        exec(compile(parsed, '<verified-codeflux-demo>', 'exec'), namespace)
        contract = json.loads(tree['backend/contract.json']['data'])
        client = json.loads(tree['frontend/client.json']['data'])
        if client['request']['url'] != contract['endpoint'] or client['used_contract'] != contract:
            raise ValueError('Integrated frontend and backend contracts do not match')
        cases = [('add', 7, 3, 10), ('subtract', 7, 3, 4), ('multiply', 7, 3, 21), ('divide', 9, 3, 3)]
        for operation, a, b, expected in cases:
            if namespace['calculate'](operation, a, b) != expected:
                raise ValueError(f'Combined calculator failed {operation}')
    except (ValueError, KeyError, SyntaxError, UnicodeError, TypeError) as error:
        raise HTTPException(409, f'Combined demo verification failed: {error}')
    return {'passed': True, 'head': head, 'checks': ['actual integrated Git tree', 'matching exchanged API contract', 'frontend HTML/config present', 'four safe calculator function cases'], 'branch': repo['integration_branch']}
