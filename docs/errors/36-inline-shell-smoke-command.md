# Inline shell smoke-check command returned no useful diagnostic

**Status:** Resolved tooling workflow.

## Recorded symptom

An inline PowerShell/Python `-c` smoke-check command containing a regular expression for quoted HTML attributes returned a nonzero status without useful diagnostic output.

## Cause and limits

The inline command mixed shell, Python and regular-expression quoting. The exact parser failure was not separately isolated, so this note does not claim a proven application defect or a specific Python exception.

## Resolution

Moved the same checks into a small script file and invoked the interpreter with that file path, avoiding nested inline quoting.

## Verification

The file-based check passed for the Codeflux HTML title, built logo/assets, OpenAPI application name and backend health on the running localhost application.
