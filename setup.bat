@echo off
setlocal
cd /d "%~dp0"
echo ProcTact 0.7 alpha - solo instala dependencias en .venv local.
echo Requiere Python 3.11 o posterior y conexion a PyPI.
if exist ".venv\Scripts\python.exe" goto install
py -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" >nul 2>&1
if not errorlevel 1 (
  py -m venv .venv
  if errorlevel 1 goto error
  goto install
)
python -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" >nul 2>&1
if not errorlevel 1 (
  python -m venv .venv
  if errorlevel 1 goto error
  goto install
)
echo No se encontro Python 3.11+ con py ni python. Instala desde python.org.
pause
exit /b 1
:install
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto error
.venv\Scripts\python.exe -m unittest discover -s tests -v
if errorlevel 1 goto error
echo Listo. Abre launch.bat para iniciar ProcTact.
pause
exit /b 0
:error
echo No se completo la configuracion. Revisa el mensaje de error.
pause
exit /b 1
