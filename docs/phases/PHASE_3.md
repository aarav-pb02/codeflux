# Phase 3 — Communication and dependencies

**Status: complete.** Added a durable project-scoped message bus with direct messages, broadcasts, questions/replies, inboxes, correlation, deduplication and WebSocket updates. Shared requirements, decisions, contracts and task summaries provide bounded relevant context. Dependencies prevent circular/cross-project edges, unblock completed prerequisites and propagate failure. The calculator collaboration demo sends an actual bus request and uses the reply in subsequent simulated work.
