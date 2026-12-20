@echo off
setlocal
cd /d "%~dp0"
if not exist backups mkdir backups
set "FILE=backups\questly-%RANDOM%-%RANDOM%.dump"
if exist "%FILE%" exit /b 1
docker compose exec -T db pg_dump -U postgres -d questly -Fc >"%FILE%.partial"
if errorlevel 1 (
  echo Backup failed. Start Questly and try again.
  pause
  exit /b 1
)
move "%FILE%.partial" "%FILE%" >nul
if errorlevel 1 exit /b 1
echo Saved %FILE%
pause
