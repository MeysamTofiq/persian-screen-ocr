@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run: uv sync --extra build --no-dev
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
