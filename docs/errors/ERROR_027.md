# Mock response incorrectly returned null correlation ID

**Status:** Fixed test-fixture defect

## Recorded symptom or finding

Two communication tests then failed with Cannot read properties of null (reading slice).

## Cause

The mock spread the submitted null correlation_id over its generated response instead of modeling the server-created root thread ID.

## Resolution

Normalized mocked responses to generate a non-null root correlation ID, as the actual bus does.

## Verification and limits

User-message, error/retry-key and thread tests passed. This was not presented as a production server correlation bug.

## Evidence

frontend/src/CommunicationPanel.test.tsx; backend/communication.py

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
