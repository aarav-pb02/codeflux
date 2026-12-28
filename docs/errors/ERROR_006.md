# Historical parse5 denial-of-service audit finding

**Status:** Resolved dependency finding

## Recorded symptom or finding

A historical npm audit reported a high-severity parse5 low-surrogate-pairing denial-of-service advisory through the earlier jsdom version.

## Cause

The original jsdom test dependency included the affected parse5 range.

## Resolution

Updated jsdom to 31.3.0 and regenerated the dependency lockfile.

## Verification and limits

The subsequent audit reported zero vulnerabilities at that time; DOM tests passed with the updated test environment.

## Evidence

frontend/package.json; GHSA-wp8c-jm64-5g84

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
