@echo off
setlocal
cd /d "%~dp0"
docker compose down
if errorlevel 1 (
    echo Could not stop Questly. Check Docker Desktop.
    pause
    exit /b 1
)
echo Questly stopped. Your data is saved.
