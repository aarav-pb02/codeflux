# System architecture

CodeFlux runs on one Windows-first development computer. The React UI, FastAPI service, SQLite database, local agent processes and Git worktrees are components of one application, not independent machines.

```mermaid
flowchart LR
  U[Developer] -->|HTTP commands| UI[React dashboard]
  UI <-->|WebSocket activity| API[FastAPI]
  UI -->|REST| API
  API --> SCH[Scheduler]
  SCH --> SIM[Simulated provider]
  SCH --> CLI[Provider adapter]
  CLI --> CODEX[Codex CLI]
  CLI --> CLAUDE[Claude Code CLI]
  API <--> BUS[Project message bus]
  API <--> DB[(SQLite schema v5)]
  API --> WM[Workspace manager]
  WM --> WT[Per-task Git worktrees]
  WT --> REVIEW[Contribution review]
  REVIEW -->|explicit user approval| INT[Local integration branch]
```

The backend serves the built React application and `/api` from one loopback origin. WebSocket events prompt the UI to refresh authoritative records; SQLite stores projects, agents, tasks, messages, provider runs, workspace metadata and activity. Schema migrations are additive and versioned.

The scheduler claims a task and agent transactionally, then dispatches bounded asynchronous execution. The provider interface covers discovery/availability, execute, cancellation, progress, errors and returned structured actions. Simulated execution is separate from real CLI execution. A real task never silently falls back to a simulation.

CLI adapters use the provider's supported authenticated command-line interface. The CLI owns authentication. CodeFlux supplies bounded, selected project context and receives structured proposals; it validates proposals against task/project/workspace authority before applying file and message actions. Models do not get arbitrary shell access, integration approval or remote Git access.

The message bus stores project-bound messages and delivers through recipient inboxes with correlation and duplicate-protection keys. Workspace files are isolated in task-assignment worktrees. A submitted contribution is reviewed against recorded source and target commits; only a user-approved snapshot can advance CodeFlux's local integration branch.

**Network boundary:** the application binds to `127.0.0.1`. There is no PC-to-PC agent transport. An authenticated CLI may make its normal outbound provider request over the Internet; that is not a connection between CodeFlux instances.

For component details see [communication](AGENT_COMMUNICATION.md), [delegation](TASK_DELEGATION.md), [workspaces](WORKSPACE_MANAGEMENT.md), [recovery](RECOVERY_SYSTEM.md), [technical reference](../TECHNICAL.md) and [connectivity boundaries](../CONNECTIVITY.md).
