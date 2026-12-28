# Git ref transaction rejected Windows text-mode line endings

**Status:** Fixed publication-tooling issue.

## Recorded symptom

During the requested commit-attribution correction, Git rejected the transactional ref-update input with `fatal: unknown command: start?`. This occurred before either branch changed.

## Cause

The Python helper used text-mode subprocess input on Windows. The Git ref-transaction protocol needed literal LF-terminated commands; Windows newline conversion interfered with parsing.

## Resolution

Sent the protocol as explicit UTF-8 bytes. A binary-LF `start`/`abort` transaction check succeeded. The verified recovery bundle was reused without overwriting it, and expected old ref values plus atomic force-with-lease publication remained enforced.

## Verification

All four existing published commits were rebuilt with the verified repository owner's author and committer identity. Every rebuilt commit retained its original file tree. Both remote branches matched the rewritten head, and GitHub's commit API recognized the requested owner. Only this repository's local Git identity was updated; global identity was not changed.
