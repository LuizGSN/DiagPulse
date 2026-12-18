# Sincronizador automatico: pasta Relatorios (rede) -> API DiagPulse
$ErrorActionPreference = "Stop"

$ExePath = if ($env:DIAGPULSE_EXE) { $env:DIAGPULSE_EXE } else { "C:\Users\SEU_USUARIO\DiagPulse\agent\dist\diagpulse.exe" }
$SourceDir = if ($env:DIAGPULSE_REPORTS_DIR) { $env:DIAGPULSE_REPORTS_DIR } else { "\\SERVIDOR\Compartilhamento\DiagPulse\Relatorios" }
$ServerUrl = if ($env:DIAGPULSE_SERVER_URL) { $env:DIAGPULSE_SERVER_URL } else { "http://localhost:4000" }
$StateFile = Join-Path $env:LOCALAPPDATA "DiagPulse\sync_state.json"

if (-not $env:DIAGPULSE_API_KEY) {
    throw "Defina a variavel de ambiente DIAGPULSE_API_KEY antes de executar."
}

& $ExePath sync `
    --source-dir $SourceDir `
    --server $ServerUrl `
    --state-file $StateFile
exit $LASTEXITCODE
