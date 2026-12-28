# Workers must start only after claims commit

**Status:** Fixed review finding

## Recorded symptom or finding

Review identified that scheduling a coroutine before the claim/audit transaction committed could leave execution detached from a rolled-back claim.

## Cause

The early dispatcher created job tasks while building its transaction.

## Resolution

Collected successful claims, committed the transaction, then launched workers while still holding the scheduler lock.

## Verification and limits

Concurrency, duplicate-start and database uniqueness tests passed.

## Evidence

backend/scheduler.py; tests/test_engine.py

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
