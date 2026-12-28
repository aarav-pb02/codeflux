# Workspace management

Users authorize local Git repository roots at startup and bind projects to an authorized repository. CodeFlux validates Git availability, repository identity, path containment, filesystem links and execution-related Git configuration. UNC and unsafe linked paths are refused. Authorization is local to the running application configuration; CodeFlux does not grant OS isolation from other programs running as the same user.

Each assignment receives a unique branch and isolated Git worktree based on committed repository state. Agent files are not shared by writing into the user's currently checked-out worktree. Version checks detect stale edits. Additions, modifications, deletions, file diffs, commits and attribution are recorded against the assigned task and agent.

Contributions are immutable review snapshots tied to source and target commits. The user can inspect, reject or explicitly approve one. Merge revalidates those references and advances a dedicated local integration branch only if the approved result still applies. Conflicts are reported without destructive automatic resolution. Nothing pushes to a remote. The original checkout, index and uncommitted work remain untouched by normal task operations.

Failed or cancelled work and branches remain available for recovery. Retry starts in a new worktree; previous files are not silently copied or discarded. Workspace metadata and recovery decisions are persisted in SQLite. Keep the database, workspace-state directory and bound Git repositories together in backups.

Exact limits and authorization steps are in [WORKSPACES.md](../WORKSPACES.md).
