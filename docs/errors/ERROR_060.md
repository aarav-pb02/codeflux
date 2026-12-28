# Manual retry needed retained code and existing delegation context

**Status:** Fixed recovery review finding.

## Recorded symptom or finding

Review identified that a fresh retry worktree alone did not tell the provider about prior generated files and completed delegated reviews, risking duplicate proposals.

## Resolution

The broker includes bounded retained-code context and persisted existing delegation records. Root-linked delegation counts include earlier attempts; children cannot redelegate. Files are explicitly proposed again, never silently copied.

## Verification

An offline protocol test disconnects after review, retries, consumes retained code/context and verifies exactly one child task remains. Actual CLI disconnect and backend-loss retries also completed.
