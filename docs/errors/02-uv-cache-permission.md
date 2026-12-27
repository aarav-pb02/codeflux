# uv cache persistence denied

**Status:** Resolved environment issue

## Recorded symptom or finding

Observed repeated warnings that uv could not persist a temporary interpreter-cache file: Access is denied (os error 5).

## Cause

The sandbox-selected default cache location was not writable.

## Resolution

Directed uv to a workspace-local cache. Setup uses a project-local data/setup-cache path rather than changing global permissions.

## Verification and limits

Interpreter discovery, environment creation and dependency installation succeeded with the explicit cache.

## Evidence

setup.ps1

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
