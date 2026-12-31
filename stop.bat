@echo off
title Stop FileFlow
echo Stopping any running FileFlow servers...

cd /d "%~dp0"

REM 1. Stop processes listening on FileFlow ports (Flask 5000, WebDAV 8081)
powershell -NoProfile -Command "$ErrorActionPreference = 'SilentlyContinue'; try { Get-NetTCPConnection -LocalPort 5000,8081 -State Listen | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { Stop-Process -Id $_ -Force } } catch {}; exit 0" 2>nul

REM 2. Stop Python processes running FileFlow scripts
powershell -NoProfile -Command "$ErrorActionPreference = 'SilentlyContinue'; try { Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and ($_.CommandLine -match 'run\.py|server\.py|webdav_server\.py|main\.py') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force } } catch {}; exit 0" 2>nul

echo Done.
ping -n 2 127.0.0.1 >nul
exit /b 0
