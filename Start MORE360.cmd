@echo off
rem Starts MORE360 on Windows with Docker Desktop, and says what is wrong if it cannot.
setlocal
title MORE360
cd /d "%~dp0"
set "LOG=%~dp0more360-start.log"

if not exist "docker-compose.yml" (
  echo.
  echo  MORE360 files were not found next to this one.
  echo  If you opened it from inside the ZIP, close this window, right-click the ZIP,
  echo  choose "Extract All", then open "Start MORE360" in the extracted folder.
  goto stop
)

set "PATH=%PATH%;%ProgramFiles%\Docker\Docker\resources\bin"
where docker >nul 2>nul
if errorlevel 1 (
  echo.
  echo  Docker Desktop is not installed. MORE360 needs it to run its database and server.
  echo  1. Install it from https://www.docker.com/products/docker-desktop/
  echo  2. Restart the computer if it asks you to
  echo  3. Open Docker Desktop once and accept the terms
  echo  4. Open "Start MORE360" again
  goto stop
)

docker info >nul 2>nul
if not errorlevel 1 goto ready
echo  Opening Docker Desktop. This can take a few minutes the first time.
if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
set /a TRIES=0
:waitdocker
ping -n 6 127.0.0.1 >nul
docker info >nul 2>nul
if not errorlevel 1 goto ready
set /a TRIES+=1
if %TRIES% lss 48 goto waitdocker
echo.
echo  Docker Desktop did not start. Open it from the Start menu and read what it says.
echo  When it shows "Engine running", open "Start MORE360" again.
goto stop

:ready
docker compose down >nul 2>nul
set "WEB_PORT="
for %%P in (3000 3001 3002 3003) do call :tryport %%P
if not defined WEB_PORT (
  echo.
  echo  Ports 3000 to 3003 are all used by other programs. Close one of them and try again.
  goto stop
)

echo  Building and starting MORE360. The first time takes several minutes.
docker compose up --build -d
if errorlevel 1 goto failed

set /a TRIES=0
:waitweb
curl -s -o nul -f http://localhost:%WEB_PORT%/login
if not errorlevel 1 goto running
set /a TRIES+=1
if %TRIES% geq 30 goto failed
ping -n 3 127.0.0.1 >nul
goto waitweb

:running
start "" http://localhost:%WEB_PORT%
echo.
echo  MORE360 is running at http://localhost:%WEB_PORT%
echo  Choose a role on the sign-in page. The demonstration password is demo-more360
echo  To stop it, open "Stop MORE360". Your data is kept.
goto stop

:failed
docker compose ps -a > "%LOG%" 2>&1
docker compose logs --no-color --tail 80 >> "%LOG%" 2>&1
echo.
echo  MORE360 did not start. The messages above say why.
echo  More detail is in this file: "%LOG%"

:stop
echo.
pause
exit /b

:tryport
if defined WEB_PORT exit /b
netstat -ano -p TCP | findstr /r /c:":%1 .*LISTENING" >nul
if errorlevel 1 set "WEB_PORT=%1"
exit /b
