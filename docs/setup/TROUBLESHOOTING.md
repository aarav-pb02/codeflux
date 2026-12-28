# Troubleshooting

## Startup and dashboard

- Keep the PowerShell window running after `.\start.ps1`; Ctrl+C stops the service.
- If port 8000 is occupied, try `.\start.ps1 -Port 8001` and open the printed loopback URL.
- If dependencies or the production bundle are stale, stop the server and run `.\setup.ps1` before starting again.
- Check `GET /api/health` at the same local port; its response reports SQLite and engine/message-bus errors.
- Do not expose the server by changing its bind address or forwarding the port. It has no user authentication.

## Provider status

- `unavailable`: executable/interface missing or inspection failed. Check that the CLI command is on PATH, restart CodeFlux and refresh.
- `unsupported`: installed CLI does not support the required documented interface options; install a supported version.
- `unauthenticated`: complete the provider's own login in its terminal/browser, then refresh status.
- `ready`: login detected, but no successful real run recorded in this database.
- `functional`: the provider has completed a real structured execution in this database.

Review the actual provider error and retained task result before retrying. Retries are deliberate and may consume provider quota. The test suite and known findings are indexed in [errors](../errors/README.md); current state is in [PROGRESS.md](../../PROGRESS.md).
