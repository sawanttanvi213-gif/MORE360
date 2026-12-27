@echo off
rem Stops MORE360. The database is kept.
title MORE360
cd /d "%~dp0"
set "PATH=%PATH%;%ProgramFiles%\Docker\Docker\resources\bin"
docker compose down
echo.
pause
