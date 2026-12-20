@echo off
setlocal
cd /d "%~dp0"
docker info >nul 2>&1
if errorlevel 1 (
  echo Start Docker Desktop in Linux containers mode, then try again.
  pause
  exit /b 1
)
echo Starting Questly. First launch downloads Python and PostgreSQL 17.
docker compose up -d --build --wait --wait-timeout 180
if errorlevel 1 (
  echo Startup failed. If port 8085 is busy, put QUESTLY_PORT=8090 in .env
  docker compose logs --tail 25 app db init
  pause
  exit /b 1
)
for /f "tokens=2 delims=:" %%P in ('docker compose port app 8000') do set "WEBPORT=%%P"
if not defined WEBPORT (
  docker compose ps
  pause
  exit /b 1
)
start "" "http://127.0.0.1:%WEBPORT%/"
