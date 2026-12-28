# Historical tinypool audit findings

**Status:** Resolved dependency finding

## Recorded symptom or finding

A historical npm audit reported critical prototype-pollution-to-code-execution gadget advisories in the earlier tinypool dependency.

## Cause

The original Vitest tree resolved an affected worker-pool version.

## Resolution

Updated Vitest to 5.1.2, which replaced the affected dependency tree; no exploit or cryptographic attack was implemented.

## Verification and limits

The follow-up audit reported zero vulnerabilities at that time, and frontend tests passed.

## Evidence

frontend/package-lock.json; GHSA-5gmw-xhrv-c9v3; GHSA-85c8-ppgw-ccpr

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
