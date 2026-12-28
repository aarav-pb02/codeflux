# SQLite connections needed explicit closing

**Status:** Fixed review finding

## Recorded symptom or finding

Review identified that sqlite3 connection context management commits or rolls back transactions but does not itself close the connection. A measured connection-leak incident was not claimed.

## Cause

The first helper returned a connection that callers used only as a transaction context manager.

## Resolution

Converted connect() into a context manager with explicit close() in finally, retaining atomic commit/rollback behavior.

## Verification and limits

CRUD, concurrent creation, restart persistence and rollback tests passed.

## Evidence

backend/database.py; tests/test_api.py

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
