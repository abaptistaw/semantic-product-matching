param([switch]$Semantic, [ValidateSet("test","calibration","all","challenge","realistic")][string]$Split="realistic", [ValidateRange(0,1000)][int]$Limit=0)
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) { throw "Primero ejecuta INSTALL.ps1." }
if ($Split -eq "realistic") {
    if ($Limit -gt 0) { throw "El desafio realista requiere los 100 casos completos." }
    $options = @("-m","product_matching.realistic","--output","benchmarks/local-v03-realistic")
} else {
    $options = @("-m","product_matching.cli","benchmark","--split",$Split,"--output","benchmarks/local-v03-$Split")
    if ($Limit -gt 0) { $options += @("--limit","$Limit") }
}
if ($Semantic) { $options += "--semantic" }
& $python @options
if ($LASTEXITCODE -ne 0) { throw "Benchmark finalizo con codigo $LASTEXITCODE." }
