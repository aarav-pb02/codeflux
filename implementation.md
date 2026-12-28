# CodeFlux — Implementation Notes (Phases 1–5.1)

## Cross-Provider Codex & Antigravity Architecture

- **Providers (`backend/real_providers.py`, `backend/engine_api.py`, `backend/scheduler.py`):**
  - Added `antigravity` (`agy` / `agy.exe`) alongside `codex` and `claude`.
  - `agy --help` writes usage to `stderr` with exit code `2` (Go `flag`); `ProviderRegistry` inspects `stdout + stderr` for `-p`, `--output-format`, `--json-schema`, `--sandbox`, and verifies auth via `agy login --status`.
  - Headless execution runs `-p=<prompt> --output-format=stream-json --json-schema=<schema_file> --sandbox --disable-slash-commands --print-timeout=<timeout>s` inside Windows Job containment (`backend/real_process.py`), extracts `result.response` / `structured_output`, and totals `input_tokens`, `output_tokens`, `thinking_tokens`, and `cache_read_tokens`.
- **Response wait limit (`backend/agent_protocol.py`, `backend/communication.py`):**
  - Raised `RealOptions.response_timeout` and `CommunicationBus.receive()` max timeout from `60s` to `300s` so multi-file frontend generation completes before the peer waits expire.
- **Full-stack collaboration demo (`backend/real_demo.py`, `frontend/src/EnginePanel.tsx`):**
  - **Codex ↔ Antigravity** triggers `POST /api/real-demo` with `{ first_provider: 'codex', second_provider: 'antigravity' }`.
  - Backend agent (`codex`) writes `backend_api.py` + `test_backend.py` and delegates the frontend contract.
  - Frontend agent (`antigravity`) writes `frontend/index.html`, `frontend/styles.css`, and `frontend/app.js` and replies over the message bus.
  - Both isolated branches require explicit approval and merge in **Git changes**.

## Verified Behavior

- Verified locally on Windows (`http://127.0.0.1:8000` + integrated app on `http://127.0.0.1:8090`): Codex generated the backend, Antigravity generated the frontend, both branches merged cleanly, and `GET /`, `/styles.css`, `/app.js`, `/api/health`, and `POST /api/calculate` served `200 OK` (and `400`/`404` on invalid routes/inputs).
- Note: Codex's generated `test_backend.py` called `json.loads()` on static HTML/CSS/JS responses in `test_static_assets` even though those routes returned `200 OK`.
