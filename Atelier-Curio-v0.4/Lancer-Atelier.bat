@echo off
setlocal
cd /d "%~dp0"
set "ATELIER_PY=%ProgramFiles%\Inkscape\bin\python.exe"
if exist "%ATELIER_PY%" goto launch
where python.exe >nul 2>nul
if errorlevel 1 (
  echo Python introuvable. Installez Python ou Inkscape avec Python.
  pause
  exit /b 1
)
set "ATELIER_PY=python.exe"
:launch
"%ATELIER_PY%" "%~dp0atelier.py"
if errorlevel 1 pause
