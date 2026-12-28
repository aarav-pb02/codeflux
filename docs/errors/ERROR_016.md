# Process inventory query denied

**Status:** Resolved tooling workflow

## Recorded symptom or finding

Get-CimInstance Win32_Process returned: Access to a CIM resource was not available to the client.

## Cause

The sandbox did not grant that process-inventory capability.

## Resolution

Used the already-known tool process sessions for stop/restart operations instead of changing permissions or installing an inventory workaround.

## Verification and limits

The intended server sessions were stopped and restarted successfully. The CIM permission itself was not changed.

## Evidence

WORKING.md

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
