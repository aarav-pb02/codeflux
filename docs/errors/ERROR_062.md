# Authentication probe errors must not imply signed out

**Status:** Fixed detection review finding.

## Recorded symptom or finding

Review found a nonzero login-status inspection exit could be classified as unauthenticated even when it indicated a permissions/transport problem.

## Resolution

Explicit recognized login/signed-out responses determine authentication. Unrecognized/error output is unavailable with redacted diagnostic information; login readiness is still distinct from successful execution.

## Verification

Dedicated Codex/Claude status parsing and unknown-error tests cover this distinction. Actual Codex ChatGPT login and execution are separately verified.
