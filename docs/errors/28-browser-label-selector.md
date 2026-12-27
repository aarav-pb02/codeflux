# Strict browser label locator missed Recipient

**Status:** Resolved browser-test tooling issue

## Recorded symptom or finding

The strict Playwright label lookup for Recipient timed out with no matches, while the accessibility tree still exposed the combobox.

## Cause

That browser helper did not resolve the strict label query for the wrapped select.

## Resolution

Inspected the unchanged live state and used the observed combobox role/name locator.

## Verification and limits

Selected Nova, submitted a user instruction and verified it appeared in the live filtered conversation.

## Evidence

Historical Phase 3 browser verification

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
