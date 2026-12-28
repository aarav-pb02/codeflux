[CmdletBinding()]
param([ValidateRange(1024, 65535)][int]$Port = 8000, [string[]]$RepositoryRoot = @())
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python) -or -not (Test-Path -LiteralPath 'frontend\dist\index.html')) {
        & (Join-Path $PSScriptRoot 'setup.ps1')
    }
    Write-Host "Codeflux: http://127.0.0.1:$Port  (Ctrl+C to stop)"
    if ($RepositoryRoot.Count -gt 0) {
        $resolvedRoots = $RepositoryRoot | ForEach-Object { (Resolve-Path -LiteralPath $_ -ErrorAction Stop).Path }
        $env:CODEFLUX_REPOSITORY_ROOTS = $resolvedRoots -join [IO.Path]::PathSeparator
    }
    & $python -m uvicorn backend.main:app --host 127.0.0.1 --port $Port
    if ($LASTEXITCODE -ne 0) { throw "Backend exited with code $LASTEXITCODE. Review the error above (including possible port conflicts)." }
} finally { Pop-Location }
