# Overlapping dashboard requests could overwrite fresher data

**Status:** Fixed review finding

## Recorded symptom or finding

Review identified the possibility of a slower earlier API refresh overwriting a newer WebSocket-driven refresh. No fabricated production trace is asserted.

## Cause

Multiple concurrent loads updated the same React state without checking request order.

## Resolution

Added a monotonically increasing load-request guard; only the latest response updates the dashboard.

## Verification and limits

Existing dashboard and WebSocket refresh tests passed. No dedicated reordered-network test was recorded at the original fix.

## Evidence

frontend/src/App.tsx; frontend/src/App.test.tsx

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
