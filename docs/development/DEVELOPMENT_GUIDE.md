# Development guide

## Layout

- `backend/`: FastAPI routes, SQLite database, scheduler, bus, provider adapters, process control and workspace/Git operations.
- `frontend/`: Vite React/TypeScript dashboard and Vitest tests.
- `tests/`: isolated FastAPI, SQLite, scheduler, provider-protocol, process and workspace tests.
- `docs/`: architecture, phase records, provider/workspace setup and issue history.

## Local workflow

Use `setup.ps1` to prepare dependencies and build the production frontend. Run `start.ps1` for the single-origin app. Edit the relevant module and focused test, then run the complete commands in the README before finalizing a functional change. Keep SQLite and worktree runtime state under ignored `data/`.

Use one Uvicorn worker; the local engine's database ownership lock and process recovery are designed around one application process. Tests use isolated databases and do not authenticate against external AI providers. Real-provider claims require a separately recorded authenticated live validation. Never add provider secrets to source or logs.

For architecture and module responsibilities see [system architecture](../architecture/SYSTEM_ARCHITECTURE.md) and [technical reference](../TECHNICAL.md). For the verified runtime/test state see [PROGRESS.md](../../PROGRESS.md).
