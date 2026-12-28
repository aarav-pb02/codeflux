# Local workspace and Git guide

Phase 4 uses real local Git operations with simulated agents. Git 2.38+ is required for Git features; projects, messaging and standalone simulations remain usable without it. No remote Git command, real AI provider or PC-to-PC connection is implemented.

## Authorize a repository

Run ` .\start.ps1 -RepositoryRoot 'C:\projects' ` from the application directory. This authorizes the named directory and its descendants for this process only. The app directory and managed demo directory are defaults. On **Files**, choose a project, enter its absolute primary repository path, optionally choose a local base branch, check the consent box and authorize. The repository must have an initial commit. New task assignments for that project receive separate worktrees and unique `codeflux/t/<workspace-id>` branches. Existing tasks are not retroactively moved.

Only startup-authorized local directories are accepted. UNC paths, traversal, junctions, symlinks, hardlinks, bare/linked primary repositories, submodules, case-colliding trees, external object stores and execution-related Git configuration are rejected. Git system/global configuration, hooks, filters, fsmonitor and interactive authentication are disabled or rejected for application operations. No global Git or Windows setting changes.

The initial worktree contains the selected **committed** integration tree, not the user's staged, unstaged or untracked files. File writes use bound workspace capabilities and version checks. The UI reports stale-file conflicts; reload and review before saving again. Only regular bounded files are accessible. Limits: 1 MiB/file, 2,048 files, 32 MiB/tree; 30,000 Git metadata entries, 220 characters per relative path; Git commands have bounded output and a 30-second timeout. Use shorter local directory paths if Windows reports a path-length error. Sensitive filenames and Git execution settings cannot be edited/committed by agents.

These are application/API controls for the simulated provider, **not an operating-system sandbox against malicious programs running as the same Windows user**. Do not authorize hostile repositories or concurrently tamper with their Git internals. Future real providers require a separately reviewed process/filesystem sandbox.

## Work and review

1. On **Tasks**, choose the authorized project. Under optional file changes, provide an array such as `[{"path":"src/example.txt","action":"write","content":"Hello\n"}]`. Use `"action":"delete"` for removal. At most 20 requested file operations are accepted. The existing controlled-failure/cancellation controls also work with real isolated edits.
2. On **Files**, select the agent/task worktree. Browse, read, create, edit or explicitly confirm deletion. The working diff compares actual file bytes with the assigned branch HEAD; ignored untracked files are excluded. Commit changes on that branch, then submit its exact clean commit for review. Optional task auto-submit performs only those last two actions.
3. On **Git changes**, select a contribution and inspect committed diffs, attribution, source commit and target commit. Approve the displayed snapshot or reject it with an optional note. **Approval alone does not merge.** Click **Merge approved changes** separately.
4. Merges advance `codeflux/integration/<repository-id>`, a dedicated local branch seeded from the chosen base. The original checked-out branch, original index and working files remain untouched. Browse the integrated Git tree to see the actual result. Updating a user's original branch is deliberately a separate manual Git decision.

Merge revalidates source/target commits, clean source files, stopped task execution and whether the integration branch is checked out anywhere. A changed target makes approval stale and requires another explicit review/approval. Conflicts are recorded without advancing the target or checking out conflict files. No reset, forced checkout, branch deletion, automatic conflict resolution or automatic cleanup occurs.

Rejected, failed, cancelled and interrupted work remains in its recorded worktree/branch. Reject a pending/stale/conflicted contribution before editing or resubmitting it. Merged contributions remain read-only in the dashboard. Retrying creates a new worktree from the current integration tip; previous unfinished work is retained rather than silently copied. Ownership, task/agent/attempt attribution, reviews and merge outcomes persist in SQLite. On restart, incomplete creation is marked retained; an interrupted merge is reconciled against its recorded candidate commit and current integration ancestry.

## Actual collaboration demo

Click **Run real Git demo** on Files or Git changes. This creates a retained temporary repository under `data/workspace-state/demo-repositories`, and concurrent backend/frontend tasks with separate worktrees. The backend publishes its calculator contract through the existing bus. The frontend requests/receives that contract and uses the actual reply in its written `frontend/client.json` and HTML. Both agents create actual files, commit and submit contributions.

Review/approve/merge each contribution. If you approved both before merging the first, review/approve the second again against the new integration tip. Then click **Verify combined demo**. Verification reads the integrated Git tree, checks matching exchanged contracts and runs four arithmetic cases only after the backend AST exactly matches the fixed built-in demo function. Arbitrary repository code is never executed. This verifies the calculator function and configuration, not a deployed backend or browser calculator service.

## Storage and recovery

SQLite schema v4 is additive. Keep `data/conflux.db`, `data/workspace-state` and every bound repository together when backing up. Worktree administrative metadata lives in the selected repository's `.git/worktrees`; copying only the database does not preserve worktree operation. Stop the app before backing up all parts. Do not delete a bound project/repository through the API: deletion is blocked to preserve its contributions. There is intentionally no destructive cleanup action in this phase.

Implementation: `workspace_manager.py`, `safe_files.py`, `git_runner.py`, `workspace_api.py` and `workspace_demo.py`; React uses `WorkspacePanel.tsx`. WebSocket `workspace.changed` notifications trigger authoritative API refresh. See `/openapi.json` for endpoint schemas.

Git plumbing references: [worktrees](https://git-scm.com/docs/git-worktree), [merge-tree](https://git-scm.com/docs/git-merge-tree), [atomic reference updates](https://git-scm.com/docs/git-update-ref).
