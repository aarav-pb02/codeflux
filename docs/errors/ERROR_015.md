# Old browser error page was not a usable app tab

**Status:** Resolved tooling issue

## Recorded symptom or finding

Selecting the stale timed-out preview surfaced a blocked data: error-page navigation.

## Cause

The old tab contained the browser error document rather than the application.

## Resolution

Opened a fresh tab at the already authorized localhost URL after the server was reachable.

## Verification and limits

The fresh tab displayed the actual dashboard and supported project creation.

## Evidence

Historical browser verification; PROGRESS.md

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
