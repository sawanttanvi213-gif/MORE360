@echo off
rem Opens the MORE360 preview at a local address. Nothing is installed.
title MORE360 preview
if not exist "%~dp0app\serve.ps1" (
  echo.
  echo  The MORE360 files were not found next to this one.
  echo  Close this window, right-click the ZIP and choose "Extract All".
  echo  Then open this file again from the extracted folder.
  echo.
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0app\serve.ps1"
echo.
pause
