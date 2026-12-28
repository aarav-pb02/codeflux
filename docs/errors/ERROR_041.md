# Potential Git subprocess pipe deadlock

**Status:** Fixed review finding.

## Recorded symptom or finding

Review found that writing all stdin before draining stdout could deadlock a sufficiently large Git batch. This was a code-review finding, not a measured production hang.

## Resolution

Git stdin writing and bounded stdout/stderr reading now run concurrently. Early pipe closure preserves actual stderr; timeouts kill/reap the process and report the command and duration.

## Verification

A real cat-file batch exchanges 3,000 inputs and about 3 MiB of output; the final full backend suite passes.
