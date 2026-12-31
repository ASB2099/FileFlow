@echo off
title FileFlow WebDAV Server
echo Starting WebDAV Server...
cd /d "%~dp0"

if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" webdav_server.py %*
    goto :end
)

where py >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    py -3 webdav_server.py %*
    goto :end
)

where python >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    python webdav_server.py %*
    goto :end
)

if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" webdav_server.py %*
    goto :end
)

:end
pause
