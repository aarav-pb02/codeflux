# Task assignment and delegation

The scheduler selects an enabled, idle, project-authorized agent whose capabilities match a task. Claims and state transitions are persisted before execution begins. Work runs asynchronously with a global concurrency limit and at most one active task per agent. Tasks with dependencies wait without holding an agent; cycles and cross-project dependencies are rejected.

```mermaid
flowchart TD
  C[Create task] --> D{Prerequisites complete?}
  D -->|No| Q[Wait queued]
  Q --> D
  D -->|Yes| M[Match capability and idle agent]
  M --> X[Execute bounded provider turns]
  X -->|Validated delegation proposal| N[Create child task and bus handoff]
  N --> M
  X -->|Result| R[Persist result and progress]
  R --> I[Submit contribution for review]
  I --> A[User approves and merges explicitly]
```

The real provider protocol caps calls per attempt, response wait, total execution time and reported token usage; current root delegation count is also bounded and persisted across retries. Child tasks cannot redelegate and get one attempt. Provider token totals arrive after a response, so they are not a guaranteed upstream spend cap. Failure is surfaced; retries are manual to avoid uncontrolled loops.

Real agents propose structured edits, communication actions and delegation. CodeFlux checks project membership, task ownership, capabilities, message limits and workspace file versions before accepting actions. A real provider cannot commit, approve, merge or push. Results, task IDs, status and process records remain inspectable in the dashboard.

See [provider limits](../PROVIDERS.md), [workspace review](WORKSPACE_MANAGEMENT.md) and [restart/disconnect recovery](RECOVERY_SYSTEM.md).
