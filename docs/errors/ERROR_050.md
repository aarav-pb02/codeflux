# Workspace recovery and task finalization safeguards

**Status:** Fixed review finding.

## Recorded symptom or finding

Review identified abrupt-stop workspaces that could remain labelled ready, and a finalization exception that could leave the scheduler task/agent claim unresolved.

## Resolution

Startup marks stopped-task workspaces retained. Workspace finalization failures become explicit task failures while the scheduler still completes its claim cleanup; actual files stay retained.

## Verification

Metadata/merge-reconciliation tests pass. An actual server process was stopped during a file-writing task and restarted; it became interrupted and the real file stayed readable.
