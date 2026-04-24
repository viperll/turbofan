@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
powershell -ExecutionPolicy Bypass -File "%SCRIPT_DIR%start_qwen_web.ps1" %*
if errorlevel 1 (
  echo.
  echo Startup failed.
  pause
)
