# Codeflux technical reference

**Many minds. One mission.** A local AI development workspace. This release implements **Phases 1–5**: project management, simulated execution, scoped communication and actual local Git workspaces.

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
- **Communication → Run calculator collaboration** creates a project with backend/frontend tasks that exchange a contract through actual persisted questions/replies, then a testing task that waits for both results and validates the received contract and computed preview. All work is explicitly simulated.
- Project-scoped user messages, broadcasts, inboxes, threads, filters, shared requirements/decisions/contracts, concise relevant context, live waiting agents and editable task prerequisites.

**Not implemented:** real AI execution, automatic planning, project file access, Git worktrees or approvals. Future navigation sections explain their intended phase. Setting a project active does not execute anything. Deleting a project retains task/attempt/message history in SQLite; its context and memberships are removed, and further communication for it is rejected.

## Execution behavior

Creating a task queues it immediately. The scheduler runs at most four tasks concurrently and one per agent. Explicit assignments must match capabilities; disabled, unavailable or busy agents leave work queued. Queued assignments can be changed. Durations are 0.2–60 seconds; controlled failure modes are none, first attempt only, or every attempt. Retry is manual, only for failed/cancelled/interrupted tasks, with 1–5 total attempts (default 3). Previous errors/results remain in attempt history. Standalone simulation returns structured descriptions. Authorized repository tasks can apply explicit file operations inside isolated worktrees and commit/submit for review. Only the fixed Git demo function is executable by its verifier; general repository test execution is not implemented.

Startup performs an additive, transactional schema v5 migration that preserves earlier data. Pending work resumes; previously running work becomes interrupted and requires manual retry. An OS-backed database ownership lock prevents multiple local engines from recovering or executing the same queue. Use **one Uvicorn worker**, without reload. Engine/message-bus errors are visible in `/api/health`. Task lists show the latest 200 records; full history stays in SQLite.

## Communication and dependencies

Agents join a project when explicitly assigned/claimed or added on the Communication page. Messages require project membership for both agents. User-authored messages always use the sender `user`; agent adapters use a bound `AgentCommunication` interface with `send`, `receive`, `reply`, `request` and context publishing. Broadcast delivery uses a snapshot of current members. Inboxes persist across restart, including unread messages. Atomic consumption provides at-most-once receipt per recipient; message IDs, per-recipient delivery keys and sender/project idempotency keys prevent duplicate delivery. This is a local single-process bus, not distributed exactly-once processing.

Idle agents keep user messages until their next project task. During simulation, received instructions influence the result, and direct questions receive bounded acknowledgments. Replies do not trigger more replies. Request/receive timeouts are configurable (maximum 60 seconds; calculator requests maximum 30); cancellation interrupts waits. Waiting state clears on timeout, cancellation and restart. The per-project message budget is 10,000 and normal task instruction processing is limited to 20 messages, preventing unbounded reply loops. The timeline shows the latest 200 matching messages.

Shared context includes stored project requirements plus capability-scoped decisions/contracts and task-result summaries linked to full task history. Agent snapshots contain at most 13 relevant entries and a 2,400-character summary; full conversations are never copied into task prompts. The calculator backend derives its contract from shared settings; the frontend derives its request URL and preview from the received reply; testing validates both prerequisite results and consumes actual handoff messages. It does not create a calculator application or call a real calculator API.

Create tasks with project-local prerequisites or edit dependencies while queued. Cycles, missing prerequisites and cross-project edges are rejected. Tasks wait without occupying an agent until all prerequisites complete. Failed/cancelled/interrupted prerequisites fail queued descendants without executing them. Repair/retry prerequisites first, then manually retry failed dependents; no dependency retry loop runs.

## Verify

```powershell
.\.venv\Scripts\python.exe -m pytest -q
Push-Location frontend
npm test
npm run build
Pop-Location
```

Backend tests cover previous phases plus durable inboxes, broadcasts, request/reply correlation, duplicate protection, cross-project rejection, relevant context, dependency cycles/failure/handoffs, request cancellation/timeouts and the actual calculator workflow. A test modifies a delivered contract and verifies that frontend behavior changes and testing rejects the mismatch. Frontend tests cover management, communication/filtering/threads, live refresh, user replies, shared context, error/retry behavior and demos. Tests use isolated databases and mocked frontend transport; live checks are recorded in PROGRESS.md.

## API and structure

`GET /api/health`, `GET/POST /api/projects`, `GET/PATCH/DELETE /api/projects/{id}`, `GET /api/activity`, `GET/POST /api/agents`, `PATCH /api/agents/{id}`, `GET /api/providers`, `GET/POST /api/tasks`, `GET /api/tasks/{id}`, `PATCH /api/tasks/{id}/assignment`, `POST /api/tasks/{id}/{start|cancel|retry}`, `POST /api/demo`, `WS /ws/activity`. Machine-readable API schema: `/openapi.json`. CDN-dependent documentation viewers are disabled. Activity returns the latest 100 events, newest first; all events remain in SQLite.

Phase 3 adds `GET/POST /api/projects/{id}/agents`, `GET /api/messages?project_id=...` (optional `agent_id`, `type`, `correlation_id`), `POST /api/projects/{id}/messages`, `GET/PUT /api/projects/{id}/context`, `GET /api/communication/waiting`, `PATCH /api/tasks/{id}/dependencies`, and `POST /api/collaboration-demo`. The demo accepts optional endpoint, operation, operands, response delay and request timeout settings; defaults work with one click.

`backend/main.py` wires project HTTP and lifecycle; `database.py` owns storage/migrations/ownership; `message_bus.py` retains WebSocket activity broadcasting; `communication.py` owns durable project messaging and the agent interface; `project_context.py`, `dependencies.py` and `collaboration.py` handle scoped context, prerequisites and calculator behaviors. `scheduler.py` coordinates tasks, `providers.py` defines provider contracts and simulation, and the two API modules expose controls. `frontend/src` contains the dashboard. Phase 4 adds workspace_manager.py, safe_files.py, git_runner.py, workspace_api.py and workspace_demo.py. Phase 5 adds supported CLI adapters, process containment and bounded public actions; see PROVIDERS.md.

The server binds to `127.0.0.1`. Browser mutations and sockets enforce the same local origin, with no permissive CORS. This is a single-user local tool without authentication; do not expose it through a public proxy. Only startup-authorized repository paths and scoped relative file paths are accepted. Git runs as bounded asynchronous local subprocesses; supported real CLI subprocesses run under bounded process containment and no provider credentials are collected. Avoid placing secrets in prompts; project context is stored unencrypted locally.

For frontend development, run the backend with `start.ps1` and `npm run dev` in `frontend` in a second terminal. Vite proxies API and WebSocket traffic. Production requires only the single FastAPI URL.

## Workspace and Git APIs (Phase 4)

`GET /api/workspace/config`, `GET /api/repositories`, `POST /api/projects/{id}/repository`, `GET /api/workspaces`, `GET /api/workspaces/{id}`, `GET/PUT/DELETE /api/workspaces/{id}/file`, `GET /api/workspaces/{id}/diff`, `POST /api/workspaces/{id}/{commit|submit}`, `GET /api/contributions`, `GET /api/contributions/{id}`, `POST /api/contributions/{id}/{approve|reject|merge}`, `POST /api/workspace-demo`, `GET /api/repositories/{id}/integrated-files`, `POST /api/repositories/{id}/verify-demo`. File/diff paths use query parameters; edits/deletes require the previously read version. Submission and review bind actual commit IDs.

[WORKSPACES.md](WORKSPACES.md) documents safety limits, raw-blob checkout/commit plumbing, source/target revalidation, non-destructive merge-tree integration, retained work and restart reconciliation. The schema adds repositories, workspaces and contributions plus defaulted task file_changes/auto_submit columns without rewriting old records. Each repository gets a dedicated integration ref; each task attempt gets an independently owned worktree/ref. Serialized repository/workspace operations plus expected-old-value update-ref prevent duplicate internal integrations and stale ref writes.

## Real providers (Phase 5)

ProviderAdapter availability/execute/cancel is implemented by the simulation and CLI adapter; the registry discovers supported launchers/login state and routes tasks by execution_provider. RealOptions bounds turns, reported usage, elapsed time, response waits and delegation. agent_protocol.py validates public actions; real_providers.py builds relevant snapshots and applies only broker-approved edits/messages; real_process.py/process_worker.py contain/stream/cancel process trees. Windows Job ownership is established before the launcher is released to start a provider. No arbitrary user-defined command or provider permission bypass is supported.

Schema v5 adds tasks.execution_provider/real_options/parent_task_id and provider_runs/provider_checks. Provider-run rows retain IDs, attempt/turn, PID and lifecycle status, never raw streams. Provider checks distinguish actual structured success from login readiness. Existing rows default to simulated. GET /api/providers and POST /api/providers/refresh expose discovery; POST /api/real-demo starts actual collaboration. Task details include provider process history. Delegated tasks share only their project, cannot redelegate, and retain root-linked limits across retries. See [PROVIDERS.md](PROVIDERS.md) and [actual validation](VALIDATION_PHASE5.md).
