# Empty existing file mistaken for missing

**Status:** Fixed review finding.

## Recorded symptom or finding

Review found that truthiness-based version selection treated an existing zero-byte file as missing.

## Resolution

Safe file writes now track creation explicitly and compare the actual original bytes, including empty bytes.

## Verification

The real Git test updates a tracked empty file, commits it and confirms ignored files are excluded.
