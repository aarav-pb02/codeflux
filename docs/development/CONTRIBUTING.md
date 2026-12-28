# Contributing

Contributions should preserve the local-only boundary, workspace approvals, provider authentication and honest distinction between simulated and real execution. Do not add credentials, bypass provider permissions, expose the server, silently merge work or claim provider verification without a real end-to-end run.

1. Branch from `working_flux` and keep the change focused.
2. Read `PROGRESS.md` and the relevant module guide before editing.
3. Update tests and documentation when behavior changes; do not rewrite unrelated areas.
4. Run the backend suite, frontend tests and production build from `README.md`.
5. Review `git diff --check`, secrets and generated files before opening a pull request.

There is no project license file yet. Do not imply license permissions in proposed contributions or redistribution.
