# Error and fix ledger

This is a best-effort ledger of the distinct material issues visible in the recorded development history, including the Codeflux publication work. Original terminal transcripts were not permanently archived. It does not invent dates, stack traces or production incidents.

**Fixed review findings** were caught by inspection; **environment/tooling issues** are not application defects; **known warnings/notices** remain explicitly open. Expected negative-path simulation errors are documented separately from accidental failures. Routine npm version-update notices are informational.

| Issue | Status |
|---|---|
| [Python Store alias could not execute](01-python-store-alias.md) | Resolved environment issue |
| [uv cache persistence denied](02-uv-cache-permission.md) | Resolved environment issue |
| [PyPI lookup failed in sandbox](03-pypi-sandbox-dns.md) | Resolved environment issue |
| [Initial npm install stalled under network restrictions](04-npm-sandbox-install.md) | Resolved environment issue |
| [Historical @vitest/mocker audit findings](05-vitest-mocker-audit.md) | Resolved dependency finding |
| [Historical parse5 denial-of-service audit finding](06-parse5-audit.md) | Resolved dependency finding |
| [Historical tinypool audit findings](07-tinypool-audit.md) | Resolved dependency finding |
| [Node prerequisite documentation was too permissive](08-node-engine-requirements.md) | Fixed review finding |
| [Deprecated whatwg-encoding warning](09-whatwg-encoding-warning.md) | Resolved dependency warning |
| [SQLite connections needed explicit closing](10-sqlite-connection-lifecycle.md) | Fixed review finding |
| [Database errors needed actionable API details](11-sqlite-error-details.md) | Fixed review finding |
| [Overlapping dashboard requests could overwrite fresher data](12-stale-dashboard-loads.md) | Fixed review finding |
| [CDN documentation viewer conflicted with local CSP](13-cdn-documentation-csp.md) | Fixed review finding |
| [Live localhost checks timed out from the sandbox](14-localhost-sandbox-timeout.md) | Resolved environment issue |
| [Old browser error page was not a usable app tab](15-stale-browser-error-tab.md) | Resolved tooling issue |
| [Process inventory query denied](16-cim-process-inventory-denied.md) | Resolved tooling workflow |
| [Initial workspace had no Git repository](17-empty-repository.md) | Resolved setup condition |
| [GitHub CLI was not installed](18-github-cli-unavailable.md) | Resolved tooling workflow |
| [Patch attempted delete/add on the same file](19-patch-duplicate-target.md) | Resolved editing-tool issue |
| [Workers must start only after claims commit](20-dispatch-before-commit.md) | Fixed review finding |
| [Cancellation and immediate retry could overlap attempts](21-cancel-retry-race.md) | Fixed review finding |
| [Cancelled-before-start jobs need shutdown recovery](22-cancel-before-coroutine-start.md) | Fixed review finding |
| [Phase 2 demo required distinct capable assignments](23-overlapping-demo-capabilities.md) | Fixed review finding |
| [Old browser bundle showed earlier-phase labels](24-stale-production-frontend.md) | Resolved operational issue |
| [Migration test still expected schema version 2](25-schema-version-test-expectation.md) | Fixed test expectation |
| [Communication test mocked the wrong URL prefix](26-communication-mock-route.md) | Fixed test-fixture defect |
| [Mock response incorrectly returned null correlation ID](27-communication-mock-correlation.md) | Fixed test-fixture defect |
| [Strict browser label locator missed Recipient](28-browser-label-selector.md) | Resolved browser-test tooling issue |
| [Browser kernel reset after inactivity](29-browser-session-reset.md) | Resolved tooling issue |
| [Starlette TestClient/httpx deprecation](30-starlette-httpx-warning.md) | Known open upstream warning |
| [npm install-script approval notice](31-esbuild-install-script-notice.md) | Known tooling notice |
| [Pillow was missing for artwork generation](32-pillow-docs-tooling.md) | Resolved documentation-tooling issue |
| [Literal Windows glob failed in rg file argument](33-powershell-rg-glob.md) | Resolved command-line tooling issue |
| [Intentional failure and timeout scenarios](34-controlled-simulation-errors.md) | Expected tested behavior |
| [SVG checker matched ordinary TypeScript text](35-svg-checker-false-positive.md) | Fixed documentation-checking defect |
| [Inline shell smoke-check command](36-inline-shell-smoke-command.md) | Resolved tooling workflow |
| [Old GitHub repository deletion rejected](37-github-old-repository-deletion.md) | Blocked pending authorized browser sign-in/deletion permission |
| [Git ref transaction Windows line endings](38-git-ref-transaction-line-endings.md) | Fixed publication-tooling issue |

## New issues

Add one file per distinct material new issue using the same sections. State what actually failed, what changed, and which check was run. If blocked by provider permissions or environment restrictions, record the blocker instead of inventing a fix. Keep this index and PROGRESS.md current.

See [WORKING.md](../../WORKING.md) for current commands and [MASTER_PROMPT.md](../../MASTER_PROMPT.md) for the maintenance workflow.
