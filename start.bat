@echo off
title FileFlow Automation System
echo ======================================================
echo   Launching FileFlow (Watcher + WebDAV + Dashboard)
echo ======================================================
echo.

cd /d "%~dp0"

REM 1. Prefer local virtual environment if present
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" run.py %*
    goto :check_exit
)

REM 2. Try Python Launcher (py -3)
where py >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    py -3 run.py %*
    goto :check_exit
)

REM 3. Try standard Python on PATH
where python >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    python run.py %*
    goto :check_exit
)

REM 4. Fallback to common Windows Python 3.12 install location
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" run.py %*
    goto :check_exit
)

echo [ERROR] Python not found! Please ensure Python 3.11+ is installed.
pause
exit /b 1

:check_exit
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Process exited with code %ERRORLEVEL%.
    pause
)

