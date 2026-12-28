# Working with Codeflux

## Start and update

Use `working_flux` for ongoing development. Production uses one FastAPI process at `http://127.0.0.1:8000`; it serves both the dashboard and the API.

```powershell
git switch working_flux
.\start.ps1
```

On first launch, setup installs declared dependencies into the local environment and builds the frontend. After editing source, stop the app with Ctrl+C, run `.\setup.ps1`, and start again. Refresh an already open browser tab after a production rebuild.

If script policy blocks execution, use a process-only command such as `powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1`; do not change global execution policy. If port 8000 is occupied, use `-Port 8001`. If the Python Store alias is broken, provide a real interpreter with `setup.ps1 -PythonPath`.

## Development loop

1. Read PROGRESS.md and the current task. Inspect only relevant files.
2. Keep the app localhost-only and preserve the schema/data already present.
3. Run focused checks while editing. Investigate failures before retrying.
4. Before completion, run the backend suite, frontend suite and production build.
5. Record material failures in separate files under `docs/errors/`, distinguishing actual failures from review findings and expected simulation errors.
6. Update PROGRESS.md, relevant docs and the error index. Publish only when authorized.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
Push-Location frontend
npm test
npm run build
Pop-Location
git diff --check
```

For a development frontend, run `start.ps1` in one terminal and `npm run dev` from `frontend` in another. Vite stays on this same computer and proxies `/api` and `/ws` to port 8000. Run only one backend worker; the database ownership lease intentionally rejects a second engine.

## Useful journeys

- **Projects:** create a project, save its prompt, edit its status, search and manage records.
- **Agents:** register simulated workers, configure capabilities and enable/disable them. Finish or cancel active work before configuration.
- **Tasks:** create and assign work; select project-local prerequisites. Watch progress, cancel, inspect attempt history and retry within the configured limit.
- **Communication:** select a project, add participants if needed, send instructions/questions and filter live threads. Idle agents read messages when their next project task executes.
- **Calculator collaboration:** the backend defines a contract, frontend requests and consumes it, testing waits for both results. All messages pass through the actual bus.
- **Logs/Settings:** inspect persisted activity, backend health and unavailable real providers.

## State and backups

The local database remains `data/conflux.db` for backward compatibility with earlier releases. SQLite WAL sidecars can exist while the server runs. For a simple file backup, stop the application first and copy the database to a safe authorized location. For a live backup, use SQLite's backup API; do not copy an active database file alone and assume WAL contents are included.

Startup applies additive transactional migrations. Queued tasks resume, interrupted running tasks require manual retry, and stale communication waits clear. Messages, inbox consumption, context, dependencies and attempt history persist. Failed prerequisites must be repaired before retrying dependents. Project deletion is permanent: context/memberships are removed; task/attempt/message history is retained as documented.

Never commit `data/`, `.venv/`, `node_modules/`, `.env*`, credentials, logs or `frontend/dist/`. GitHub stores source, not runtime state. Keep the optional documentation-artwork environment separate from the app environment.

## Common diagnostics

| Symptom | Check |
|---|---|
| Backend unavailable | Read the actual terminal error; inspect `/api/health` |
| Frontend build missing | Run `setup.ps1`; inspect the build output |
| Old labels or missing UI after update | Rebuild and refresh the production browser tab |
| Task stays queued | Match capability, membership, enabled provider, free worker and completed prerequisites |
| Agent waits for a reply | Inspect the question thread and timeout; cancellation interrupts the wait |
| Dependency failed | Repair/retry the prerequisite, then manually retry the dependent |
| 403 message error | Both agents must belong to the selected project |
| 409 configuration/retry error | Read the returned detail; running work and attempt limits are intentional guards |
| Second engine rejected | Stop the first backend; do not bypass the ownership lease |

The complete historical ledger is [docs/errors/README.md](docs/errors/README.md). An upstream Starlette/httpx deprecation warning remains known; it is not a failing test. Environment restrictions observed in the development sandbox are separate from normal local application operation.

## Updating visuals and documentation

Edit `docs/assets/banner.svg` and `architecture.svg` directly. `scripts/render_docs_assets.py` creates the illustrative GIF using Pillow 13 in an optional isolated environment. The app itself does not require Pillow. UI motion respects reduced-motion settings. Use actual browser screenshots for product screenshots and label diagrams/animations as illustrations.

Use [MASTER_PROMPT.md](MASTER_PROMPT.md) for the next authorized task. It does not grant approval for Phase 6, real providers, remote networking, destructive operations or repository deletion.

## Phase 4 operations

Use `.\start.ps1 -RepositoryRoot 'C:\projects'` to authorize additional local repository directories for this process. Select the project and consent to its repository in **Files**. New assignments receive isolated worktrees. The task form accepts explicit bounded file changes; auto-submit never approves or merges.

On **Git changes**, inspect actual committed diffs, approve a source/target snapshot, then merge separately into the dedicated integration branch. A changed target requires fresh approval. Conflicts leave target files/refs untouched. Failed/rejected/cancelled work is retained. Read [WORKSPACES.md](docs/WORKSPACES.md) for the actual demo, restrictions and recovery/backup requirements. Git metadata and linked worktrees must be backed up alongside SQLite, with the app stopped. The original branch/index/uncommitted files are preserved; there is no automatic original-branch integration or cleanup.

## Actual CLI agents (Phase 5)

Use Agents/Settings to detect providers, then register a real Codex or Claude agent. Existing Codex ChatGPT authentication is reused; never copy auth files/tokens into the app. Select a repository-bound project and matching execution provider in the task form. Refresh provider detection after manual installation/login. The real collaboration action and each provider's limits/setup are documented in [PROVIDERS.md](docs/PROVIDERS.md).

Real CLI work is brokered through validated public JSON actions and existing worktree/approval controls. Inspect task result/process history and delegated task IDs. Cancel terminates the contained process tree; disconnected or interrupted tasks require bounded manual retry. Keep previous worktrees; retry context does not silently overwrite the original workspace. Do not run arbitrary generated programs without reviewing them. The actual generated calculator code/tests were inspected and tested separately during validation.

The offline pytest suite deliberately replaces provider discovery and model responses with test fixtures; it never makes paid requests. It verifies protocol and lifecycle behavior. Actual two-agent and disconnect/restart evidence is separate in [VALIDATION_PHASE5.md](docs/VALIDATION_PHASE5.md). No Claude/freebuff success is inferred from those fixtures. Use process-only PYTHONIOENCODING=utf-8 when Windows console output requires Unicode.
