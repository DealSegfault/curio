@echo off
setlocal
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
set "ATELIER_PY=%ProgramFiles%\Inkscape\bin\python.exe"
if not exist "%ATELIER_PY%" (
echo Installez Inkscape avec Python et ses extensions.
pause
exit /b 1
)
"%ATELIER_PY%" "%~dp0atelier.py" %*
exit /b %errorlevel%
