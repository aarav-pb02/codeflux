# Migration test still expected schema version 2

**Status:** Fixed test expectation

## Recorded symptom or finding

During Phase 3 development the existing migration test failed with: assert 3 == 2.

## Cause

The migration had correctly advanced the database to schema v3 while the old assertion still expected v2.

## Resolution

Updated the expected schema version while retaining checks that original project/activity records survived repeated startup.

## Verification and limits

The full 84-backend-test Phase 3 suite passed, followed by live comparison of pre-migration records.

## Evidence

tests/test_engine.py::test_phase1_migration_preserves_existing_data_and_is_repeatable

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
