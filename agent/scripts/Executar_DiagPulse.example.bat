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

:MENU
cls
echo ======================================================
echo           DiagPulse - Caixa de Ferramentas
echo ======================================================
echo  [1] Diagnostico Completo (hardware + rede + impressao)
echo  [2] Validar PC Novo / Pos-Formatacao (perfil setup)
echo  [3] Limpeza Segura de Temporarios e Cache
echo  [4] Limpar Cache DNS e Testar Rede
echo  [0] Sair
echo ======================================================
set "OPCAO="
set /p "OPCAO=Escolha uma opcao: "

if "%OPCAO%"=="1" goto OPT_FULL
if "%OPCAO%"=="2" goto OPT_SETUP
if "%OPCAO%"=="3" goto OPT_CLEAN
if "%OPCAO%"=="4" goto OPT_DNS
if "%OPCAO%"=="0" exit /b 0
echo.
echo [DiagPulse] Opcao invalida.
timeout /t 2 >nul
goto MENU

:OPT_FULL
set "PROFILE=full"
goto ASK_UNIT

:OPT_SETUP
set "PROFILE=setup"
goto ASK_UNIT

:ASK_UNIT
set "UNIT_CODE="
set /p "UNIT_CODE=Informe o codigo exclusivo deste PC (ex: CAMBEBA-ATD-01) ou VOLTAR: "
if "%UNIT_CODE%"=="" (
  echo [DiagPulse] Erro: informe uma nomenclatura exclusiva para identificar esta estacao.
  goto ASK_UNIT
)
if /i "%UNIT_CODE%"=="VOLTAR" goto MENU

echo.
echo [DiagPulse] Executando diagnostico (%PROFILE%) para "%UNIT_CODE%"...

if exist "%CONFIG_PATH%" (
  "%EXE_PATH%" run --config "%CONFIG_PATH%" --out-dir "%OUT_DIR%" --unit "%UNIT_CODE%" --profile "%PROFILE%"
) else (
  "%EXE_PATH%" run --out-dir "%OUT_DIR%" --unit "%UNIT_CODE%" --profile "%PROFILE%"
)

set "EXIT_CODE=%ERRORLEVEL%"
echo.
if "%EXIT_CODE%"=="4" goto HANDLE_CONFLICT
if "%EXIT_CODE%"=="2" goto HANDLE_INVALID
if not "%EXIT_CODE%"=="0" goto HANDLE_ERROR

echo [DiagPulse] Relatorio salvo/atualizado em: %OUT_DIR%
start "" explorer "%OUT_DIR%"
pause
goto MENU

:HANDLE_CONFLICT
echo [DiagPulse] BLOQUEADO: conflito de nomenclatura detectado.
echo [DiagPulse] Digite uma nova nomenclatura abaixo sem fechar esta janela, ou VOLTAR para o menu.
echo.
goto ASK_UNIT

:HANDLE_INVALID
echo [DiagPulse] Codigo invalido. Use apenas letras, numeros, "-" ou "_".
echo.
goto ASK_UNIT

:HANDLE_ERROR
echo [DiagPulse] Finalizado com codigo de erro %EXIT_CODE%.
pause
goto MENU

:OPT_CLEAN
echo.
"%EXE_PATH%" clean --dry-run
echo.
set "CONFIRMA="
set /p "CONFIRMA=Deseja executar a limpeza segura agora? [s/N]: "
if /i "%CONFIRMA%"=="S" (
  echo.
  "%EXE_PATH%" clean --yes
) else (
  echo [DiagPulse] Limpeza cancelada.
)
echo.
pause
goto MENU

:OPT_DNS
echo.
if exist "%CONFIG_PATH%" (
  "%EXE_PATH%" fix-dns --config "%CONFIG_PATH%"
) else (
  "%EXE_PATH%" fix-dns
)
echo.
pause
goto MENU
