# Phase 2 demo required distinct capable assignments

**Status:** Fixed review finding

## Recorded symptom or finding

Review found that a simplistic assignment of multi-capability agents could reuse one agent and defeat the intended concurrent four-agent demo.

## Cause

Choosing the first capable agent independently for each task ignored distinct-worker requirements.

## Resolution

Phase 2 demo allocation uses distinct-agent matching and rejects incomplete teams before creating partial work.

## Verification and limits

test_demo_requires_distinct_capable_agents and test_demo_finds_distinct_assignment_for_overlapping_capabilities passed.

## Evidence

backend/scheduler.py; tests/test_engine.py

The evidence refers to source/tests or the visible development record; it is not a claim that original raw logs are stored in this repository.
