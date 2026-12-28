# Windows report rejected Unicode arrow

**Status:** Resolved verification-tooling issue.

## Recorded symptom or finding

The live restart/data comparison completed its assertions, then its final print failed because the Windows cp1252 console could not encode an arrow.

## Resolution

Re-ran the check with process-only PYTHONIOENCODING=utf-8; no application or global console setting changed.

## Verification

The successful report confirms interrupted-task recovery, retained work, merged history, integrated verification and preservation of 167 prior rows/configurations.
