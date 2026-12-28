# Deprecated whatwg-encoding warning

**Status:** Resolved dependency warning

## Recorded symptom or finding

The original npm installation emitted the whatwg-encoding deprecation warning.

## Cause

The earlier jsdom dependency tree still used the deprecated package.

## Resolution

The jsdom 31.3.0 update replaced the old test dependency tree.

## Verification and limits

The later clean setup installation no longer emitted that earlier deprecation notice; tests passed.

## Evidence

frontend/package-lock.json

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
