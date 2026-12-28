# Legacy project-membership gate rejected real agents

**Status:** Fixed application defect.

## Recorded symptom or finding

A new broker collaboration test received 409 when adding an authenticated real provider agent to project communication. The older route allowed simulated providers only.

## Resolution

Membership now accepts simulated agents or detected available real providers while preserving project membership validation and rejecting unavailable providers.

## Verification

The delegated peer-review test uses the public membership API and proves its received message changes subsequent generated file content.
