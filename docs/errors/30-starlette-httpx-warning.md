# Starlette TestClient/httpx deprecation

**Status:** Known open upstream warning

## Recorded symptom or finding

The backend suite emits a StarletteDeprecationWarning that using httpx with starlette.testclient is deprecated and mentions httpx2.

## Cause

The installed upstream test-client compatibility path is deprecated.

## Resolution

No unsupported or unverified dependency substitution was made merely to hide the warning. Keep it visible and evaluate a supported migration separately.

## Verification and limits

The actual Phase 3 run passed 84 backend tests with one warning. A passing suite does not mean the warning was fixed.

## Evidence

requirements.txt; tests/test_api.py; PROGRESS.md

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
