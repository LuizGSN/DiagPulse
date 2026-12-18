@echo off
setlocal EnableExtensions

set "SHARE_DIR=%~dp0"
set "EXE_PATH=%SHARE_DIR%jareiniciou.exe"
set "CONFIG_PATH=%SHARE_DIR%jareiniciou.config.json"
set "OUT_DIR=%SHARE_DIR%Relatorios"
set "FALLBACK_DIR=%TEMP%\JaReiniciou"

if not exist "%EXE_PATH%" (
  echo [JaReiniciou?] Erro: executavel nao encontrado em "%EXE_PATH%"
  pause
  exit /b 1
)

if not exist "%OUT_DIR%" mkdir "%OUT_DIR%" 2>nul
set "WRITE_PROBE=%OUT_DIR%\.write_test_%RANDOM%.tmp"
type nul > "%WRITE_PROBE%" 2>nul
if exist "%WRITE_PROBE%" (
  del /q "%WRITE_PROBE%" >nul 2>&1
) else (
  echo [JaReiniciou?] Aviso: sem permissao para gravar na pasta de rede. Salvando em "%FALLBACK_DIR%".
  set "OUT_DIR=%FALLBACK_DIR%"
  if not exist "%OUT_DIR%" mkdir "%OUT_DIR%"
)

:MENU
cls
echo ======================================================
echo           JaReiniciou? - Caixa de Ferramentas
echo ======================================================
echo  [1] Diagnostico Completo (hardware + rede + impressao)
echo  [2] Limpeza Segura de Temporarios e Cache
echo  [3] Limpar Cache DNS e Testar Rede
echo  [4] Destravar Fila de Impressao (Spooler)
echo  [5] Limpeza de Drivers de Impressora Orfaos
echo  [0] Sair
echo ======================================================
set "OPCAO="
set /p "OPCAO=Escolha uma opcao: "

if "%OPCAO%"=="1" goto ASK_UNIT
if "%OPCAO%"=="2" goto OPT_CLEAN
if "%OPCAO%"=="3" goto OPT_DNS
if "%OPCAO%"=="4" goto OPT_SPOOLER
if "%OPCAO%"=="5" goto OPT_DRIVERS
if "%OPCAO%"=="0" exit /b 0
echo.
echo [JaReiniciou?] Opcao invalida.
timeout /t 2 >nul
goto MENU

:ASK_UNIT
set "UNIT_CODE="
set /p "UNIT_CODE=Informe o codigo exclusivo deste PC (ex: CAMBEBA-ATD-01) ou VOLTAR: "
if "%UNIT_CODE%"=="" (
  echo [JaReiniciou?] Erro: informe uma nomenclatura exclusiva para identificar esta estacao.
  goto ASK_UNIT
)
if /i "%UNIT_CODE%"=="VOLTAR" goto MENU

echo.
echo [JaReiniciou?] Executando diagnostico completo para "%UNIT_CODE%"...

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

echo [JaReiniciou?] Relatorio salvo/atualizado em: %OUT_DIR%
start "" explorer "%OUT_DIR%"
pause
goto MENU

:HANDLE_CONFLICT
echo [JaReiniciou?] BLOQUEADO: conflito de nomenclatura detectado.
echo [JaReiniciou?] Digite uma nova nomenclatura abaixo sem fechar esta janela, ou VOLTAR para o menu.
echo.
goto ASK_UNIT

:HANDLE_INVALID
echo [JaReiniciou?] Codigo invalido. Use apenas letras, numeros, "-" ou "_".
echo.
goto ASK_UNIT

:HANDLE_ERROR
echo [JaReiniciou?] Finalizado com codigo de erro %EXIT_CODE%.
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
  echo [JaReiniciou?] Limpeza cancelada.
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

:OPT_SPOOLER
echo.
set "CONFIRMA="
set /p "CONFIRMA=Parar Spooler, limpar fila travada e reiniciar? [s/N]: "
if /i "%CONFIRMA%"=="S" (
  echo.
  "%EXE_PATH%" fix-spooler
) else (
  echo [JaReiniciou?] Operacao cancelada.
)
echo.
pause
goto MENU

:OPT_DRIVERS
echo.
"%EXE_PATH%" clean-print-drivers --dry-run
echo.
set "CONFIRMA="
set /p "CONFIRMA=Remover os drivers orfaos listados acima? [s/N]: "
if /i "%CONFIRMA%"=="S" (
  echo.
  "%EXE_PATH%" clean-print-drivers --yes
) else (
  echo [JaReiniciou?] Remocao cancelada.
)
echo.
pause
goto MENU
