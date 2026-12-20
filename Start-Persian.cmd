@echo off
cd /d "%~dp0"

:: Add Tesseract to PATH if found in F: deployment or E: source
if exist "F:\PersianScreenOCR\Tesseract\tesseract.exe" (
  set "PATH=F:\PersianScreenOCR\Tesseract;%PATH%"
  set "TESSDATA_PREFIX=F:\PersianScreenOCR\Tesseract\tessdata"
) else if exist "E:\Pyton\Persian-OCR-App-1.5.0\Tesseract\tesseract.exe" (
  set "PATH=E:\Pyton\Persian-OCR-App-1.5.0\Tesseract;%PATH%"
  set "TESSDATA_PREFIX=E:\Pyton\Persian-OCR-App-1.5.0\Tesseract\tessdata"
)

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
