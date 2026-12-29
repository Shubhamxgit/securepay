@echo off
cd /d "%~dp0"
docker compose --env-file .env.wallet -f compose.classroom.yaml up -d --build --force-recreate
if errorlevel 1 pause
