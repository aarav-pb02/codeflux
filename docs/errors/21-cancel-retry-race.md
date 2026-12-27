# Cancellation and immediate retry could overlap attempts

**Status:** Fixed review finding

## Recorded symptom or finding

Review identified a race where retrying a cancelled task before its old coroutine finalized could replace job bookkeeping and allow stale progress/finalization to touch the new attempt.

## Cause

Cancellation persisted a terminal state before the old job fully exited.

## Resolution

Waited for cancellation completion, rejected retry while old work remained, skipped tracked job IDs during dispatch, and matched progress/finalization to the current attempt.

## Verification and limits

test_cancellation_finishes_before_retry_is_accepted and test_concurrent_retry_claims_only_one_new_attempt passed.

## Evidence

backend/scheduler.py; tests/test_engine.py

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
