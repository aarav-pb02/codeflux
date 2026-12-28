# Error and fix ledger

This is a best-effort ledger of the distinct material issues visible in the recorded development history, including the Codeflux publication work. Original terminal transcripts were not permanently archived. It does not invent dates, stack traces or production incidents.

**Fixed review findings** were caught by inspection; **environment/tooling issues** are not application defects; **known warnings/notices** remain explicitly open. Expected negative-path simulation errors are documented separately from accidental failures. Routine npm version-update notices are informational.

| Issue | Status |
|---|---|
| [Python Store alias could not execute](ERROR_001.md) | Resolved environment issue |
| [uv cache persistence denied](ERROR_002.md) | Resolved environment issue |
| [PyPI lookup failed in sandbox](ERROR_003.md) | Resolved environment issue |
| [Initial npm install stalled under network restrictions](ERROR_004.md) | Resolved environment issue |
| [Historical @vitest/mocker audit findings](ERROR_005.md) | Resolved dependency finding |
| [Historical parse5 denial-of-service audit finding](ERROR_006.md) | Resolved dependency finding |
| [Historical tinypool audit findings](ERROR_007.md) | Resolved dependency finding |
| [Node prerequisite documentation was too permissive](ERROR_008.md) | Fixed review finding |
| [Deprecated whatwg-encoding warning](ERROR_009.md) | Resolved dependency warning |
| [SQLite connections needed explicit closing](ERROR_010.md) | Fixed review finding |
| [Database errors needed actionable API details](ERROR_011.md) | Fixed review finding |
| [Overlapping dashboard requests could overwrite fresher data](ERROR_012.md) | Fixed review finding |
| [CDN documentation viewer conflicted with local CSP](ERROR_013.md) | Fixed review finding |
| [Live localhost checks timed out from the sandbox](ERROR_014.md) | Resolved environment issue |
| [Old browser error page was not a usable app tab](ERROR_015.md) | Resolved tooling issue |
| [Process inventory query denied](ERROR_016.md) | Resolved tooling workflow |
| [Initial workspace had no Git repository](ERROR_017.md) | Resolved setup condition |
| [GitHub CLI was not installed](ERROR_018.md) | Resolved tooling workflow |
| [Patch attempted delete/add on the same file](ERROR_019.md) | Resolved editing-tool issue |
| [Workers must start only after claims commit](ERROR_020.md) | Fixed review finding |
| [Cancellation and immediate retry could overlap attempts](ERROR_021.md) | Fixed review finding |
| [Cancelled-before-start jobs need shutdown recovery](ERROR_022.md) | Fixed review finding |
| [Phase 2 demo required distinct capable assignments](ERROR_023.md) | Fixed review finding |
| [Old browser bundle showed earlier-phase labels](ERROR_024.md) | Resolved operational issue |
| [Migration test still expected schema version 2](ERROR_025.md) | Fixed test expectation |
| [Communication test mocked the wrong URL prefix](ERROR_026.md) | Fixed test-fixture defect |
| [Mock response incorrectly returned null correlation ID](ERROR_027.md) | Fixed test-fixture defect |
| [Strict browser label locator missed Recipient](ERROR_028.md) | Resolved browser-test tooling issue |
| [Browser kernel reset after inactivity](ERROR_029.md) | Resolved tooling issue |
| [Starlette TestClient/httpx deprecation](ERROR_030.md) | Known open upstream warning |
| [npm install-script approval notice](ERROR_031.md) | Known tooling notice |
| [Pillow was missing for artwork generation](ERROR_032.md) | Resolved documentation-tooling issue |
| [Literal Windows glob failed in rg file argument](ERROR_033.md) | Resolved command-line tooling issue |
| [Intentional failure and timeout scenarios](ERROR_034.md) | Expected tested behavior |
| [SVG checker matched ordinary TypeScript text](ERROR_035.md) | Fixed documentation-checking defect |
| [Inline shell smoke-check command](ERROR_036.md) | Resolved tooling workflow |
| [Old GitHub repository deletion rejected](ERROR_037.md) | Blocked pending authorized browser sign-in/deletion permission |
| [Git ref transaction Windows line endings](ERROR_038.md) | Fixed publication-tooling issue |

| [Windows Git reference path length](ERROR_039.md) | Fixed application issue |
| [Empty existing file mistaken for missing](ERROR_040.md) | Fixed review finding |
| [Potential Git subprocess pipe deadlock](ERROR_041.md) | Fixed review finding |
| [Contribution insert column count](ERROR_042.md) | Fixed review finding |
| [Sandbox denied hardlink safety fixture](ERROR_043.md) | Resolved environment restriction |
| [Workspace test assumed spaces between nested labels](ERROR_044.md) | Fixed test fixture |
| [PowerShell junction fixture argument binding](ERROR_045.md) | Fixed test fixture |
| [Windows hidden Git marker overwrite fixture](ERROR_046.md) | Fixed test fixture |
| [Windows report rejected Unicode arrow](ERROR_047.md) | Resolved verification-tooling issue |
| [Inline execution-related Git configuration](ERROR_048.md) | Fixed review finding |
| [Stale and conflicted contributions need explicit rejection](ERROR_049.md) | Fixed review finding |
| [Workspace recovery and task finalization safeguards](ERROR_050.md) | Fixed review finding |
| [Workspace stylesheet target did not exist](ERROR_051.md) | Resolved editing-tool issue |
| [Short test temporary directory parent missing](ERROR_052.md) | Resolved test setup issue |

| [CLI worker stdin shutdown](ERROR_053.md) | Fixed application defect |
| [Real collaboration response timeout exceeded bus limit](ERROR_054.md) | Fixed application defect |
| [Provider panel mock returned an object instead of a list](ERROR_055.md) | Fixed test fixture |
| [Legacy project-membership gate rejected real agents](ERROR_056.md) | Fixed application defect |
| [Real execution retained legacy simulated labels](ERROR_057.md) | Fixed integration finding |
| [Phase 5 editing helper used Windows default encoding](ERROR_058.md) | Resolved editing-tool issue |
| [Real action sizes differed from bus contract](ERROR_059.md) | Fixed review finding |
| [Manual retry needed retained code and existing delegation context](ERROR_060.md) | Fixed recovery review finding |
| [Multiple CLI events can share a progress milestone](ERROR_061.md) | Fixed review finding |
| [Authentication probe errors must not imply signed out](ERROR_062.md) | Fixed detection review finding |

| [Concurrent Git metadata removal](ERROR_063.md) | Fixed application race |

## New issues

Add one file per distinct material new issue using the same sections. State what actually failed, what changed, and which check was run. If blocked by provider permissions or environment restrictions, record the blocker instead of inventing a fix. Keep this index and PROGRESS.md current.

See [WORKING.md](../../WORKING.md) for current commands and [MASTER_PROMPT.md](../../MASTER_PROMPT.md) for the maintenance workflow.
