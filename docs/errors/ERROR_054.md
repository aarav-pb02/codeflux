# Real collaboration response timeout exceeded bus limit

**Status:** Fixed application defect.

## Recorded symptom or finding

The first actual builder wrote code and delegated successfully, then failed because its 120-second response wait exceeded the existing bus maximum of 60 seconds.

## Resolution

RealOptions and the actual demo now use the same 1–60 second wait range. The failed attempt/work and actual reviewer result were retained; a fresh real scenario was run.

## Verification

Two actual Codex agents completed the fresh scenario, consumed the review, submitted separate commits and passed four integrated generated tests.
