@echo off
cd /d "%~dp0"

if not exist "%~dp0blockchain_worker_logs" mkdir "%~dp0blockchain_worker_logs"

start "TraceMed Job Worker" /D "%~dp0" /min powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\blockchain_job_worker_loop.ps1"
start "TraceMed Event Worker" /D "%~dp0" /min powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\blockchain_event_worker_loop.ps1"
start "TraceMed Reconcile Worker" /D "%~dp0" /min powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\blockchain_reconcile_worker_loop.ps1"

echo Blockchain workers are starting in minimized windows.
echo Logs folder: %~dp0blockchain_worker_logs
echo.
echo Press any key to close this window...
pause >nul
