@echo off
setlocal
cd /d "%~dp0"
echo ProcTact - compilacion portable de Windows
if not exist ".venv\Scripts\python.exe" (
  echo Primero ejecuta setup.bat.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m pip install -r build-requirements.txt
if errorlevel 1 goto error
.venv\Scripts\python.exe -m unittest discover -s tests -v
if errorlevel 1 goto error
.venv\Scripts\python.exe -m PyInstaller --noconfirm --onedir --windowed --name ProcTact --icon assets\ProcTact.ico --hidden-import pystray._win32 portable_entry.py
if errorlevel 1 goto error
if not exist "dist\ProcTact\ProcTact.exe" goto error
if exist "dist\smoke.json" del "dist\smoke.json"
start "" /wait "%~dp0dist\ProcTact\ProcTact.exe" --smoke-check "%~dp0dist\smoke.json"
if errorlevel 1 goto error
if not exist "dist\smoke.json" goto error
type dist\smoke.json
.venv\Scripts\python.exe -c "import json; r=json.load(open('dist/smoke.json')); assert r['frozen'] and r['platform']=='nt' and r['language_switch'] and r['executable_icon']"
if errorlevel 1 goto error
echo Listo: dist\ProcTact\ProcTact.exe
echo Conserva toda la carpeta dist\ProcTact. Ya no necesita Python instalado.
start "" explorer.exe "%~dp0dist\ProcTact"
pause
exit /b 0
:error
echo No se pudo compilar; conserva la salida de abajo para diagnosticar.
pause
exit /b 1
