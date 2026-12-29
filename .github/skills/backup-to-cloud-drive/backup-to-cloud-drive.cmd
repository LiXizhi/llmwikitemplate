@echo off
REM Double-click launcher for backup-to-cloud-drive.sh
REM One-directional backup: copies notes\ _wiki\ _draft\ from this repo INTO the
REM WPS cloud drive (repo -> drive only). rsync runs inside WSL.
REM Pass-through args work too, e.g.:  backup-to-cloud-drive.cmd --dry-run
chcp 65001 >nul
set "HERE=%~dp0"
REM Translate this Windows path to a WSL /mnt/c/... path and run the script.
for /f "usebackq delims=" %%I in (`wsl.exe wslpath -a "%HERE%backup-to-cloud-drive.sh"`) do set "WSLSCRIPT=%%I"
wsl.exe bash "%WSLSCRIPT%" %*
echo.
pause
