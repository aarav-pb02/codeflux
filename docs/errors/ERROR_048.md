# Inline execution-related Git configuration

**Status:** Fixed review finding.

## Recorded symptom or finding

Review found that line-start-only key checks could miss a key placed immediately after a Git section header.

## Resolution

Validation now recognizes keys following a section header and rejects custom driver/default/worktree/include/filter configuration. Git subprocesses also disable all transport protocols and lazy object fetching.

## Verification

The inline core.worktree rejection test passes; ordinary repositories and all real Git workflows remain operational.
