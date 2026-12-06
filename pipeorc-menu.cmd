@echo off
rem pipeorc - menu para testes rapidos no Windows.
rem Uso: dois cliques neste arquivo, ou arraste o .py de uma pipeline para cima dele (registra e abre o menu).
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"
title pipeorc - testes rápidos

set "PO=%~dp0.venv\Scripts\pipeorc.exe"
set "PY=%~dp0.venv\Scripts\python.exe"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
if defined PIPEORC_HOME (set "DADOS=%PIPEORC_HOME%") else (set "DADOS=%LOCALAPPDATA%\pipeorc")
set "MEMO=%DADOS%\menu-ultimo.txt"
set "ARQ="
set "PIPE="
set "VAZIAS=0"

if not exist "%PO%" (
  echo Não achei o ambiente do projeto em "%~dp0.venv".
  echo Prepare-o como no README, seção "Desenvolvimento", e abra este menu de novo.
  pause
  exit /b 1
)

if exist "%MEMO%" for /f "usebackq tokens=1,* delims==" %%A in ("%MEMO%") do (
  if /i "%%A"=="ARQ" set "ARQ=%%B"
  if /i "%%A"=="PIPE" set "PIPE=%%B"
)

if not "%~1"=="" (
  set "NOVO=%~f1"
  call :registrar_novo
)

:menu
echo.
echo  ==========================================================
echo   pipeorc - testes rápidos
echo  ==========================================================
echo   1  Abrir a interface (liga o servidor se precisar)
echo   2  Registrar ou atualizar uma pipeline (.py)
echo   3  Rodar uma pipeline e acompanhar
echo   4  Ver os runs recentes
echo   5  Diagnóstico (servidor, Docker, contêineres)
echo   6  Reiniciar o servidor (depois de mudar o código do pipeorc)
echo   7  Atualizar o pipeorc (dependências e interface) e reiniciar
echo   8  Parar o servidor
echo   0  Sair
echo.

:perguntar
set "OP="
set /p "OP=Escolha e tecle Enter: "
if defined OP goto escolheu
rem Enter vazio só repete a pergunta; muitas respostas vazias seguidas = entrada fechada, então sai.
set /a VAZIAS+=1
if %VAZIAS% GEQ 30 exit /b 0
goto perguntar

:escolheu
set "VAZIAS=0"
echo.
if "%OP%"=="1" (call :abrir & goto menu)
if "%OP%"=="2" (call :registrar & goto menu)
if "%OP%"=="3" (call :rodar & goto menu)
if "%OP%"=="4" (call :runs & goto menu)
if "%OP%"=="5" ("%PO%" doctor & goto menu)
if "%OP%"=="6" (call :reiniciar & goto menu)
if "%OP%"=="7" (call :atualizar & goto menu)
if "%OP%"=="8" ("%PO%" server stop & goto menu)
if "%OP%"=="0" exit /b 0
echo Opção inválida: %OP%
goto menu

rem ---------------------------------------------------------------- servidor
:garantir_servidor
"%PO%" init >nul
"%PO%" server status >nul 2>&1 && exit /b 0
echo Ligando o servidor...
"%PO%" server start --detach
exit /b %errorlevel%

:abrir
call :garantir_servidor || exit /b 1
"%PO%" ui
exit /b 0

:reiniciar
"%PO%" server stop
call :garantir_servidor
exit /b %errorlevel%

rem ---------------------------------------------------------------- pipelines
:registrar
if defined ARQ (
  echo Último arquivo: "%ARQ%"
  echo Tecle Enter para registrar o mesmo de novo, ou arraste outro .py para esta janela e tecle Enter.
) else (
  echo Arraste o arquivo .py da pipeline para esta janela e tecle Enter.
)
set "NOVO="
set /p "NOVO=Arquivo: "
if not defined NOVO set "NOVO=%ARQ%"
if not defined NOVO exit /b 1

:registrar_novo
set "NOVO=%NOVO:"=%"
if not exist "%NOVO%" (
  echo Arquivo não encontrado: "%NOVO%"
  exit /b 1
)
set "ARQ=%NOVO%"
call :garantir_servidor || exit /b 1
"%PO%" register "%ARQ%"
call :lembrar
exit /b 0

:rodar
call :garantir_servidor || exit /b 1
"%PO%" pipelines
if defined PIPE echo Tecle Enter para rodar "%PIPE%" de novo, ou digite o nome de outra pipeline.
set "NOVO="
set /p "NOVO=Pipeline: "
if not defined NOVO set "NOVO=%PIPE%"
if not defined NOVO exit /b 1
"%PO%" show "%NOVO%" >nul 2>&1 || (
  echo Pipeline não encontrada: "%NOVO%". Confira o nome na lista acima.
  exit /b 1
)
set "PIPE=%NOVO%"
call :lembrar
"%PO%" run "%PIPE%" --watch
exit /b 0

:runs
call :garantir_servidor || exit /b 1
"%PO%" runs
exit /b 0

:lembrar
if not exist "%DADOS%" exit /b 0
> "%MEMO%" (
  if defined ARQ echo ARQ=%ARQ%
  if defined PIPE echo PIPE=%PIPE%
)
exit /b 0

rem ---------------------------------------------------------------- atualização do pipeorc
:atualizar
rem O servidor para antes: no Windows, arquivos em uso não podem ser substituídos.
"%PO%" server stop
echo Dependências Python (requirements-dev.lock)...
"%PY%" -m pip install --disable-pip-version-check -q -r requirements-dev.lock || goto atualizar_falhou
echo Pacote pipeorc (modo editável)...
"%PY%" -m pip install --disable-pip-version-check -q --no-deps -e . || goto atualizar_falhou
where npm >nul 2>&1 || (
  echo Node.js não encontrado: a interface não foi refeita.
  goto atualizar_fim
)
pushd web
if not exist node_modules (
  echo Dependências da interface ^(npm ci^)...
  call npm ci --no-audit --no-fund || (popd & goto atualizar_falhou)
)
echo Refazendo a interface...
call npm run --silent build || (popd & goto atualizar_falhou)
popd

:atualizar_fim
call :garantir_servidor
echo Atualização concluída.
exit /b 0

:atualizar_falhou
echo A atualização falhou; veja as mensagens acima. Se o erro for da interface, apague a pasta web\node_modules e tente de novo.
exit /b 1
