# Historical @vitest/mocker audit findings

**Status:** Resolved dependency finding

## Recorded symptom or finding

A historical npm audit reported moderate @vitest/mocker path-traversal and mock-registration code-injection advisories in the then-installed test stack.

## Cause

The earlier Vitest dependency range resolved to an affected mocker package.

## Resolution

Updated Vitest to 5.1.2 and retained the verified lockfile. This was a test-tool update, not implementation of any exploit.

## Verification and limits

The follow-up audit at that point reported zero vulnerabilities; frontend tests and build passed. Current audits must be rerun rather than inferred from this historical note.

## Evidence

frontend/package.json; GHSA-82fw-gwwq-j7x9; GHSA-qxg6-89mg-rqv8

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
