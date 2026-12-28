# Short test temporary directory parent missing

**Status:** Resolved test setup issue.

## Recorded symptom or finding

The first pytest run with a shorter explicit basetemp failed because its parent directory had not been created.

## Resolution

Created the authorized parent directory once, then used distinct temporary roots for focused and final verification. No application data directory was removed.

## Verification

The final backend suite completes with all 109 tests passing.
