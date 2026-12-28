# Connections: what is actually connected?

## One computer, one application

Codeflux currently connects **software components on one physical computer**, not separate PCs. Agents are simulated asyncio workers within the local Python server, not separate machines or independent model accounts.

![Runtime architecture](assets/architecture.svg)

| Path | Transport | Address / boundary |
|---|---|---|
| Browser → backend commands | HTTP JSON | `http://127.0.0.1:8000/api/*` |
| Backend → dashboard activity | WebSocket notifications | `ws://127.0.0.1:8000/ws/activity` |
| Browser → production frontend assets | HTTP | Same FastAPI URL; `/assets/*` |
| Scheduler → simulated providers | Python async calls | Same process; at most four running tasks |
| Agent → agent | Persistent internal message bus | Project-scoped messages and per-agent inboxes |
| Runtime → state | SQLite transactions | Local `data/conflux.db` |
| Developer → GitHub | Authenticated Git/API operations | Source publication, outside normal app execution |

`127.0.0.1` is the loopback address of the computer making the request. Another PC using `127.0.0.1:8000` addresses **itself**, not this computer. Running Codeflux on two PCs creates two independent applications and databases. There is no state synchronization, agent cluster or shared remote execution.

## Command and update flow

1. The user creates a project/task or sends a message in React.
2. FastAPI validates the request and commits state in SQLite.
3. The scheduler claims eligible work once, respecting agent capabilities, concurrency and completed prerequisites.
4. Simulated providers execute, report progress and interact through bound project/agent communication interfaces.
5. WebSocket events tell the dashboard to refresh authoritative API state. The UI is not the durable message queue.
6. Results, attempt history, messages and context survive restart. Interrupted work is marked safely rather than automatically rerun.

## Agent isolation

The message bus validates project membership for sender and recipient, rejects cross-project correlation references, and records recipient-specific delivery/consumption. User HTTP messages always identify their sender as `user`. Agents receive concise capability-relevant context instead of entire conversation histories. Project-local dependencies cannot reference other projects or form cycles.

This is application-level scope checking inside a single-user local tool, not authentication between remote computers. The database ownership lease prevents two backend processes from executing the same queue. It is not a distributed lock or a cluster coordinator.

## Development mode

Vite's local development server proxies API and WebSocket paths to the backend on port 8000. Production needs only the single FastAPI URL. The browser and backend still run on the same computer in both modes.

## What GitHub does

The `codeflux` repository contains application source and documentation. `main` is the published baseline and `working_flux` is the development branch. Developers can clone/pull source on another computer, but must run setup there and will have independent local data. No project database, credentials, runtime logs or package installation directories are uploaded.

## Future multi-PC support

Remote execution is not implemented or authorized by this document. It would require an explicit future scope and security design covering authentication, authorization, secure transport, resource ownership, distributed job/delivery semantics and recovery. Do not expose the current unauthenticated localhost server by changing the bind address or forwarding its port.

## Local Git isolation (Phase 4)

FastAPI now launches bounded Git subprocesses on the same computer. Authorized repositories retain Git objects/refs and worktree administrative metadata; actual agent files live in managed per-task worktrees under data/workspace-state. Worktrees share local Git objects, not working files. The existing bus carries the calculator contract; WebSockets announce workspace/review changes. Approved merges only advance a dedicated local integration branch. No fetch, push, SSH, PC-to-PC link or provider connection is added. See [WORKSPACES.md](WORKSPACES.md).

## Authenticated provider requests (Phase 5)

The app remains single-computer/localhost-only. Actual Codex/Claude CLI subprocesses make their normal authenticated outbound requests to their supported provider; provider access therefore needs Internet connectivity and account permission/quota. This is distinct from exposing the Conflux HTTP server or connecting PCs. Existing CLI authentication stays with the CLI. Relevant code/context leaves the machine as part of an authorized real task; local Git operations still never push/fetch. Models cannot access Conflux's Git approval API directly. See [PROVIDERS.md](PROVIDERS.md).
