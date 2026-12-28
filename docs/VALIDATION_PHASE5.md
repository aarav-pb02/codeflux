# Phase 5 — actual validation evidence

Actual provider: installed Codex CLI **0.179.0**, existing ChatGPT-authenticated session. No mock output was used for the live workflow. Two independent Codex agent registrations/processes were used; this is **not** a demonstrated Codex–Claude pairing. Claude Code CLI **2.1.358** was installed later, but its authentication status check returned exit code 1 and no Claude task was run. Freebuff/Antigravity adapters remain unavailable.

The live scenario ran through the same FastAPI application/scheduler/workspace manager at `http://127.0.0.1:8001`, using a separate database under task-level `work/phase5-live/app.db`. The original application/data remain at `http://127.0.0.1:8000`. The isolated validation database, worktrees, evidence JSON and helper scripts are retained outside the source repository; they are not pushed.

## Shared coding and integration

- Project: `94b2935f-8be5-4335-9ee8-737ffdbd1f21`.
- Actual builder task: `0d6e9afe-6727-414f-9564-f2560d30150f`; two CLI turns, **23,813 reported tokens**.
- Its actual delegated reviewer task: `8c77d12e-16ba-43e3-a763-c915b7ecf690`; one CLI turn, **12,168 reported tokens**.
- Generated files: builder `calculator.py`; reviewer `test_calculator.py`. Source was inspected before approval. No implementation/test source was prefilled by the app. A later recovered contribution also verified provider-specific Git author attribution after the legacy label correction.
- Actual delegation handoff: `e2389706-c6f7-4cfa-8e74-0779c9bbe251`. Actual reviewer message consumed by builder: `2e34cc44-1ae3-4963-b9a1-b39ad6e09b41`. The builder's second request included those received findings; it did not complete before receiving review.
- Both tasks completed with `simulated:false`; their actual files were committed on separate branches and submitted pending approval. Explicit validation approvals and separate merge calls integrated only the disposable repository's dedicated integration branch. Original checked-out HEAD was unchanged.
- Integration commit: `4458caa1215284ebca377ab91394074a1b473f7f`.
- After inspecting the actual generated Python, the validator exported those two integrated Git blobs and ran `python -m unittest -v test_calculator`. **Four generated tests passed**: addition, division, fractional division and zero division. The agents' results correctly say `tests_executed:false`; the validator ran the combined tests afterward.

## Live lifecycle checks

- Real cancellation task `2be63be0-d039-4441-ba46-a064df405dfa`: observed non-simulated WebSocket progress, cancelled via the task API, status cancelled; all **four** tracked launcher/CLI descendants terminated.
- Forced-disconnect task `90203e26-9244-43cc-add6-44ce741df9b7`: stopped only its recorded launcher after real provider progress. Task failed promptly, all **four** tracked processes terminated. Manual retry completed through actual Codex on attempt 2 with two distinct retained worktrees.
- Backend-loss task `0a773e0a-ee51-4515-9600-ab1760b4cc3b`: stopped the isolated backend during an actual CLI turn, restarted it, verified task and provider run became interrupted, then manually retried. Actual Codex execution completed on attempt 2.
- Browser inspection verified provider-state distinctions, REAL task labels, consumed-message/delegated-task IDs, reported usage and per-turn process history. HTTP/WebSocket checks used actual localhost endpoints.
- Production schema v4→v5 migration preserved **224 existing rows/configurations across 14 tables** against the pre-migration SQLite backup (agent runtime status/timestamps and workspace recovery timestamps excluded). Backup: task-level `work/conflux-before-phase5.db`.

## Limits and incomplete items

The first live builder exposed a 120-second response-wait configuration exceeding the bus's 60-second maximum. That attempt and its generated work/reviewer result were retained; the limit was corrected and the successful fresh scenario above was run. Other implementation findings/fixes are recorded separately in the error ledger.

Offline automated adapter/broker/process tests use explicit fixtures and do not claim real AI execution. Their coverage includes malformed/unsafe actions, token/turn limits, messages affecting subsequent code, delegation persistence, process timeout and Windows containment. Full suite results are recorded in PROGRESS.md.

Claude execution/authentication and cross-provider collaboration remain unverified pending manual login. Freebuff and Antigravity remain unavailable. No arbitrary model shell/test execution, automatic approvals, remote pushes, distributed agents or Phase 6 orchestration was implemented. Token limits use reported post-response usage and cannot guarantee a hard upstream spending limit.
