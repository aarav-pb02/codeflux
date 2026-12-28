# Pillow was missing for artwork generation

**Status:** Resolved documentation-tooling issue

## Recorded symptom or finding

While preparing Codeflux artwork, the available general Python environment reported ModuleNotFoundError: No module named PIL.

## Cause

Pillow was not installed; it is intentionally not an application dependency.

## Resolution

Installed Pillow 13 into a workspace-only graphics-tools directory, separate from the app environment, and generated the original GIF.

## Verification and limits

scripts/render_docs_assets.py rendered the 48-frame collaboration GIF.

## Evidence

scripts/render_docs_assets.py; docs/assets/README.md

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
