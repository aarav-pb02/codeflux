# PowerShell junction fixture argument binding

**Status:** Fixed test fixture.

## Recorded symptom or finding

The new Windows junction test failed while creating its fixture through PowerShell -Command.

## Resolution

The command-string invocation did not populate positional args as intended. Test-only paths now pass through named child-process environment variables and remain literal data.

## Verification

A real junction is created in the temporary test worktree and outside-directory reads are rejected with 403.
