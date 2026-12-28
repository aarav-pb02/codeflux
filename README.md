<p align="center"><img src="assets/logo.svg" width="96" alt="CodeFlux logo"></p>
<h1 align="center">CodeFlux</h1>
<p align="center"><strong>Many minds. One mission.</strong><br>Coordinate local coding agents, inspect their work, and approve Git contributions from one dashboard.</p>
<p align="center">
  <a href="https://github.com/aarav-pb02/codeflux"><img alt="GitHub repository" src="https://img.shields.io/badge/GitHub-aarav--pb02%2Fcodeflux-181717?logo=github"></a>
  <img alt="Local first" src="https://img.shields.io/badge/runtime-localhost-4c54d2">
  <img alt="Phase 5" src="https://img.shields.io/badge/roadmap-Phase%205-4c54d2">
</p>

CodeFlux is a Windows-first, single-computer workspace for coordinating AI-assisted project work. A React dashboard talks to a FastAPI service; SQLite stores projects, tasks and messages; agent work happens in isolated local Git worktrees. Simulated agents are available for predictable demos. Real Codex CLI work is verified. Claude Code has an adapter, but this development environment has no authenticated Claude session, so Codex–Claude collaboration is **not yet verified**.

## What it solves

Running coding agents separately makes it hard to track who owns a task, what context they received, which files changed, and whether a contribution is safe to integrate. CodeFlux puts task assignment, project-scoped messages, isolated Git work, live progress and explicit review in one local dashboard. It does not connect computers or silently merge agent work.

## Features

- Project CRUD, persistent SQLite records, health endpoint and live WebSocket activity.
- Capability-based simulated agent scheduling, concurrency, cancellation and bounded manual retry.
- Project-bound inboxes, broadcasts, replies, shared context and dependency-aware tasks.
- Actual local Git worktrees, file diffs, attributed commits and review/approval before merge.
- Real Codex CLI execution through its existing supported login; a common Codex/Claude adapter interface and provider-status checks.
- Bounded delegation, validated file/message proposals, progress streaming and process-tree cancellation/recovery.
- Dark React + TypeScript dashboard built with Vite and Tailwind CSS.

## Technology stack

| Layer | Technology |
|---|---|
| Dashboard | React, TypeScript, Vite, Tailwind CSS |
| Local API and orchestration | Python, FastAPI, asyncio, WebSockets |
| Persistence | SQLite with additive schema migrations |
| Agent work isolation | Local Git branches and worktrees |
| Real providers | Codex CLI, Google Antigravity CLI (`agy`), and Claude Code CLI adapters |

## Phase status

| Phase | Delivered | Status |
|---|---|---|
| 1 — Foundation | Dashboard, FastAPI, SQLite, project CRUD, activity WebSocket, Windows scripts | Complete |
| 2 — Agent engine | Simulated agents, capability assignment, concurrent tasks, retries | Complete |
| 3 — Communication | Persistent bus, shared context, dependencies and collaboration demo | Complete |
| 4 — Workspace safety | Authorized repositories, isolated worktrees, diffs, approvals and local merges | Complete |
| 5 — Real providers | Codex adapter, bounded CLI turns, recovery and provider detection | Codex verified; Claude adapter implemented |
| 5.1 — Cross-provider | Real Codex ↔ Antigravity Backend/Frontend collaboration & integration | Codex + Antigravity verified on Windows; Codex–Claude pending Claude login |

## Architecture

![CodeFlux local architecture](assets/architecture.svg)

The dashboard and backend use one loopback-only URL. The scheduler dispatches task work to simulated adapters or a selected real CLI adapter. Agent communication goes through the project-scoped bus; files go to task worktrees; the user reviews contributions before a local integration-branch merge. Authenticated CLI calls reach their providers over the Internet, but that does not expose the CodeFlux server or create a PC-to-PC agent network.

![Agent task, delegation and review workflow](assets/agent-workflow.svg)

![Project-scoped message flow](assets/communication-flow.svg)

See [system architecture](docs/architecture/SYSTEM_ARCHITECTURE.md), [agent communication](docs/architecture/AGENT_COMMUNICATION.md), [task delegation](docs/architecture/TASK_DELEGATION.md), [workspace management](docs/architecture/WORKSPACE_MANAGEMENT.md) and [recovery](docs/architecture/RECOVERY_SYSTEM.md).

### Collaboration illustration

![Illustration of a contract request, reply and prerequisite handoff](docs/assets/collaboration.gif)

This GIF is an illustration of the simulated calculator workflow, not a recording or a real-provider demo. No actual dashboard screenshot is included; the repository does not currently contain a verified screenshot.

## Windows quickstart

Requirements: Windows, Python 3.11+, Git 2.38+ for worktree features, and Node.js 22.22.2+, 24.15+ (recommended), or 26+ with npm. Initial setup needs access to package registries.

```powershell
git clone --branch working_flux https://github.com/aarav-pb02/codeflux.git
Set-Location codeflux
.\start.ps1
```

Open **http://127.0.0.1:8000**. `start.ps1` prepares missing local dependencies/build output and runs FastAPI, which serves the production frontend and API from this one URL. Keep the terminal open; press Ctrl+C there to stop the app. For setup or rebuild after source changes, run `.\setup.ps1` first. Use `.\start.ps1 -Port 8001` if port 8000 is occupied. An optional repository root can be authorized at launch with `.\start.ps1 -RepositoryRoot 'C:\projects'`.

The local database remains `data/conflux.db` to preserve prior project data. It and worktree state are ignored by Git. Back up the database, workspace state, and bound repositories together; see [workspace management](docs/WORKSPACES.md).

## Configure and use providers

Open **Agents → Detect & refresh providers**. Codex CLI uses its own existing authenticated session; CodeFlux does not read or copy its credentials. Register a real agent with provider `codex`, add it to the project, and create a task using the **Real Codex CLI** provider. **Tasks → Run REAL collaboration** creates real Codex work and delegated review when configured; it does not claim cross-provider work unless a Claude agent is actually available and succeeds.

Claude Code CLI 2.1.358 is installed in the current development environment but has **no authenticated session**. To authenticate on your own computer, run `claude auth login` and then `claude auth status` in PowerShell; complete sign-in in Claude’s browser flow. Return to CodeFlux and refresh provider detection. Never paste credentials or login codes into prompts. See [provider setup, limits and security](docs/PROVIDERS.md).

## Workspace and collaboration behavior

The scheduler assigns tasks by capability and agent availability. Agents receive bounded project context and relevant inbox items. A real provider can propose structured file edits, messages and bounded delegation; CodeFlux validates and applies edits within its assigned worktree. A model cannot directly approve, merge, push, or run arbitrary shell commands. User approval is required before each contribution is merged into the dedicated local integration branch.

Failed, cancelled and interrupted task work is retained. Disconnects do not trigger an unbounded conversation or automatic retry. Restart recovery marks interrupted runs; a user can explicitly retry into a fresh worktree while the old contribution remains inspectable. Read the [recovery design](docs/architecture/RECOVERY_SYSTEM.md) for details.

## Verify

```powershell
.\.venv\Scripts\python.exe -m pytest -q
Push-Location frontend
npm test
npm run build
Pop-Location
```

Verified on Windows/Python 3.14/Node 24: **126 backend tests passed**, **33 frontend tests passed**, and the production frontend build succeeded. The backend suite emits one existing Starlette/httpx deprecation warning. Two real Codex CLI processes completed a shared calculator task through CodeFlux, exchanged a delegated review, and produced contributions that were explicitly merged in a disposable validation repository; all four generated unittest cases passed after integration. Cancellation, forced disconnect and backend-restart recovery were exercised with actual Codex processes. This evidence does **not** establish Codex–Claude collaboration. See [Phase 5 validation details](docs/VALIDATION_PHASE5.md) and the [recorded error index](docs/errors/README.md).

## Limitations and roadmap

- One local computer and one loopback-only backend; no distributed agent network or desktop packaging.
- Codex ↔ Antigravity (`agy`) cross-provider collaboration is verified on Windows (Backend + Frontend demo merged cleanly on integration branch). Claude’s adapter is present pending Claude authentication; Freebuff remains unavailable.
- The application has no user authentication and stores local project data unencrypted. Do not expose it through a public proxy or submit secrets in prompts.
- Windows is the verified platform. Real CLI token usage is checked after responses, so it is not a hard upstream spend cap.
- Current integration merges stay local; CodeFlux does not push agent branches to a remote.
- Next milestone: authenticate Claude, run a real Codex↔Claude task, and verify messages, cancellation, disconnect recovery and result integration before marking Phase 5.1 complete.

## Documentation and contribution

- [Windows setup](docs/setup/WINDOWS_SETUP.md) · [provider setup](docs/setup/PROVIDER_SETUP.md) · [troubleshooting](docs/setup/TROUBLESHOOTING.md)
- [Phase records](docs/phases/) · [error records](docs/errors/README.md) · [development guide](docs/development/DEVELOPMENT_GUIDE.md)
- [Working guide](WORKING.md) · [current verified state](PROGRESS.md) · [maintenance prompt](MASTER_PROMPT.md)

Contributions are welcome on `working_flux`. Follow [CONTRIBUTING.md](docs/development/CONTRIBUTING.md), run the checks above, and describe observable behavior and limitations. No `LICENSE` file is present, so this repository does not currently state an open-source license; ask the maintainers before redistributing it under assumed terms.
