# Real execution retained legacy simulated labels

**Status:** Fixed integration finding.

## Recorded symptom or finding

The first live run exposed a SIMULATED starting message for a real CLI task. Review also found fixed simulated labels in workspace cards, bus notifications and commit author annotations.

## Resolution

Task/agent/workspace/result labels and commit attribution now derive from the actual provider. Provider-neutral bus events no longer falsely claim simulation. Old immutable validation commits are retained rather than rewritten.

## Verification

Browser inspection displays REAL codex, actual delegated IDs, reported tokens and process history; explicit simulation remains labelled.
