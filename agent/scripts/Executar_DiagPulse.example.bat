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
set /p "UNIT_CODE=Informe o codigo exclusivo deste PC (ex: MATRIZ-TI-01) ou SAIR: "
if "%UNIT_CODE%"=="" (
  echo [DiagPulse] Erro: informe uma nomenclatura exclusiva para identificar esta estacao.
  goto ASK_UNIT
)
if /i "%UNIT_CODE%"=="SAIR" exit /b 0

echo.
echo [DiagPulse] Verificando nomenclatura e executando diagnostico para "%UNIT_CODE%"...

if exist "%CONFIG_PATH%" (
  "%EXE_PATH%" run --config "%CONFIG_PATH%" --out-dir "%OUT_DIR%" --unit "%UNIT_CODE%"
) else (
  "%EXE_PATH%" run --out-dir "%OUT_DIR%" --unit "%UNIT_CODE%"
)

set "EXIT_CODE=%ERRORLEVEL%"
echo.
if "%EXIT_CODE%"=="4" goto HANDLE_CONFLICT
if "%EXIT_CODE%"=="2" goto HANDLE_INVALID
if not "%EXIT_CODE%"=="0" goto HANDLE_ERROR

echo [DiagPulse] Relatorios salvos em: %OUT_DIR%
start "" explorer "%OUT_DIR%"
pause
exit /b 0

:HANDLE_CONFLICT
echo [DiagPulse] BLOQUEADO: conflito de nomenclatura detectado.
echo [DiagPulse] Digite uma nova nomenclatura abaixo sem fechar esta janela, ou SAIR para encerrar.
echo.
goto ASK_UNIT

:HANDLE_INVALID
echo [DiagPulse] Codigo invalido. Use apenas letras, numeros, "-" ou "_".
echo.
goto ASK_UNIT

:HANDLE_ERROR
echo [DiagPulse] Finalizado com codigo de erro %EXIT_CODE%.
pause
exit /b %EXIT_CODE%
