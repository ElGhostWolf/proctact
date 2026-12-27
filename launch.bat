@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo Primero ejecuta setup.bat.
  pause
  exit /b 1
)
start "ProcTact" ".venv\Scripts\pythonw.exe" -m proctact gui
exit /b 0
