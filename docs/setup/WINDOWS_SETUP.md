# Windows setup

## Requirements

- Windows PowerShell.
- Python 3.11 or newer.
- Git 2.38 or newer for workspace/worktree features.
- Node.js 22.22.2+, 24.15+ (recommended), or 26+, including npm.
- Network access for the initial Python/npm dependency install and any real provider requests.

## Install and launch

```powershell
git clone --branch working_flux https://github.com/aarav-pb02/codeflux.git
Set-Location codeflux
.\setup.ps1
.\start.ps1
```

Open `http://127.0.0.1:8000`. The app is local and the terminal running `start.ps1` must stay open. Press Ctrl+C in that terminal to stop it. `start.ps1` runs setup if the virtual environment or production frontend build is missing. To authorize a repository root for workspace features, use `.\start.ps1 -RepositoryRoot 'C:\projects'`. Use `-Port 8001` if needed.

If Python discovery fails, pass an installed executable: `.\setup.ps1 -PythonPath C:\path\to\python.exe`. After source changes, stop the server, run `.\setup.ps1`, then start again. The scripts do not change global execution policy or system settings. See the [project quickstart](../../README.md#quickstart) and [troubleshooting](TROUBLESHOOTING.md).
