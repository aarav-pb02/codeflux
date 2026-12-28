# Git metadata scan raced a disappearing temporary file

**Status:** Fixed application defect found during final full regression.

## Recorded symptom

The full run returned 124 passed/1 failed. The concurrent target-advancement test failed because `.git/worktrees/<workspace>/HEAD.lock` disappeared between directory enumeration and `lstat`. The prior 120-test run had passed; the race was intermittent.

## Resolution

Git legitimately renames/removes lock files and temporary object files during parallel worktree operations. The scanner now skips entries that have disappeared at `lstat`; every entry still present retains the same link/hardlink/configuration validation. Other filesystem errors are not swallowed. No Git safety control, ref approval or isolation boundary was relaxed.

## Verification

A deterministic test removes a Git lock exactly when the scanner inspects it and verifies repository inspection succeeds. That regression and the originally failing concurrent-target test both passed (2 focused tests). Final full-suite results are recorded in PROGRESS.md; the failed run is not represented as successful.
