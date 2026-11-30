param(
    [string]$BackendUrl = "http://127.0.0.1:8080",
    [string]$Username = "admin",
    [string]$Password = "admin123",
    [int]$VisionPort = 9100,
    [int]$OcrPort = 9200,
    [int]$PollSeconds = 180,
    [string]$DxfPath = "",
    [switch]$NoMockWorkers
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Python venv not found: $python"
}

$args = @(
    (Join-Path $root "tools\e2e\run_multimodal_evidence_e2e.py"),
    "--base-url", $BackendUrl,
    "--username", $Username,
    "--password", $Password,
    "--vision-port", "$VisionPort",
    "--ocr-port", "$OcrPort",
    "--poll-seconds", "$PollSeconds"
)
if ($DxfPath) {
    $args += @("--dxf", (Resolve-Path -LiteralPath $DxfPath).Path)
}
if ($NoMockWorkers) {
    $args += "--no-mock-workers"
}

Push-Location $root
try {
    & $python $args
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
    Write-Host "Multimodal demo smoke passed."
} finally {
    Pop-Location
}
