# CDN documentation viewer conflicted with local CSP

**Status:** Fixed review finding

## Recorded symptom or finding

Review found that default CDN-dependent API documentation assets conflicted with the application self-only content policy. This was identified by inspection, not a claimed end-user outage.

## Cause

The default documentation viewer expects external scripts/styles while the local app deliberately restricts asset sources.

## Resolution

Disabled CDN documentation viewers and documented the machine-readable /openapi.json endpoint.

## Verification and limits

The application build and API checks passed; the README no longer advertises a non-working interactive viewer.

## Evidence

backend/main.py; docs/TECHNICAL.md

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
