# GitHub CLI was not installed

**Status:** Resolved tooling workflow

## Recorded symptom or finding

Command discovery found Git but no gh command.

## Cause

The environment did not include GitHub CLI.

## Resolution

Used supported GitHub REST requests with existing authorized Git Credential Manager authentication, without printing or storing tokens.

## Verification and limits

Repository creation and Git pushes were independently verified by remote commit comparison.

## Evidence

Git publication history; no credential helper script is committed

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
