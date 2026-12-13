$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
function Check-Exit {
    if ($LASTEXITCODE -ne 0) { throw "El comando finalizo con codigo $LASTEXITCODE." }
}
Write-Host "=== Semantic Product Matching: instalacion local ==="
py -3.13 --version
Check-Exit
if (-not (Test-Path -LiteralPath ".venv\Scripts\python.exe")) {
    py -3.13 -m venv .venv
    Check-Exit
}
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $python -c "import sys; assert sys.version_info[:2] == (3, 13), 'Se requiere Python 3.13'"
Check-Exit
& $python -m pip install -e ".[demo]"
Check-Exit
& $python -m pip check
Check-Exit
& $python -m unittest discover -s tests -v
Check-Exit
& $python -m pip freeze | Set-Content -LiteralPath "requirements-local.txt" -Encoding UTF8
Write-Host "Instalacion y pruebas completadas. Ejecuta RUN.ps1."
