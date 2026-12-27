# Python Store alias could not execute

**Status:** Resolved environment issue

## Recorded symptom or finding

Observed: the default python.exe under WindowsApps could not be started; the file could not be accessed by the system.

## Cause

The default command resolved to a Store alias rather than a usable interpreter in the development environment.

## Resolution

Used the existing usable Python runtime, created a project-local virtual environment, and added explicit interpreter selection to setup.ps1.

## Verification and limits

setup.ps1 -PythonPath C:\path\to\python.exe; subsequent backend suites and live startup passed.

## Evidence

setup.ps1; WORKING.md

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
