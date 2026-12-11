@echo off
setlocal EnableExtensions

set "SHARE_DIR=%~dp0"
set "EXE_PATH=%SHARE_DIR%diagpulse.exe"
set "CONFIG_PATH=%SHARE_DIR%diagpulse.config.json"
set "OUT_DIR=%SHARE_DIR%Relatorios"
set "FALLBACK_DIR=%TEMP%\DiagPulse"

if not exist "%EXE_PATH%" (
  echo [DiagPulse] Erro: executavel nao encontrado em "%EXE_PATH%"
  pause
  exit /b 1
)

if not exist "%OUT_DIR%" mkdir "%OUT_DIR%" 2>nul
set "WRITE_PROBE=%OUT_DIR%\.write_test_%RANDOM%.tmp"
type nul > "%WRITE_PROBE%" 2>nul
if exist "%WRITE_PROBE%" (
  del /q "%WRITE_PROBE%" >nul 2>&1
) else (
  echo [DiagPulse] Aviso: sem permissao para gravar na pasta de rede. Salvando em "%FALLBACK_DIR%".
  set "OUT_DIR=%FALLBACK_DIR%"
  if not exist "%OUT_DIR%" mkdir "%OUT_DIR%"
)

:ASK_UNIT
set "UNIT_CODE="
set /p "UNIT_CODE=Informe o codigo/nomenclatura exclusivo deste PC (ex: RECEP-PC01): "
if "%UNIT_CODE%"=="" (
  echo [DiagPulse] Erro: informe uma nomenclatura exclusiva para identificar esta estacao.
  goto ASK_UNIT
)

echo.
echo [DiagPulse] Executando diagnostico somente leitura para "%UNIT_CODE%"...

if exist "%CONFIG_PATH%" (
  "%EXE_PATH%" run --config "%CONFIG_PATH%" --out-dir "%OUT_DIR%" --unit "%UNIT_CODE%"
) else (
  "%EXE_PATH%" run --out-dir "%OUT_DIR%" --unit "%UNIT_CODE%"
)

set "EXIT_CODE=%ERRORLEVEL%"
echo.
if "%EXIT_CODE%"=="4" (
  echo [DiagPulse] BLOQUEADO: ja existe outro computador fisico usando este mesmo hostname ou codigo "%UNIT_CODE%".
  echo [DiagPulse] Corrija a nomenclatura/nome do computador e execute novamente.
) else if not "%EXIT_CODE%"=="0" (
  echo [DiagPulse] Finalizado com codigo de erro %EXIT_CODE%.
) else (
  echo [DiagPulse] Relatorios salvos em: %OUT_DIR%
  start "" explorer "%OUT_DIR%"
)

pause
exit /b %EXIT_CODE%
