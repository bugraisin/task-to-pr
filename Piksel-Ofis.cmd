@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m taskpr.office %*
) else (
  python -m taskpr.office %*
)
if errorlevel 1 pause
