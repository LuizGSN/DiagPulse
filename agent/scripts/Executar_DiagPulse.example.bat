@echo off
setlocal EnableExtensions

set "SHARE_DIR=%~dp0"
set "EXE_PATH=%SHARE_DIR%diagpulse.exe"
set "CONFIG_PATH=%SHARE_DIR%diagpulse.config.json"
set "OUT_DIR=%TEMP%\DiagPulse"

if not exist "%EXE_PATH%" (
  echo [DiagPulse] Erro: executavel nao encontrado em "%EXE_PATH%"
  pause
  exit /b 1
)

if not exist "%OUT_DIR%" mkdir "%OUT_DIR%"

set /p "UNIT_CODE=Informe o codigo da unidade/setor (ex: RECEP-01) [GERAL]: "
if "%UNIT_CODE%"=="" set "UNIT_CODE=GERAL"

echo.
echo [DiagPulse] Executando diagnostico somente leitura para unidade %UNIT_CODE%...

if exist "%CONFIG_PATH%" (
  "%EXE_PATH%" run --config "%CONFIG_PATH%" --out-dir "%OUT_DIR%" --unit "%UNIT_CODE%"
) else (
  "%EXE_PATH%" run --out-dir "%OUT_DIR%" --unit "%UNIT_CODE%"
)

set "EXIT_CODE=%ERRORLEVEL%"
echo.
if not "%EXIT_CODE%"=="0" (
  echo [DiagPulse] Finalizado com codigo de erro %EXIT_CODE%.
) else (
  echo [DiagPulse] Relatorios salvos em: %OUT_DIR%
  start "" explorer "%OUT_DIR%"
)

pause
exit /b %EXIT_CODE%
