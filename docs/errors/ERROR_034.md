# Intentional failure and timeout scenarios

**Status:** Expected tested behavior

## Recorded symptom or finding

Controlled provider failure at 60%, communication timeouts, prerequisite failures and guarded 403/409/422 responses appear during tests and configured demonstrations.

## Cause

These cases deliberately exercise error handling, cancellation, scope validation and bounded retry.

## Resolution

Keep clear error details, preserve attempt history, repair prerequisites before dependent retry, and never convert expected negative-path tests into fake successes.

## Verification and limits

Failure/retry, timeout cleanup, cross-project, dependency and changed-contract validation tests pass by asserting the expected failures.

## Evidence

tests/test_engine.py; tests/test_communication.py

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
