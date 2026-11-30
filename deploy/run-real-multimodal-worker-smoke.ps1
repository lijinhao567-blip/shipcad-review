param(
    [string]$BackendUrl = "http://127.0.0.1:8080",
    [string]$Username = "admin",
    [string]$Password = "admin123",
    [string]$VisionUrl = "",
    [string]$OcrUrl = "",
    [int]$VisionPort = 9100,
    [int]$OcrPort = 9200,
    [ValidateSet("tesseract", "paddleocr")]
    [string]$OcrEngine = "tesseract",
    [int]$PollSeconds = 180,
    [string]$DxfPath = "",
    [switch]$SkipWorkerCapabilityChecks,
    [switch]$RequireOcrEvidence
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Python venv not found: $python"
}

if (-not $VisionUrl) {
    $VisionUrl = "http://127.0.0.1:$VisionPort"
}
if (-not $OcrUrl) {
    $OcrUrl = "http://127.0.0.1:$OcrPort"
}
if (-not $DxfPath) {
    $DxfPath = Join-Path $root "datasets\rules\cases\symbol_wrong_layer.dxf"
}
$DxfPath = (Resolve-Path -LiteralPath $DxfPath).Path

Push-Location $root
try {
    if (-not $SkipWorkerCapabilityChecks) {
        & (Join-Path $PSScriptRoot "run-real-yolo-smoke.ps1") `
            -VisionUrl $VisionUrl `
            -VisionPort $VisionPort `
            -ReuseRunning `
            -WaitSeconds 90
        if ($LASTEXITCODE -ne 0) {
            exit $LASTEXITCODE
        }

        if ($OcrEngine -eq "paddleocr") {
            & (Join-Path $PSScriptRoot "run-paddleocr-smoke.ps1") `
                -OcrUrl $OcrUrl `
                -OcrPort $OcrPort `
                -ReuseRunning `
                -WaitSeconds 90
        } else {
            & (Join-Path $PSScriptRoot "run-real-ocr-smoke.ps1") `
                -OcrUrl $OcrUrl `
                -OcrPort $OcrPort `
                -ReuseRunning `
                -WaitSeconds 90
        }
        if ($LASTEXITCODE -ne 0) {
            exit $LASTEXITCODE
        }
    }

    $args = @(
        (Join-Path $root "tools\e2e\run_real_multimodal_worker_e2e.py"),
        "--base-url", $BackendUrl,
        "--username", $Username,
        "--password", $Password,
        "--poll-seconds", "$PollSeconds",
        "--dxf", $DxfPath,
        "--require-yolo-evidence",
        "--require-ocr-step"
    )
    if ($RequireOcrEvidence) {
        $args += "--require-ocr-evidence"
    }

    & $python $args
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
    Write-Host "Real multimodal worker smoke passed."
} finally {
    Pop-Location
}
