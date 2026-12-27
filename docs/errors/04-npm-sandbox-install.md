# Initial npm install stalled under network restrictions

**Status:** Resolved environment issue

## Recorded symptom or finding

The initial sandbox npm install made no useful progress while the approved host-network installation completed.

## Cause

The first install was launched without working registry access in that tool environment.

## Resolution

Stopped the stalled attempt, installed using approved registry access, and moved accidental intermediate cache files out of outputs.

## Verification and limits

npm test and npm run build completed; package-lock.json was retained.

## Evidence

frontend/package-lock.json; setup.ps1

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
