# Build standalone Windows executable (agent/dist/jareiniciou.exe)
$ErrorActionPreference = "Stop"

$AgentDir = Split-Path -Parent $PSScriptRoot
Push-Location $AgentDir
try {
    $Python = Join-Path $AgentDir ".venv\Scripts\python.exe"
    if (-not (Test-Path $Python)) {
        throw "Virtualenv not found at $Python. Create it first with: python -m venv .venv"
    }

    & $Python -m pip install -r requirements-build.txt
    & $Python -m PyInstaller `
        --onefile `
        --clean `
        --noconfirm `
        --name jareiniciou `
        --paths src `
        --collect-submodules jareiniciou `
        src/jareiniciou/cli.py

    Write-Host ""
    Write-Host "[JaReiniciou?] Executavel gerado em: $(Join-Path $AgentDir 'dist\jareiniciou.exe')"
}
finally {
    Pop-Location
}
