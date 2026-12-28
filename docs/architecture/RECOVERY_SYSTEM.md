# Cancellation and recovery

Task execution persists its task state, provider run, attempt, current turn, progress and process identity. Cancellation, timeout, provider exit and disconnect become explicit terminal/interrupted states with an error description. Worktrees and unfinished files are retained for inspection.

On Windows, a Job Object contains the launcher and its CLI descendants so cancellation or backend shutdown terminates the process tree. On supported POSIX execution, the runner uses a process group and watches parent EOF. Disconnect detection reaps child processes instead of leaving them detached. Startup marks previously running tasks and provider runs interrupted; it does not restart them or consume provider quota through implicit retries.

Retry is a user action and creates a fresh worktree/attempt. The bounded retry context can reference retained code and review/delegation outcomes; old workspace state remains available. Duplicate task claims and provider progress IDs are guarded by persisted state/idempotency checks. Delegation budgets survive retry so repeated attempts cannot generate an unbounded task tree.

Workspace contribution recovery reconciles interrupted merges against recorded candidates and current integration ancestry. It does not force-reset branches, erase conflicting files or auto-resolve a merge. The user reviews and approves again if the target changed.

Actual Phase 5 recovery checks used real Codex processes: cancellation, forced disconnect and backend termination during a CLI request. The disconnected and interrupted work were manually retried successfully. See [validation evidence](../VALIDATION_PHASE5.md) and [error history](../errors/README.md).
