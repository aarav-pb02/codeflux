# Provider panel mock returned an object instead of a list

**Status:** Fixed test fixture.

## Recorded symptom or finding

Two existing management UI tests crashed in ProviderPanel because their fetch stub returned an empty object for the newly used /api/providers route.

## Resolution

The offline frontend transport fixture now returns the documented array for provider discovery. New provider-panel tests cover ready/unauthenticated/functional/unavailable states and errors.

## Verification

All 33 frontend tests and the production build pass.
