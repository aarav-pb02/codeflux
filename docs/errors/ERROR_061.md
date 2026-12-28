# Multiple CLI events can share a progress milestone

**Status:** Fixed review finding.

## Recorded symptom or finding

Thread-start and turn-start events can legitimately have the same percentage, whereas the earlier simulation idempotency key used only the percentage.

## Resolution

Real progress messages use a per-attempt event sequence; original simulation behavior remains compatible. Only public milestone/summary data is emitted.

## Verification

Actual real-provider WebSocket progress and persisted conversation events were observed without duplicate-content key failures.
