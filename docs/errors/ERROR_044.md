# Workspace test assumed spaces between nested labels

**Status:** Fixed test fixture.

## Recorded symptom or finding

Five new UI tests could not find an agent workspace/contribution button even though the rendered button contained the correct labels.

## Resolution

Nested strong/span text produced an accessible name without the assumed boundary space. Selectors now match the meaningful label sequence without depending on that boundary.

## Verification

All nine workspace UI tests and all 30 frontend tests pass.
