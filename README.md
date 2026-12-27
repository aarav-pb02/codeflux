# Conflux

**Many minds. One mission.** A local AI development workspace. This release implements **Phases 1–2**: project management and a functional simulated multi-agent execution engine.

## Start on Windows

Prerequisites: Python 3.11+ and Node.js 22.22.2+, 24.15+ (recommended), or 26+, including npm. Internet access is needed for initial dependencies. Run in PowerShell from this directory:

```powershell
.\start.ps1
```

First launch runs `setup.ps1` automatically. Open **http://127.0.0.1:8000**. FastAPI serves both the production React frontend and API. Stop with Ctrl+C; projects, agents, tasks, attempts and activity persist in `data/conflux.db`. Use `./start.ps1 -Port 8001` if port 8000 is occupied. No global settings are changed by the scripts. After updating an existing checkout, stop the server, run `setup.ps1` to rebuild, then `start.ps1`.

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
- Register/configure/enable/disable persistent agents with capability tags and live idle, working, blocked, failed and disabled states. Busy agents must finish or cancel their task before reconfiguration.
- Nova (frontend), Atlas (backend), Iris (database), Pulse (testing), all explicitly simulated. Real providers are unavailable; selecting one leaves the agent blocked.
- Create tasks with automatic capability matching or explicit assignment; optional project context, progress, cancellation, bounded manual retries, structured results and retained attempt history.
- **Tasks → Run simulated demo** creates four tasks atomically and runs them concurrently. Requires four distinct enabled simulated agents covering the default capabilities. Repeated clicks during a demo are rejected.

**Not implemented:** real AI execution, automatic planning, task dependencies, agent conversations, file access, Git worktrees or approvals. Future navigation sections explain their intended phase. Setting a project active does not execute anything. Deleting a project retains its task/attempt history as standalone tasks; retained activity may still contain its name.

## Execution behavior

Creating a task queues it immediately. The scheduler runs at most four tasks concurrently and one per agent. Explicit assignments must match capabilities; disabled, unavailable or busy agents leave work queued. Queued assignments can be changed. Durations are 0.2–60 seconds; controlled failure modes are none, first attempt only, or every attempt. Retry is manual, only for failed/cancelled/interrupted tasks, with 1–5 total attempts (default 3). Previous errors/results remain in attempt history. Simulation returns structured descriptions and never creates project files or actually runs tests on a project.

Startup performs an additive, transactional schema migration that preserves Phase 1 data. Pending work resumes; previously running work becomes interrupted and requires manual retry. An OS-backed database ownership lock prevents multiple local engines from recovering or executing the same queue. Use **one Uvicorn worker**, without reload. Engine errors are visible in `/api/health`. Task lists show the latest 200 records; full history stays in SQLite.

## Verify

```powershell
.\.venv\Scripts\python.exe -m pytest -q
Push-Location frontend
npm test
npm run build
Pop-Location
```

Backend tests cover Phase 1 CRUD plus capability matching, concurrent execution/limits, cancellation, controlled failures, retry limits/races, attempt history, migration, restart recovery, ownership locking and WebSocket progress. Frontend tests cover project/agent/task management, errors, search, demo, progress, retry controls, results/history and keyboard behavior. Tests use isolated databases and mocked frontend transport; live browser and transport checks are recorded in PROGRESS.md.

## API and structure

`GET /api/health`, `GET/POST /api/projects`, `GET/PATCH/DELETE /api/projects/{id}`, `GET /api/activity`, `GET/POST /api/agents`, `PATCH /api/agents/{id}`, `GET /api/providers`, `GET/POST /api/tasks`, `GET /api/tasks/{id}`, `PATCH /api/tasks/{id}/assignment`, `POST /api/tasks/{id}/{start|cancel|retry}`, `POST /api/demo`, `WS /ws/activity`. Machine-readable API schema: `/openapi.json`. CDN-dependent documentation viewers are disabled. Activity returns the latest 100 events, newest first; all events remain in SQLite.

`backend/main.py` handles project HTTP and application wiring; `database.py` owns storage/migrations/ownership; `message_bus.py` broadcasts dashboard activity only; `agent_manager.py` owns registration/configuration; `scheduler.py` manages task lifecycle and concurrency; `providers.py` defines the availability/execution/cancellation/progress/error contract and simulated adapter; `engine_api.py` exposes engine controls. `frontend/src` contains the React dashboard and API client. Orchestration, agent-to-agent messaging and workspace access remain deferred.

The server binds to `127.0.0.1`. Browser mutations and sockets enforce the same local origin, with no permissive CORS. This is a single-user local tool without authentication; do not expose it through a public proxy. No user-supplied filesystem paths are accepted, no subprocess agents run, and no provider credentials are collected. Avoid placing secrets in prompts; project context is stored unencrypted locally.

For frontend development, run the backend with `start.ps1` and `npm run dev` in `frontend` in a second terminal. Vite proxies API and WebSocket traffic. Production requires only the single FastAPI URL.
