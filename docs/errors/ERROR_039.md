# Windows Git reference path length

**Status:** Fixed application issue.

## Recorded symptom or finding

Focused real-worktree tests failed first with Git Filename too long, then Windows could not inspect a long reflog path under the sandbox temporary root.

## Resolution

Long task/ref names compounded the deeply nested Windows test directory. Git subprocesses now set core.longpaths=true per command; task branch names use a compact unique workspace UUID. Tests use an explicit shorter authorized temporary root. No global long-path setting changed.

## Verification

All 25 workspace tests and the live demo pass. Very deep user-selected Windows paths may still require a shorter checkout directory.
