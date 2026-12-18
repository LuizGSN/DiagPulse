# Sincronizador automatico: pasta Relatorios (rede) -> API JaReiniciou
$ErrorActionPreference = "Stop"

$ExePath = if ($env:JAREINICIOU_EXE) { $env:JAREINICIOU_EXE } else { "C:\Users\SEU_USUARIO\JaReiniciou\agent\dist\jareiniciou.exe" }
$SourceDir = if ($env:JAREINICIOU_REPORTS_DIR) { $env:JAREINICIOU_REPORTS_DIR } else { "\\SERVIDOR\Compartilhamento\JaReiniciou\Relatorios" }
$ServerUrl = if ($env:JAREINICIOU_SERVER_URL) { $env:JAREINICIOU_SERVER_URL } else { "http://localhost:4000" }
$StateFile = Join-Path $env:LOCALAPPDATA "JaReiniciou\sync_state.json"

if (-not $env:JAREINICIOU_API_KEY) {
    throw "Defina a variavel de ambiente JAREINICIOU_API_KEY antes de executar."
}

& $ExePath sync `
    --source-dir $SourceDir `
    --server $ServerUrl `
    --state-file $StateFile
exit $LASTEXITCODE
