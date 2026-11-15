# Build a standalone folder build with PyInstaller.
# Output: dist\PT Editor\PT Editor.exe
# Keep this file ASCII-only: Windows PowerShell 5.1 misreads UTF-8 without BOM.

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$python = ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Missing .venv. Create it first (see README)."
}

& $python -m PyInstaller --noconfirm --clean --windowed --onedir `
    --name "PT Editor" `
    --icon "src/pteditor/resources/icon.ico" `
    --add-data "src/pteditor/ui;pteditor/ui" `
    --add-data "src/pteditor/resources;pteditor/resources" `
    --paths src `
    "tools/run_app.py"

Write-Host "Done: dist\PT Editor\PT Editor.exe"
