@echo off
cd /d "%~dp0"
taskkill /F /FI "WINDOWTITLE eq TraceMed Job Worker*" >nul 2>nul
taskkill /F /FI "WINDOWTITLE eq TraceMed Event Worker*" >nul 2>nul
taskkill /F /FI "WINDOWTITLE eq TraceMed Reconcile Worker*" >nul 2>nul
echo Blockchain worker windows stopped if they were running.
echo.
echo Press any key to close this window...
pause >nul
