@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "ROOT=%~dp0"
set "LOG=%ROOT%logs\bat.log"
if not exist "%ROOT%logs" mkdir "%ROOT%logs" 2>nul

call :log "===== AI Smart MT5 launcher ====="

if "%~1"=="" goto MENU

if /i not "%~1"=="--install" if not "%~2"=="" goto BAD_SECOND_ARG
if /i "%~1"=="--install" if not "%~2"=="" if /i not "%~2"=="--no-register" if /i not "%~2"=="--register" goto BAD_SECOND_ARG
set "INSTALL_REGISTER=-Register"
if /i "%~2"=="--no-register" set "INSTALL_REGISTER="

if /i "%~1"=="--help" goto HELP
if /i "%~1"=="--guide" goto GUIDE
if /i "%~1"=="--check" goto CHECK
if /i "%~1"=="--install" goto INSTALL
if /i "%~1"=="--register" goto REGISTER
if /i "%~1"=="--start" goto START
if /i "%~1"=="--start-live" goto START_LIVE
if /i "%~1"=="--status" goto STATUS
if /i "%~1"=="--open" goto OPEN
if /i "%~1"=="--stop" goto STOP

echo Unknown option: %~1
echo Use --help for options.
exit /b 2

:BAD_SECOND_ARG
echo Unknown option: %~2
echo Use --help for options.
exit /b 2

:HELP
echo AI Smart MT5 launcher
echo.
echo   run AI Smart MT5.bat            open the menu
echo   run AI Smart MT5.bat --install              install/update and register logon start
echo   run AI Smart MT5.bat --install --no-register  install/update without logon registration
echo   run AI Smart MT5.bat --register             register logon start (needs elevation)
echo   run AI Smart MT5.bat --check                run diagnostics (exit 0 ok, 2 problems)
echo   run AI Smart MT5.bat --start                start API, paper worker, and web
echo   run AI Smart MT5.bat --start-live             start live worker (stops paper; requires live config/approval)
echo   run AI Smart MT5.bat --status               show running state (exit 3 if not all running)
echo   run AI Smart MT5.bat --open                 start if needed and open http://127.0.0.1:4173
echo   run AI Smart MT5.bat --stop                 stop all local processes/tasks
echo   run AI Smart MT5.bat --guide                show documentation paths
echo.
echo Exit codes: 0 ok, 2 prerequisites/check/install/update problem,
echo   3 start/status/open not all ready, 4 stop incomplete,
echo   5 install done but logon registration failed/needs elevation.
echo Default --install attempts logon registration; use --no-register without elevation.
echo Paper-only by default. No credentials or secrets are written here.
exit /b 0

:CHECK
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\runtime_control.ps1" -Action Check
if "%IN_MENU%"=="1" goto MENU
exit /b %ERRORLEVEL%

:START
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\runtime_control.ps1" -Action Start
if "%IN_MENU%"=="1" goto MENU
exit /b %ERRORLEVEL%

:START_LIVE
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\runtime_control.ps1" -Action StartLiveWorker
if "%IN_MENU%"=="1" goto MENU
exit /b %ERRORLEVEL%

:STATUS
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\runtime_control.ps1" -Action Status
set "RC=%ERRORLEVEL%"
call :log "status exit %RC%"
if "%IN_MENU%"=="1" goto MENU
exit /b %RC%

:OPEN
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\runtime_control.ps1" -Action Open
set "RC=%ERRORLEVEL%"
call :log "open exit %RC%"
if "%IN_MENU%"=="1" goto MENU
exit /b %RC%

:STOP
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\runtime_control.ps1" -Action Stop
if "%IN_MENU%"=="1" goto MENU
exit /b %ERRORLEVEL%

:INSTALL
call :InstallCore
exit /b %ERRORLEVEL%

:REGISTER
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\runtime_control.ps1" -Action Register
set "RC=%ERRORLEVEL%"
call :log "register exit %RC%"
exit /b %RC%

:GUIDE
echo README:  %ROOT%README.md
echo Windows: %ROOT%docs\RUN_WINDOWS.md
echo Runbook: %ROOT%docs\runbook.md
set "LATEST_PLAN="
for /f "delims=" %%P in ('dir /b /o-d "%ROOT%.hermes\plans\*.md" 2^>nul') do if not defined LATEST_PLAN set "LATEST_PLAN=%%P"
if defined LATEST_PLAN echo Plan:    %ROOT%.hermes\plans\%LATEST_PLAN%
if not defined LATEST_PLAN echo Plan:    none
start "" "%ROOT%docs\runbook.md"
call :log "guide"
if "%IN_MENU%"=="1" goto MENU
exit /b 0

:MENU
set "IN_MENU=1"
echo.
echo ============================================
echo   AI Smart MT5 - local launcher
echo ============================================
echo   1) Install / update
echo   2) Check / diagnose
echo   3) Start API + paper worker + web
echo   4) Stop all
echo   5) Guide
echo   6) Status / running state
echo   7) Open web (start if needed)
echo   8) Start live worker (stops paper; requires live config/approval)
echo   0) Exit
echo.
set "CHOICE="
set /p "CHOICE=Choose [0-8]: "
if "%CHOICE%"=="1" call :InstallCore & goto MENU
if "%CHOICE%"=="2" goto CHECK
if "%CHOICE%"=="3" goto START
if "%CHOICE%"=="4" goto STOP
if "%CHOICE%"=="5" goto GUIDE
if "%CHOICE%"=="6" goto STATUS
if "%CHOICE%"=="7" goto OPEN
if "%CHOICE%"=="8" goto START_LIVE
if "%CHOICE%"=="0" goto END
echo Invalid choice.
timeout /t 2 >nul
goto MENU

:END
call :log "exit"
exit /b 0

:InstallCore
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\runtime_control.ps1" -Action Install %INSTALL_REGISTER%
set "RC=%ERRORLEVEL%"
call :log "install exit %RC%"
if "%RC%"=="5" echo Install/update complete, but logon registration failed/needs elevation (exit 5).
if not "%RC%"=="0" if not "%RC%"=="5" echo Install/update failed with exit %RC%.
if "%RC%"=="0" echo Install/update complete. Next: --check, --start/--open, or --stop.
exit /b %RC%

:log
echo %~1 >> "%LOG%"
exit /b 0