from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from .database import connect
from .workspace_manager import FileEdit, RepositoryInput, ReviewInput
from .workspace_demo import create_workspace_demo, verify_workspace_demo


class CommitInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    message: str = Field(min_length=1, max_length=2000)


class SubmitInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    head: str = Field(pattern=r'^[0-9a-f]{40,64}$')


def workspace_router(engine):
    manager = engine.workspaces
    router = APIRouter(prefix='/api')

    @router.get('/workspace/config')
    async def config():
        return {'git': await manager.git.available(), 'authorized_roots': [str(root) for root in manager.roots], 'integration_policy': 'Explicit approval merges into a dedicated Codeflux branch; original working files are never checked out or overwritten.'}

    @router.get('/repositories')
    async def repositories():
        with connect(engine.database) as db:
            items = [dict(row) for row in db.execute('SELECT * FROM repositories ORDER BY created_at DESC')]
        for item in items:
            try:
                manager.validate_repository_path(item['path'])
                item['target_head'] = await manager.head(item, item['integration_branch'])
                item['branches'] = (await manager.git.text(item['path'], 'for-each-ref', '--format=%(refname:short)', 'refs/heads')).splitlines()
                item['error'] = None
            except HTTPException as error:
                item['error'] = str(error.detail)
        return items

    @router.post('/projects/{project_id}/repository', status_code=201)
    async def authorize(project_id: str, value: RepositoryInput):
        async with engine.lock:
            return await manager.authorize(project_id, value)

    @router.get('/workspaces')
    def workspaces(project_id: str | None = None):
        with connect(engine.database) as db:
            query = 'SELECT w.*,r.project_id,t.title AS task_title,a.name AS agent_name,a.provider AS provider FROM workspaces w JOIN repositories r ON r.id=w.repository_id JOIN tasks t ON t.id=w.task_id JOIN agents a ON a.id=w.agent_id'
            return [dict(row) for row in db.execute(query + (' WHERE r.project_id=?' if project_id else '') + ' ORDER BY w.created_at DESC', (project_id,) if project_id else ())]

    @router.get('/workspaces/{workspace_id}')
    async def workspace(workspace_id: str):
        async with manager.lock(workspace_id):
            return await manager.snapshot(workspace_id)

    @router.get('/workspaces/{workspace_id}/file')
    async def read(workspace_id: str, path: str = Query(min_length=1, max_length=220)):
        async with manager.lock(workspace_id):
            return await manager.read(workspace_id, path)

    @router.put('/workspaces/{workspace_id}/file')
    async def write(workspace_id: str, value: FileEdit, path: str = Query(min_length=1, max_length=220)):
        return await manager.edit(workspace_id, path, value.content, value.expected_version)

    @router.delete('/workspaces/{workspace_id}/file')
    async def delete(workspace_id: str, path: str, expected_version: str):
        return await manager.edit(workspace_id, path, '', expected_version, delete=True)

    @router.get('/workspaces/{workspace_id}/diff')
    async def diff(workspace_id: str, path: str = Query(min_length=1, max_length=220)):
        async with manager.lock(workspace_id):
            return await manager.diff(workspace_id, path)

    @router.post('/workspaces/{workspace_id}/commit')
    async def commit(workspace_id: str, value: CommitInput):
        return await manager.commit(workspace_id, value.message)

    @router.post('/workspaces/{workspace_id}/submit', status_code=201)
    async def submit(workspace_id: str, value: SubmitInput):
        return await manager.submit(workspace_id, value.head)

    @router.get('/contributions')
    def contributions():
        with connect(engine.database) as db:
            return [dict(row) for row in db.execute('''SELECT c.*,w.task_id,w.agent_id,w.branch,r.project_id,r.integration_branch,t.title AS task_title,a.name AS agent_name,a.provider AS provider
                FROM contributions c JOIN workspaces w ON w.id=c.workspace_id JOIN repositories r ON r.id=w.repository_id
                JOIN tasks t ON t.id=w.task_id JOIN agents a ON a.id=w.agent_id ORDER BY c.created_at DESC''')]

    @router.get('/contributions/{identity}')
    async def contribution(identity: str):
        return await manager.contribution_diff(identity)

    @router.post('/contributions/{identity}/approve')
    async def approve(identity: str, value: ReviewInput):
        return await manager.review(identity, value, True)

    @router.post('/contributions/{identity}/reject')
    async def reject(identity: str, value: ReviewInput):
        return await manager.review(identity, value, False)

    @router.post('/contributions/{identity}/merge')
    async def merge(identity: str):
        return await manager.merge(identity)

    @router.post('/workspace-demo', status_code=201)
    async def demo():
        return await create_workspace_demo(engine)

    @router.get('/repositories/{repository_id}/integrated-files')
    async def integrated_files(repository_id: str, path: str | None = None):
        repo = manager.repository(repository_id)
        manager.validate_repository_path(repo['path'])
        head = await manager.head(repo, repo['integration_branch'])
        tree = await manager.tree(repo, head)
        if path is None:
            return {'head': head, 'files': [{'path': name, 'size': item['size']} for name, item in tree.items()]}
        if path not in tree:
            raise HTTPException(404, 'Integrated file not found')
        data = tree[path]['data']
        try:
            content = data.decode('utf-8')
            binary = '\0' in content
        except UnicodeDecodeError:
            content, binary = '', True
        return {'head': head, 'path': path, 'content': '' if binary else content, 'binary': binary}

    @router.post('/repositories/{repository_id}/verify-demo')
    async def verify(repository_id: str):
        return await verify_workspace_demo(manager, repository_id)

    return router
