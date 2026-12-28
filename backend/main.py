from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import os
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .database import connect, initialize, engine_lease
from .engine_api import engine_router
from .communication_api import communication_router
from .workspace_api import workspace_router
from .scheduler import Scheduler
from .message_bus import ActivityBus

ROOT = Path(__file__).resolve().parent.parent
Status = Literal['draft', 'active', 'paused', 'completed']


class ProjectInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default='', max_length=1000)
    prompt: str = Field(default='', max_length=20000)
    status: Status = 'draft'


class ProjectPatch(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    name: str = Field(default=None, min_length=1, max_length=100)
    description: str = Field(default=None, max_length=1000)
    prompt: str = Field(default=None, max_length=20000)
    status: Status = None

    @field_validator('name', 'description', 'prompt', 'status', mode='before')
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError('Field cannot be null')
        return value


class Project(ProjectInput):
    id: str
    created_at: str
    updated_at: str


def now():
    return datetime.now(timezone.utc).isoformat()


def create_app(db_path: Path | None = None, frontend_path: Path | None = None, authorized_roots: list[Path] | None = None):
    database = db_path if db_path is not None else ROOT / 'data' / 'conflux.db'
    frontend = frontend_path if frontend_path is not None else ROOT / 'frontend' / 'dist'
    bus = ActivityBus()
    roots = authorized_roots if authorized_roots is not None else [ROOT, *[Path(value) for value in os.environ.get('CODEFLUX_REPOSITORY_ROOTS', '').split(os.pathsep) if value]]
    engine = Scheduler(database, bus, roots)

    @asynccontextmanager
    async def lifespan(app):
        with engine_lease(database):
            initialize(database)
            await engine.start()
            try:
                yield
            finally:
                await engine.close()

    app = FastAPI(title='Codeflux', version='0.5.0', lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.engine = engine
    app.include_router(engine_router(engine))
    app.include_router(communication_router(engine))
    app.include_router(workspace_router(engine))
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost', '[::1]', 'testserver'])

    @app.exception_handler(sqlite3.Error)
    async def database_error(request: Request, error: sqlite3.Error):
        return JSONResponse({'detail': f'SQLite: {error}'}, status_code=503)

    @app.exception_handler(OSError)
    async def filesystem_error(request: Request, error: OSError):
        return JSONResponse({'detail': f'Filesystem operation failed: {error}'}, status_code=409)

    def valid_origin(origin: str | None, host: str):
        # Browser mutations and sockets must come from this same local URL.
        return origin is None or origin == f'http://{host}'

    @app.middleware('http')
    async def local_browser_guard(request: Request, call_next):
        if request.method not in ('GET', 'HEAD', 'OPTIONS') and not valid_origin(request.headers.get('origin'), request.headers.get('host', '')):
            return JSONResponse({'detail': 'Cross-origin mutations are not allowed'}, status_code=403)
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['Content-Security-Policy'] = "default-src 'self'; connect-src 'self' ws://127.0.0.1:* ws://localhost:*; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'"
        return response

    def get_project(db, project_id):
        row = db.execute('SELECT * FROM projects WHERE id = ?', (project_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Project not found')
        return dict(row)

    def activity(db, kind, project_id, name):
        timestamp = now()
        message = f'Project {kind}: {name}'
        cursor = db.execute('INSERT INTO activity (type, project_id, message, created_at) VALUES (?, ?, ?, ?)',
                            (f'project.{kind}', project_id, message, timestamp))
        return dict(id=cursor.lastrowid, type=f'project.{kind}', project_id=project_id, message=message, created_at=timestamp)

    @app.get('/api/health')
    def health():
        with connect(database) as db:
            db.execute('SELECT 1').fetchone()
        error = engine.error or engine.communication.error
        return {'status': 'error' if error else 'ok', 'database': 'ok', 'phase': 5, 'engine_error': error}

    @app.get('/api/projects', response_model=list[Project])
    def projects():
        with connect(database) as db:
            return [dict(row) for row in db.execute('SELECT * FROM projects ORDER BY updated_at DESC, id')]

    @app.get('/api/projects/{project_id}', response_model=Project)
    def project(project_id: str):
        with connect(database) as db:
            return get_project(db, project_id)

    @app.post('/api/projects', response_model=Project, status_code=201)
    async def create_project(value: ProjectInput):
        timestamp = now()
        result = dict(id=str(uuid4()), **value.model_dump(), created_at=timestamp, updated_at=timestamp)
        with connect(database) as db:
            db.execute('INSERT INTO projects (id, name, description, prompt, status, created_at, updated_at) VALUES (:id, :name, :description, :prompt, :status, :created_at, :updated_at)', result)
            event = activity(db, 'created', result['id'], result['name'])
        await bus.publish(event)
        return result

    @app.patch('/api/projects/{project_id}', response_model=Project)
    async def update_project(project_id: str, value: ProjectPatch):
        changes = value.model_dump(exclude_unset=True)
        if not changes:
            raise HTTPException(422, 'Provide at least one project field')
        with connect(database) as db:
            result = get_project(db, project_id)
            result.update(changes, updated_at=now())
            db.execute('UPDATE projects SET name=:name, description=:description, prompt=:prompt, status=:status, updated_at=:updated_at WHERE id=:id', result)
            event = activity(db, 'updated', project_id, result['name'])
        await bus.publish(event)
        return result

    @app.delete('/api/projects/{project_id}', status_code=204)
    async def delete_project(project_id: str):
        with connect(database) as db:
            result = get_project(db, project_id)
            if db.execute('SELECT 1 FROM repositories WHERE project_id=?', (project_id,)).fetchone():
                raise HTTPException(409, 'Repository-bound projects retain workspace and approval history and cannot be deleted automatically')
            db.execute('DELETE FROM projects WHERE id=?', (project_id,))
            event = activity(db, 'deleted', project_id, result['name'])
        await bus.publish(event)

    @app.get('/api/activity')
    def list_activity():
        with connect(database) as db:
            return [dict(row) for row in db.execute('SELECT * FROM activity ORDER BY id DESC LIMIT 100')]

    @app.websocket('/ws/activity')
    async def websocket(socket: WebSocket):
        if socket.headers.get('host', '').split(':')[0] not in ('localhost', '127.0.0.1', 'testserver') or not valid_origin(socket.headers.get('origin'), socket.headers.get('host', '')):
            await socket.close(code=1008)
            return
        await socket.accept()
        await socket.send_json({'type': 'connected'})
        bus.clients.add(socket)
        try:
            while True:
                await socket.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            bus.clients.discard(socket)

    if (frontend / 'assets').is_dir():
        app.mount('/assets', StaticFiles(directory=frontend / 'assets'), name='assets')

    @app.get('/{path:path}', include_in_schema=False)
    def spa(path: str):
        if path == 'api' or path.startswith(('api/', 'ws/')):
            raise HTTPException(404, 'Endpoint not found')
        if not (frontend / 'index.html').is_file():
            raise HTTPException(503, 'Frontend build missing. Run .\\setup.ps1 first.')
        return FileResponse(frontend / 'index.html')

    return app


app = create_app()
