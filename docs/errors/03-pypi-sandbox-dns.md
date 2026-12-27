# PyPI lookup failed in sandbox

**Status:** Resolved environment issue

## Recorded symptom or finding

Observed Python installation failure: failed to fetch https://pypi.org/simple/pytest/; DNS error: No such host is known.

## Cause

The development tool sandbox restricted network access. This did not establish a defect in FastAPI or the package declarations.

## Resolution

Used approved host network access for the declared dependencies; kept dependencies local to the project environment.

## Verification and limits

Installation completed, then backend tests and the real localhost application ran successfully.

## Evidence

requirements.txt; PROGRESS.md

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
