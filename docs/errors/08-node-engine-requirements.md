# Node prerequisite documentation was too permissive

**Status:** Fixed review finding

## Recorded symptom or finding

Review found that the earlier Node 22.12+ prerequisite did not satisfy the updated jsdom engine declaration. No failed user installation was claimed.

## Cause

The test dependency update required newer supported Node releases.

## Resolution

Aligned setup validation and documentation with Node 22.22.2+, 24.15+ or 26+.

## Verification and limits

Inspected installed package engine declarations and successfully ran setup/build on Node 24.

## Evidence

setup.ps1; README.md

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
