$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$taskPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) {
    throw 'Сначала создайте .venv и установите зависимости по README.md'
}
& $taskPython -m streamlit run app.py --browser.gatherUsageStats false
