# Stale and conflicted contributions need explicit rejection

**Status:** Fixed review finding.

## Recorded symptom or finding

The editor freeze list initially omitted stale/conflicted contributions although resubmission correctly required rejecting them.

## Resolution

Edit/commit freeze rules now cover pending, approved, merging, merged, stale and conflict states. Rejection retains the branch/files and permits another review cycle.

## Verification

Stale target approval, conflict detection, rejection and reapproval tests pass; UI shows the retained-work policy.
