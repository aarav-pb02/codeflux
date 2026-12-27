[CmdletBinding()]
param([string]$PythonPath)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
Push-Location $root
try {
    if (-not (Get-Command node -ErrorAction SilentlyContinue) -or -not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
        throw 'Node.js 22.22.2+, 24.15+, or 26+ with npm is required. Install it, then run setup.ps1 again.'
    }
    $nodeVersion = (& node -p 'process.versions.node').Split('.')
    $major = [int]$nodeVersion[0]; $minor = [int]$nodeVersion[1]; $patch = [int]$nodeVersion[2]
    $supported = ($major -eq 22 -and ($minor -gt 22 -or ($minor -eq 22 -and $patch -ge 2))) -or ($major -eq 24 -and $minor -ge 15) -or $major -ge 26
    if (-not $supported) { throw 'Node.js 22.22.2+, 24.15+, or 26+ is required by the test tools.' }
    $python = Join-Path $root '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python)) {
        if ($PythonPath) {
            & $PythonPath -m venv .venv
            if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python virtual environment.' }
        } elseif (Get-Command uv -ErrorAction SilentlyContinue) {
            & uv --cache-dir "$root\data\setup-cache" venv --no-python-downloads --python '>=3.11' .venv
            if ($LASTEXITCODE -ne 0) { throw 'No usable Python 3.11+ found. Install Python or pass -PythonPath to setup.ps1.' }
        } else {
            $found = $false
            foreach ($candidate in @('py', 'python')) {
                if (Get-Command $candidate -ErrorAction SilentlyContinue) {
                    try {
                        & $candidate -c 'import sys; assert sys.version_info >= (3, 11), "Python 3.11+ required"'
                        if ($LASTEXITCODE -eq 0) {
                            & $candidate -m venv .venv
                            if ($LASTEXITCODE -ne 0) { throw 'Virtual environment creation failed.' }
                            $found = $true
                            break
                        }
                    } catch { Write-Host "Python candidate ${candidate}: $_" }
                }
            }
            if (-not $found) { throw 'Python 3.11+ not found. Install Python or run setup.ps1 -PythonPath C:\path\to\python.exe.' }
        }
    }
    & $python -c 'import sys; assert sys.version_info >= (3, 11), "Python 3.11+ required"'
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.11+ is required.' }
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        & uv --cache-dir "$root\data\setup-cache" pip install --python $python -r requirements.txt
    } else {
        & $python -m ensurepip --upgrade
        if ($LASTEXITCODE -ne 0) { throw 'Could not prepare pip in the local virtual environment.' }
        & $python -m pip install --cache-dir "$root\data\setup-cache" -r requirements.txt
    }
    if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed. See the error above.' }
    Push-Location (Join-Path $root 'frontend')
    try {
        & npm.cmd ci --cache "$root\data\npm-cache" --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw 'npm dependency installation failed. See the error above.' }
        & npm.cmd run build
        if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed. See the error above.' }
    } finally { Pop-Location }
    Write-Host 'Codeflux is ready. Run .\start.ps1'
} finally { Pop-Location }
