# Real action sizes differed from bus contract

**Status:** Fixed review finding.

## Recorded symptom or finding

Review found public-message and delegation prompt limits larger than the existing 4,000-character message-bus limit; a long handoff could fail after task creation.

## Resolution

Public messages are capped at 4,000 characters and delegation prompts at 3,000, leaving room for handoff attribution. Existing context/output/turn/queue limits remain enforced.

## Verification

Structured-action validation and actual delegation/review cases pass; no bus limit was relaxed.
