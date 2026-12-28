# SVG checker matched ordinary TypeScript text

**Status:** Fixed documentation-checking defect.

## Recorded symptom

The first documentation asset check raised an assertion for `docs/assets/architecture.svg` even though the artwork did not contain an executable script element.

## Cause

The checker searched for the substring `script` anywhere in the SVG text. The legitimate label `TypeScript` matched that overbroad check.

## Resolution

Parse the XML and inspect actual element tag names for `script`, rather than treating ordinary diagram text as executable markup. No security protection was bypassed and no application code needed changing.

## Verification

The corrected structural XML check, Markdown link check and 48-frame GIF validation passed before publication. The original asset remains a self-contained vector diagram.
