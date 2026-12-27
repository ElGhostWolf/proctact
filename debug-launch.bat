@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Primero ejecuta setup.bat.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m proctact gui
if errorlevel 1 pause
