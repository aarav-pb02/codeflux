# Provider setup

## Codex CLI

Install Codex CLI from OpenAI's supported distribution and authenticate through its normal login flow. CodeFlux uses the existing CLI session; it does not read or copy credentials.

```powershell
codex login status
```

Then open Agents in CodeFlux and select **Detect & refresh providers**. `ready` means authentication was detected; `functional` means a real structured execution succeeded in this app database. A ready status alone is not proof of execution.

## Claude Code

Install the official npm package if it is not already present, then authenticate in the browser opened by Claude:

```powershell
npm install -g @anthropic-ai/claude-code
claude auth login
claude auth status
```

Restart CodeFlux if installation changed PATH, then refresh provider detection. Authentication status is checked without exposing the account's credential material. Claude tasks use its documented headless interface with structured output and built-in tools disabled. Provider/account permissions and usage limits still apply.

Current validation: Codex has real execution evidence. Claude Code 2.1.358 is installed in the development environment but no authenticated session was detected; cross-provider completion is pending. Freebuff and Antigravity have no verified adapter here. See [provider limits and behavior](../PROVIDERS.md).
