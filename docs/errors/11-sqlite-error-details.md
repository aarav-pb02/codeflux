# Database errors needed actionable API details

**Status:** Fixed review finding

## Recorded symptom or finding

The API initially lacked a SQLite-specific error response, leaving database failures as generic server errors.

## Cause

The initial request layer did not translate sqlite3.Error into useful local API detail.

## Resolution

Added a 503 SQLite error handler and kept project/activity mutations in the same transaction.

## Verification and limits

test_database_error_details_and_atomic_rollback deliberately removes the activity table in an isolated test DB, verifies the actual error text and confirms no partial project remains.

## Evidence

backend/main.py; tests/test_api.py

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
