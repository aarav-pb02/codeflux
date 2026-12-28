# Communication test mocked the wrong URL prefix

**Status:** Fixed test-fixture defect

## Recorded symptom or finding

The new CommunicationPanel tests failed with TypeError: messages is not iterable.

## Cause

The mock recognized /messages?... but the real API helper requests /api/messages?.... The unmatched mock returned no message array.

## Resolution

Corrected the mocked route and made its project filtering mirror the actual API.

## Verification and limits

Focused communication tests passed after correcting the fixtures; full frontend verification later passed.

## Evidence

frontend/src/CommunicationPanel.test.tsx; frontend/src/api.ts

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
