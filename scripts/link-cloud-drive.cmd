@echo off
REM Double-click launcher for link-cloud-drive.ps1
REM Windows: directory junctions from the local cloud root (default: WPS)
REM into this repo. On Mac use scripts/link-cloud-drive.sh instead.
REM No admin rights required (junctions, not symlinks).
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0link-cloud-drive.ps1" %*
echo.
pause
