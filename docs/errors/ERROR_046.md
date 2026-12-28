# Windows hidden Git marker overwrite fixture

**Status:** Fixed test fixture.

## Recorded symptom or finding

The ownership-tampering test hit PermissionError opening Git's hidden .git marker with write/create mode.

## Resolution

The test now updates the existing marker through r+b instead of creating/truncating it with w. Production editing already uses update handles and blocks .git access.

## Verification

The real marker-tampering test receives 403 and the outside file remains unchanged.
