$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
& .venv/Scripts/python.exe -m PyInstaller --noconfirm --distpath dist/Cards --onefile --windowed --add-data "assets/fonts;assets/fonts" --name 'AI Process Architect' --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets --exclude-module PySide6.QtPdf --exclude-module pytest app.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }
