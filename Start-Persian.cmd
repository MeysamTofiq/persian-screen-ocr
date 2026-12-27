@echo off
setlocal
cd /d "%~dp0"

:: start_persian.py handles --tesseract-dir, PATH and local installations.
if not exist ".venv\Scripts\python.exe" (
  echo Run: uv sync --extra build --extra pdf --no-dev
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -X utf8 bundle\persian_translations.py
if errorlevel 1 (
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -X utf8 start_persian.py %*
if errorlevel 1 pause
