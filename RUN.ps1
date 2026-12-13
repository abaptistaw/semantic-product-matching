$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) { throw "Primero ejecuta INSTALL.ps1." }
& $python -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
if ($LASTEXITCODE -ne 0) { throw "Streamlit finalizo con codigo $LASTEXITCODE." }
