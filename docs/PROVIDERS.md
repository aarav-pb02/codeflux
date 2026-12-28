# Actual CLI agents — Phase 5

Codex and Claude Code adapters use supported non-interactive interfaces. They run actual model requests, not simulated replacements. The original simulated team remains available and explicitly labelled for offline development. Freebuff and Antigravity remain unavailable because no bounded headless adapter has been validated here; an installed executable alone does not enable them.

## Installation and authentication

Codex CLI **0.179.0** was detected and successfully used with its existing ChatGPT login. No login, token extraction or credential copying was needed. If another machine is signed out, run `codex login`, complete the provider's browser flow yourself, then `codex login status`. The adapter requires the installed CLI to support `--ignore-user-config`, `--output-schema` and `--no-subagents`. It uses the CLI/service default model; no substitute provider is selected.

Claude Code CLI **2.1.358 is installed in the current development environment**, but its authentication status check returned exit code 1. Its adapter is implemented against the documented interface, but it has not been validated against an authenticated Claude account. To authenticate:

```powershell
claude auth login
claude auth status
```

Complete authentication in your own terminal/browser. Never paste keys, passwords or login codes into Conflux or chat. Restart the local server if installation changed PATH, then click **Agents → Detect & refresh providers**. The CLI package was installed from npm; no authentication was performed automatically. Managed provider permissions and account limits still apply.

Provider states are separate: **unavailable** (missing CLI/adapter/inspection failure), **unsupported** (required flags absent), **unauthenticated** (supported CLI without the required login), **ready** (login detected, execution not verified), and **functional** (a successful real structured execution was recorded in this database). Functional status is not inferred from a login check. The validation database at port 8001 has actual functional evidence; the original database at port 8000 initially reports Codex ready until its own first execution.

## Run real work

1. Authorize a project repository in Files using the existing workspace guide. Register/configure agents with provider `codex` or `claude`, appropriate capabilities and enabled status.
2. Add those agents to the project on Communication if they must address one another before assignment.
3. Create a task, select **Real Codex CLI** or **Real Claude Code CLI**, the authorized project and matching agent/capability. Set CLI-turn, reported-token and execution-time limits. Real tasks reject scripted file_changes, calculator simulation workflows and controlled simulation failures.
4. Inspect real progress, structured results, delegated task IDs and per-turn process history. Files, commits and contributions use the same Phase 4 controls. Auto-submit never approves or merges.

**Tasks → Run REAL collaboration** creates a retained disposable repository and two independent real agents. It prefers an already configured idle Claude reviewer; otherwise it uses two independent Codex agents. The builder generates calculator code and delegates review/testing; the reviewer writes tests and sends findings; the builder actually consumes that message before completing. Generation/results are not prefilled. Inspect each contribution and explicitly approve/merge separately. The older **Run simulated demo** and **Run real Git demo** retain their original simulated-provider behavior.

## Execution and safety boundaries

The common availability/execute/cancel interface routes real tasks through a structured turn protocol: public summary, file operations, messages, delegations and optional bounded wait. Codex uses JSONL, structured output, read-only sandbox, no subagents/shell/apps and isolated control directories; user configuration is not loaded, while existing authentication remains with the CLI. Claude uses bare print mode, structured output, no built-in tools, no MCP tools and one provider turn per call. No approval/sandbox bypass flags are used.

Models receive bounded selected text/context and relevant inbox messages. Sensitive filenames are rejected for provider context. They propose edits; Conflux validates and applies them only inside the assigned worktree using pre-inference file versions. No arbitrary provider shell, unrestricted project test runner, autonomous Git commit/merge, user-branch checkout or remote push is available to the models. Tests must not be claimed as executed by the agents. Public summaries/progress are streamed; reasoning/tool payloads and raw model streams are not displayed or persisted. Diagnostics redact common credential patterns; credentials remain in their supported CLI storage.

Limits per attempt: 1–12 Conflux CLI turns, 1,000–500,000 reported tokens, 10–1,800 seconds overall, 1–300 seconds response wait, up to three root delegations; delegated tasks cannot redelegate and have one attempt. Delegation counts persist across manual retries, preventing duplicate task loops. Messages are at most 4,000 characters, delegation prompts 3,000, relevant prompts 80,000; output is bounded to 2 MiB. Existing global/project message and task-queue limits also apply. **Reported tokens are checked after each provider response, before applying its actions. CLI interfaces do not guarantee a hard upstream token/spend cap.** Failed/cancelled requests may still consume provider quota.

Windows Job Objects contain the launcher and all descendants before a CLI can start; closing the backend/job terminates that tree. Cancellation, timeout and early exit retain work and expose the actual failure. Cancellation covers that task's process tree; separately listed delegated tasks have their own cancellation control. On restart, running tasks/provider runs become interrupted; no agent restarts or automatic retries occur. Manual retry creates a new worktree, provides bounded retained-code/review/delegation context, and keeps previous work available. Linux uses process groups and parent-EOF monitoring; Windows was the tested platform.

## Interface references

[Codex non-interactive execution](https://developers.openai.com/codex/non-interactive-mode), [Claude CLI reference](https://code.claude.com/docs/en/cli-reference), [Claude programmatic execution](https://code.claude.com/docs/en/headless), [Freebuff official repository](https://github.com/CodebuffAI/freebuff). No undocumented Freebuff automation is attempted.

Implementation: `agent_protocol.py`, `real_providers.py`, `real_process.py`, `process_worker.py`, scheduler/provider API integration and `ProviderPanel.tsx`. `GET /api/providers` discovers/caches status; `POST /api/providers/refresh` checks again; `POST /api/real-demo` starts actual collaboration. SQLite schema v5 adds task provider/options/parent IDs plus provider_runs/provider_checks without rewriting existing rows. See [actual validation evidence](VALIDATION_PHASE5.md).
