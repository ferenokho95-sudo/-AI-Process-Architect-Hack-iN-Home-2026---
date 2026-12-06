@echo off
cd /d "%~dp0"
if exist "dist\Cards\AI Process Architect.exe" (
    start "" "dist\Cards\AI Process Architect.exe"
    exit /b
)
if not exist ".venv\Scripts\python.exe" (
    echo Please follow README.md to install Python dependencies.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" app.py
if errorlevel 1 pause
