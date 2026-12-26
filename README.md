# Conflux

**Many minds. One mission.** A local AI development workspace. This release implements **Phase 1 only**: project management and dashboard foundations.

## Start on Windows

Prerequisites: Python 3.11+ and Node.js 22.22.2+, 24.15+ (recommended), or 26+, including npm. Internet access is needed for initial dependencies. Run in PowerShell from this directory:

```powershell
.\start.ps1
```

First launch runs `setup.ps1` automatically. Open **http://127.0.0.1:8000**. FastAPI serves both the production React frontend and API. Stop with Ctrl+C; projects and activity persist in `data/conflux.db`. Use `./start.ps1 -Port 8001` if port 8000 is occupied. No global settings are changed by the scripts.

For explicit setup or rebuilding after source changes:

```powershell
.\setup.ps1
# If Python discovery fails:
.\setup.ps1 -PythonPath C:\path\to\python.exe
```

If your PowerShell policy blocks scripts, use a process-only invocation: `powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1`. This does not change persistent execution policy.

## Available

- Create, inspect, edit and delete project records, including saved prompts and manual status.
- Validated API, SQLite transactions, persistent activity log, health checks.
- WebSocket notifications with automatic reconnect and refresh after reconnect.
- Responsive dark dashboard with search, loading, empty, error and retry states.
- Explicitly simulated agent cards. Settings lists real providers as unavailable.

**Not implemented:** agent execution, planning, scheduling, agent conversations, file access, Git worktrees, approvals or real providers. Future navigation sections explain their intended phase. Setting a project active does not execute anything. Deleting removes only its database record; retained activity may still contain its name.

## Verify

```powershell
.\.venv\Scripts\python.exe -m pytest -q
Push-Location frontend
npm test
npm run build
Pop-Location
```

Backend tests cover CRUD, validation, persistence across application restarts, concurrent creation, multi-client WebSocket broadcasts, origin/host checks, health and SPA serving. Frontend tests cover management flows, errors, simulations, search, WebSocket refresh and dialog keyboard behavior. Tests use isolated databases and mocked frontend transport.

## API and structure

`GET /api/health`, `GET/POST /api/projects`, `GET/PATCH/DELETE /api/projects/{id}`, `GET /api/activity`, `GET /api/agents`, `WS /ws/activity`. Machine-readable API schema: `/openapi.json`. CDN-dependent documentation viewers are disabled. Activity returns the latest 100 events, newest first; all events remain in SQLite.

`backend/main.py` handles validation, HTTP and application wiring; `database.py` owns storage initialization; `message_bus.py` broadcasts activity; `agent_manager.py` contains simulation fixtures. `frontend/src` contains the React dashboard and API client. Orchestrator, scheduler, provider and workspace modules are intentionally deferred until their implementation phases.

The server binds to `127.0.0.1`. Browser mutations and sockets enforce the same local origin, with no permissive CORS. This is a single-user local tool without authentication; do not expose it through a public proxy. No user-supplied filesystem paths are accepted, no subprocess agents run, and no provider credentials are collected. Avoid placing secrets in prompts; project context is stored unencrypted locally.

For frontend development, run the backend with `start.ps1` and `npm run dev` in `frontend` in a second terminal. Vite proxies API and WebSocket traffic. Production requires only the single FastAPI URL.
