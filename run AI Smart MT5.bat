@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "ROOT=%~dp0"
set "LOG=%ROOT%logs\bat.log"
if not exist "%ROOT%logs" mkdir "%ROOT%logs" 2>nul

call :log "===== AI Smart MT5 launcher ====="

if "%~1"=="" goto MENU

if /i "%~1"=="--help" goto HELP
if /i "%~1"=="--guide" goto GUIDE
if /i "%~1"=="--check" goto CHECK
if /i "%~1"=="--install" goto INSTALL
if /i "%~1"=="--start" goto START
if /i "%~1"=="--stop" goto STOP

echo Unknown option: %~1
echo Use --help for options.
exit /b 2

:HELP
echo AI Smart MT5 launcher
echo.
echo   run AI Smart MT5.bat            open the menu
echo   run AI Smart MT5.bat --install  install/update and register logon start
echo   run AI Smart MT5.bat --check    run diagnostics (exit 0 ok, 2 problems)
echo   run AI Smart MT5.bat --start    start API, paper worker, and web preview
echo   run AI Smart MT5.bat --stop     stop all local processes/tasks
echo   run AI Smart MT5.bat --guide    show documentation paths
echo.
echo Paper-only by default. No credentials or secrets are written here.
exit /b 0

:CHECK
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\runtime_control.ps1" -Action Check
exit /b %ERRORLEVEL%

:START
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\runtime_control.ps1" -Action Start
exit /b %ERRORLEVEL%

:STOP
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\runtime_control.ps1" -Action Stop
exit /b %ERRORLEVEL%

:INSTALL
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\runtime_control.ps1" -Action Install -Register
exit /b %ERRORLEVEL%

:GUIDE
echo README:  %ROOT%README.md
echo Runbook: %ROOT%docs\runbook.md
echo Plan:    %ROOT%.hermes\plans\2026-12-16_073227-mt5-daily-use-hardening.md
start "" "%ROOT%docs\runbook.md"
exit /b 0

:MENU
echo.
echo ============================================
echo   AI Smart MT5 - local launcher
echo ============================================
echo   1) Install / update
echo   2) Check / diagnose
echo   3) Start API + paper worker + web
echo   4) Stop all
echo   5) Guide
echo   0) Exit
echo.
set "CHOICE="
set /p "CHOICE=Choose [0-5]: "
if "%CHOICE%"=="1" goto INSTALL
if "%CHOICE%"=="2" goto CHECK
if "%CHOICE%"=="3" goto START
if "%CHOICE%"=="4" goto STOP
if "%CHOICE%"=="5" goto GUIDE
if "%CHOICE%"=="0" goto END
echo Invalid choice.
timeout /t 2 >nul
goto MENU

:END
call :log "exit"
exit /b 0

:log
echo %~1 >> "%LOG%"
exit /b 0