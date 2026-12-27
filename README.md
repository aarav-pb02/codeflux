<p align="center"><img src="docs/assets/banner.svg" width="100%" alt="Codeflux — Many minds. One mission. Local simulated multi-agent workspace." /></p>

<p align="center"><strong>Many minds. One mission.</strong><br/>A local development workspace for a connected simulated coding team.</p>
<p align="center"><a href="#quickstart">Quickstart</a> · <a href="WORKING.md">Working guide</a> · <a href="docs/CONNECTIVITY.md">Connections</a> · <a href="docs/errors/README.md">Error ledger</a> · <a href="MASTER_PROMPT.md">Master prompt</a></p>

## What works today

**Phases 1–3 are implemented. All agents are explicitly simulated.**

| Workspace | Execution | Collaboration |
|---|---|---|
| Project CRUD and saved prompts | Four concurrent asyncio workers | Durable project-scoped inboxes |
| SQLite persistence | Capability-based assignment | Direct messages, broadcasts and replies |
| Live WebSocket dashboard | Cancel, controlled failure, bounded retry | Questions, timeouts and handoffs |
| Loading, empty and error states | Results and attempt history | Shared context and task dependencies |

Nova handles frontend simulations, Atlas backend, Iris database and Pulse testing. Real providers remain **unavailable**. The application does not yet edit project files, create Git worktrees, run real AI agents or connect multiple computers.

## Quickstart

Requirements: Windows, Python 3.11+, and Node.js 22.22.2+, 24.15+ (recommended), or 26+, including npm. Initial setup needs package-registry access.

```powershell
git clone https://github.com/aarav-pb02/codeflux.git
Set-Location codeflux
git switch working_flux
.\start.ps1
```

Open **http://127.0.0.1:8000**. The startup script runs setup automatically when the local environment or frontend build is missing. FastAPI serves the production dashboard and API through this single URL. Stop with Ctrl+C.

After source changes, stop the app, run `.\setup.ps1`, then `.\start.ps1`. Use `.\start.ps1 -Port 8001` for a different local port. If Python discovery fails, run `.\setup.ps1 -PythonPath C:\path\to\python.exe`.

The existing `data/conflux.db` filename is deliberately retained after the Codeflux rename to preserve local data. It is ignored by Git, along with environments, caches, credentials and build output.

## See the collaboration

Open **Communication → Run calculator collaboration**. One action creates a project and three cooperating tasks:

1. Atlas defines a calculator API contract from shared context.
2. Nova requests that contract through the persistent bus and uses the actual reply to construct its request and preview result.
3. Pulse waits for both prerequisite tasks, consumes their handoffs and validates the contract and result.

<p align="center"><img src="docs/assets/collaboration.gif" width="100%" alt="Illustrative animation of the contract request, reply and prerequisite handoff flow." /></p>

The GIF is an **illustration**, not a recording. The workflow itself runs in the application. An automated test alters a delivered reply and proves that Nova changes its request and Pulse rejects the mismatch. The demo validates simulated data; it does not deploy a calculator API.

For the independent four-worker demo, open **Tasks → Run simulated demo**. User instructions submitted on Communication are retained for the agent's next project task and influence its simulated result.

## How the connections work

**There is no PC-to-PC runtime connection in this release.** The browser, FastAPI, simulated agents and SQLite run on the same computer. HTTP carries commands, WebSockets notify the dashboard, and the internal message bus coordinates the simulated workers.

![One-computer Codeflux architecture](docs/assets/architecture.svg)

GitHub transfers source code between developers; it is not the agent network or a shared database. Another PC running its own checkout has its own independent state. Read [CONNECTIVITY.md](docs/CONNECTIVITY.md) for production and development paths, ports and isolation boundaries.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
Push-Location frontend
npm test
npm run build
Pop-Location
```

The last completed Phase 3 verification was **84 backend tests, 21 frontend tests and a successful production build**. Live browser, HTTP, WebSocket, migration and actual server-restart checks also passed. The packaging/branding verification for this publication is recorded in [PROGRESS.md](PROGRESS.md); counts are never inferred from illustrations or badges.

## Documentation map

| Document | Purpose |
|---|---|
| [WORKING.md](WORKING.md) | Start, develop, test, back up and troubleshoot |
| [PROGRESS.md](PROGRESS.md) | Concise persistent context and actual verification results |
| [MASTER_PROMPT.md](MASTER_PROMPT.md) | Reusable instructions for controlled future updates |
| [Technical reference](docs/TECHNICAL.md) | Full API, runtime limits and module responsibilities |
| [Connectivity](docs/CONNECTIVITY.md) | Accurate one-computer connection model |
| [Error ledger](docs/errors/README.md) | One file per recorded issue, fix or known warning |
| [Visual sources](docs/assets/README.md) | Editable SVGs and reproducible illustrative animation |

## Branches and scope

`main` is the published baseline; `working_flux` is the requested development branch. Start changes on `working_flux`, run the full checks, and review the diff before publishing. The initial Codeflux publication places the same verified snapshot on both branches.

The previous repository name was `coneflux`; the application was formerly called Conflux. Historical issue notes retain those names where necessary to describe actual errors. Repository retirement status is recorded in PROGRESS.md.

This is a single-user localhost application without authentication. Do not expose it through a public proxy. No credentials are collected; avoid putting secrets in prompts because local project data is unencrypted. Workspace isolation, real integrations and distributed operation are not implied by this release. **Phase 4 requires separate approval.**
