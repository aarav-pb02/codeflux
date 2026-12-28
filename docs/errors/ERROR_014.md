# Live localhost checks timed out from the sandbox

**Status:** Resolved environment issue

## Recorded symptom or finding

The browser and a sandbox HTTP check reported a connection timeout even though the sandbox-launched server printed a listening message.

## Cause

The restricted execution surface could not provide the required host-visible loopback access.

## Resolution

Stopped that server session and, with approval, ran the server on the host while still binding only to 127.0.0.1.

## Verification and limits

Real HTTP CRUD, production assets, WebSockets and browser checks passed afterward. No bind-address or firewall protection was weakened.

## Evidence

start.ps1; docs/CONNECTIVITY.md

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
