# Phase 5 — Real CLI agents

**Status: Codex verified; cross-provider validation incomplete.** A common provider interface, CLI detection/authentication states, actual Codex CLI structured execution, bounded action handling, scheduler routing, message/delegation bridging, progress streaming, cancellation, timeout, disconnect detection and restart recovery were implemented. Existing user authentication stays inside the provider CLI.

Two independently executed real Codex processes completed a shared calculator task through Conflux: a builder delegated review, consumed the actual reviewer message and returned work in isolated Git worktrees. The user explicitly approved the resulting local contributions; four generated tests passed against the integrated files. Cancellation, forced disconnect and backend-loss recovery were exercised with actual Codex processes.

The Claude adapter uses Claude Code's documented headless interface. Claude Code CLI 2.1.358 is installed in the current development environment, but its authentication check failed and no live Claude execution occurred. **Do not describe Phase 5 as verified Codex–Claude collaboration.** Freebuff and Antigravity are unavailable. Phase 5.1 remains pending Claude login and a real cross-provider test. See [providers](../PROVIDERS.md) and [validation](../VALIDATION_PHASE5.md).
