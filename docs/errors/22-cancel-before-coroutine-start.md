# Cancelled-before-start jobs need shutdown recovery

**Status:** Fixed review finding

## Recorded symptom or finding

A coroutine cancelled before it begins cannot execute its own finally block. A separate observed user outage was not claimed.

## Cause

Only worker-level cleanup would leave an early-cancelled claim marked running.

## Resolution

Added shutdown fallback updates for any remaining running tasks/attempts and retained startup interrupted-task recovery.

## Verification and limits

Restart recovery and ownership-lock tests passed; actual server stop/start checks retained history and marked interrupted work safely.

## Evidence

backend/scheduler.py; tests/test_engine.py

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
