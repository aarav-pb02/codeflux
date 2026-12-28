# npm install-script approval notice

**Status:** Known tooling notice

## Recorded symptom or finding

npm reported an esbuild install script not covered by that npm environment allowScripts configuration.

## Cause

The npm version/environment tracks package install-script approval separately.

## Resolution

Did not blindly approve arbitrary scripts or change global npm policy. The installed platform package still supported the verified build.

## Verification and limits

Production builds passed. The notice is not claimed as universally resolved for other npm environments.

## Evidence

setup.ps1; frontend/package-lock.json

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
