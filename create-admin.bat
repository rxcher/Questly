@echo off
setlocal
cd /d "%~dp0"
echo Start Questly first. Enter a NEW email and your name.
echo Password input is hidden. Type it twice when prompted.
docker compose exec app python manage.py createsuperuser
if errorlevel 1 (
  pause
  exit /b 1
)
for /f "tokens=2 delims=:" %%P in ('docker compose port app 8000') do start "" "http://127.0.0.1:%%P/admin/"
pause
