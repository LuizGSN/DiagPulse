# Build standalone Windows executable (agent/dist/diagpulse.exe)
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
        --name diagpulse `
        --paths src `
        --collect-submodules diagpulse `
        src/diagpulse/cli.py

    Write-Host ""
    Write-Host "[DiagPulse] Executavel gerado em: $(Join-Path $AgentDir 'dist\diagpulse.exe')"
}
finally {
    Pop-Location
}
