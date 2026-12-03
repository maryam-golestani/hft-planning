@echo off
cd /d "%~dp0"
rem openseespy on Windows needs Python 3.12; use it if present (installer path, NuGet zip path, or py launcher)
set "PY312=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PY312%" set "PY312=%LOCALAPPDATA%\py312\tools\python.exe"
if exist "%PY312%" (
  "%PY312%" serve.py
  goto end
)
py -3.12 -c "import sys" 1>NUL 2>NUL
if %errorlevel%==0 (
  py -3.12 serve.py
) else (
  python serve.py
)
:end
pause
