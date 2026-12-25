@echo off
setlocal enabledelayedexpansion

REM ============================================================================
REM RTQI_SW Windows Launcher (start | stop | restart | status)
REM Logs lifecycle events to results\logs\runtime.log
REM Redirects app stdout/stderr to results\logs\stdout.log and stderr.log
REM ============================================================================

set "ROOT_DIR=%~dp0"
if "%ROOT_DIR:~-1%"=="\" set "ROOT_DIR=%ROOT_DIR:~0,-1%"
cd /d "%ROOT_DIR%"

set "LOG_DIR=%ROOT_DIR%\results\logs"
set "LOG_FILE=%LOG_DIR%\runtime.log"
set "OUT_LOG=%LOG_DIR%\stdout.log"
set "ERR_LOG=%LOG_DIR%\stderr.log"
set "PID_FILE=%LOG_DIR%\rtqi.pid"
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"

set "ACTION=%~1"
set "MODE=%~2"
set "CONFIG=%~3"

if "%ACTION%"=="" set "ACTION=start"
if "%MODE%"=="" set "MODE=gui"
if "%CONFIG%"=="" set "CONFIG=config\settings.yaml"

REM Resolve Python executable (prefer local venv if present)
set "PYTHON_EXE=python"
if exist "%ROOT_DIR%\venv\Scripts\python.exe" set "PYTHON_EXE=%ROOT_DIR%\venv\Scripts\python.exe"
if exist "%ROOT_DIR%\.venv\Scripts\python.exe" set "PYTHON_EXE=%ROOT_DIR%\.venv\Scripts\python.exe"

if /i "%ACTION%"=="start" goto :do_start
if /i "%ACTION%"=="stop" goto :do_stop
if /i "%ACTION%"=="restart" goto :do_restart
if /i "%ACTION%"=="status" goto :do_status

echo Usage: rtqi.bat [start^|stop^|restart^|status] [gui^|headless] [config_path]
exit /b 1

:log_event
set "LOG_MSG=%~1"
powershell -NoProfile -Command "Add-Content -Path $env:LOG_FILE -Value ('[' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + '] ' + $env:LOG_MSG)"
exit /b 0

:check_running
set "RUNNING_PID="
if not exist "%PID_FILE%" exit /b 1
set /p RUNNING_PID=<"%PID_FILE%"
if "%RUNNING_PID%"=="" exit /b 1
powershell -NoProfile -Command "if (Get-Process -Id ([int]$env:RUNNING_PID) -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"
if errorlevel 1 (
    del /f /q "%PID_FILE%" >nul 2>&1
    set "RUNNING_PID="
    exit /b 1
)
exit /b 0

:do_status
call :check_running
if defined RUNNING_PID (
    echo [RUNNING] RTQI_SW PID=%RUNNING_PID% ^| Log: %LOG_FILE%
    exit /b 0
) else (
    echo [STOPPED] RTQI_SW is not running. ^| Log: %LOG_FILE%
    exit /b 1
)

:do_start
call :check_running
if defined RUNNING_PID (
    echo [INFO] RTQI_SW is already running ^(PID=%RUNNING_PID%^). Use "rtqi.bat restart" to restart.
    exit /b 0
)

call :log_event "START mode=%MODE% config=%CONFIG% python=%PYTHON_EXE%"

if /i "%MODE%"=="headless" (
    powershell -NoProfile -Command "$p = Start-Process -FilePath $env:PYTHON_EXE -ArgumentList @('-u', 'main.py', '--headless', '--config', $env:CONFIG) -WorkingDirectory $env:ROOT_DIR -RedirectStandardOutput $env:OUT_LOG -RedirectStandardError $env:ERR_LOG -WindowStyle Hidden -PassThru; Set-Content -Path $env:PID_FILE -Value $p.Id"
) else (
    powershell -NoProfile -Command "$p = Start-Process -FilePath $env:PYTHON_EXE -ArgumentList @('-u', 'main.py', '--config', $env:CONFIG) -WorkingDirectory $env:ROOT_DIR -RedirectStandardOutput $env:OUT_LOG -RedirectStandardError $env:ERR_LOG -PassThru; Set-Content -Path $env:PID_FILE -Value $p.Id"
)

ping -n 2 127.0.0.1 >nul
call :check_running
if defined RUNNING_PID (
    call :log_event "STARTED PID=%RUNNING_PID% mode=%MODE%"
    echo [OK] RTQI_SW started ^(PID=%RUNNING_PID%, mode=%MODE%^).
    echo      Runtime Log: %LOG_FILE%
    echo      App Out/Err: %OUT_LOG% ^| %ERR_LOG%
    exit /b 0
) else (
    call :log_event "ERROR failed to start mode=%MODE%"
    echo [ERROR] RTQI_SW failed to start. Check %LOG_FILE% and %ERR_LOG%
    exit /b 1
)

:do_stop
call :check_running
if not defined RUNNING_PID (
    echo [INFO] RTQI_SW is not running.
    call :log_event "STOP requested (not running)"
    exit /b 0
)

call :log_event "STOP PID=%RUNNING_PID%"
taskkill /PID %RUNNING_PID% /T >nul 2>&1
ping -n 3 127.0.0.1 >nul
powershell -NoProfile -Command "if (Get-Process -Id ([int]$env:RUNNING_PID) -ErrorAction SilentlyContinue) { Stop-Process -Id ([int]$env:RUNNING_PID) -Force -ErrorAction SilentlyContinue }"
del /f /q "%PID_FILE%" >nul 2>&1
call :log_event "STOPPED PID=%RUNNING_PID%"
echo [OK] RTQI_SW stopped ^(PID=%RUNNING_PID%^).
exit /b 0

:do_restart
call :log_event "RESTART requested mode=%MODE% config=%CONFIG%"
call :do_stop
ping -n 2 127.0.0.1 >nul
call :do_start
exit /b %ERRORLEVEL%
