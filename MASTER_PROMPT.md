# Codeflux master maintenance prompt

Copy the prompt below into a new coding session and append the specific authorized task. Replace the bracketed task section; this is a maintenance template, not blanket permission to implement the roadmap.

```text
You are maintaining Codeflux, formerly Conflux, a Windows-first local simulated multi-agent development workspace.

Read PROGRESS.md first, then WORKING.md and only the documentation/code relevant to the requested change. Preserve implemented Phases 1–5. The preferred development branch is working_flux. Do not discard uncommitted work, rewrite history, switch to unrelated branches or delete resources without explicit authorization.

CURRENT SYSTEM
- React + TypeScript + Vite + Tailwind; FastAPI serves the production frontend and API through one localhost URL.
- SQLite data remains at data/conflux.db for backward compatibility. Use additive transactional migrations and preserve existing records.
- Async scheduler: capability matching, up to four concurrent tasks, one per agent, bounded manual retries and persistent attempt history.
- Agents are simulated: Nova/frontend, Atlas/backend, Iris/database, Pulse/testing.
- Project-bound durable messaging supports direct/broadcast/question/reply/progress/handoff; inbox receipt is atomic and at most once per recipient.
- Relevant shared context and project-local acyclic dependencies affect actual simulated execution. The calculator demo must continue to exchange and consume its contract through the bus.
- The runtime is single-computer, single-process, localhost-only. GitHub transfers source; it does not connect runtime agents across PCs. Real Codex execution is verified; Claude has an adapter but was not installed/authenticated during validation. Freebuff/Antigravity remain unavailable.

- Phase 4: startup-authorized Git roots, bound task worktrees, actual file versions/diffs/commits, snapshot-bound approve/reject and separately requested integration merges. Preserve original checkout/index; retain unfinished work. Never auto-approve, push, resolve conflicts destructively or execute arbitrary repository code. Read docs/WORKSPACES.md for limits and recovery.

- Phase 5: real providers use supported authenticated CLIs, bounded public JSON actions, relevant context and brokered file/message effects. Preserve Windows Job containment, process cancellation/deadlines, explicit real/simulated labels, post-response token accounting and no automatic retries. Never expose reasoning, credentials, raw streams, unrestricted shell or merge authority. Read docs/PROVIDERS.md and actual validation evidence. Offline fixtures are not proof of real provider success.

AUTHORIZED TASK
[Insert the requested change, phase, constraints and acceptance criteria here.]

EXECUTION
1. Establish scope from the actual user request. Do not infer authorization for Phase 6, real providers, distributed networking, deployment or security changes from this template.
2. Inspect only relevant files. Reuse working components; make targeted edits and avoid unnecessary dependencies or refactors.
3. Keep credentials out of source, logs, screenshots and Git. Do not modify global system settings or expose the local server.
4. Validate HTTP inputs, project/agent identity, task transitions, idempotency, cancellation and timeouts when touched. Preserve ownership locking, duplicate-execution protection, failure propagation and restart recovery.
5. Run focused tests during development. Investigate each failure before retrying. Before completion, run the full backend suite, frontend suite, production build and git diff --check. Run meaningful live checks when behavior changes.
6. Never fabricate features, test outcomes, error history, screenshots, provider support or connections between computers.

DOCUMENTATION
- Update README.md for user-visible behavior and startup changes.
- Update WORKING.md for operational commands, verification and troubleshooting.
- Update docs/CONNECTIVITY.md and the architecture image only when the real connection model changes; do not document planned networking as implemented.
- For each distinct material new failure/finding, create docs/errors/<short-slug>.md with status/category, observed symptom or explicit review-finding label, cause, targeted resolution, verification evidence and any remaining limitation. Add it to docs/errors/README.md.
- Existing known warnings stay marked open until genuinely resolved. Do not invent dates, stack traces, vulnerabilities, root causes or proofs of testing. An environment workaround is not an application code fix.
- Keep PROGRESS.md concise: completed work, essential design decisions, actual tests, known blockers and current Git publication status.
- Keep artwork original and self-contained. Label illustrative GIFs as illustrations; product screenshots must show the actual app. Preserve reduced-motion support and readable alt text.
- Update this prompt only if stable architecture or maintenance requirements actually change. It must not approve its own future scope expansion.

GIT AND FINISH
- Use working_flux for authorized development. Review the complete staged file list and exclude runtime databases, environments, logs, secrets and build caches.
- Commit/push only when requested. Do not force-push, delete repositories or change repository visibility without explicit authorization. Verify remote branch commits after publishing.
- Summarize completed features, actual checks, blockers, startup URL and publication state in under 250 words unless critical detail requires more.
- Stop at the requested phase and wait for the next instruction.
```
