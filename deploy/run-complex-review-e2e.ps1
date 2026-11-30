param(
    [string]$BackendUrl = "http://127.0.0.1:8080",
    [string]$CadUrl = "http://127.0.0.1:9000",
    [string]$Username = "admin",
    [string]$Password = "admin123",
    [int]$PollSeconds = 90
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
$manifest = Join-Path $root "datasets\scenarios\expected.json"

if (-not (Test-Path $python)) {
    throw "Python venv not found: $python"
}
if (-not (Test-Path $manifest)) {
    throw "Complex review scenario manifest not found: $manifest"
}

& (Join-Path $PSScriptRoot "test-health.ps1") `
    -BackendUrl $BackendUrl `
    -CadUrl $CadUrl `
    -NoFrontend | Out-Host

$scenarioArgs = @(
    (Join-Path $root "tools\e2e\run_golden_e2e.py"),
    "--base-url", $BackendUrl,
    "--manifest", $manifest,
    "--username", $Username,
    "--password", $Password,
    "--poll-seconds", "$PollSeconds",
    "--keep-going"
)

& $python $scenarioArgs
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

Write-Host "ShipCAD complex review scenarios passed."
