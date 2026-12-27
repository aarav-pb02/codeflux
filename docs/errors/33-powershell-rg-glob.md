# Literal Windows glob failed in rg file argument

**Status:** Resolved command-line tooling issue

## Recorded symptom or finding

A command using frontend/src/*test.tsx as a literal file argument produced the Windows filename/directory syntax error (os error 123).

## Cause

The wildcard was not expanded into matching paths in that command invocation.

## Resolution

Use a directory search with an rg glob filter, for example: rg -n pattern frontend/src -g "*test.tsx". Avoid treating the diagnostic as an application test failure.

## Verification and limits

Relevant test files were already known; later test execution uses Vitest discovery rather than that literal path glob.

## Evidence

WORKING.md; frontend test command

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
