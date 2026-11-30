param(
    [int]$OcrPort = 9288,
    [string]$OcrUrl = "",
    [double]$MinScore = 0.70,
    [int]$WaitSeconds = 120,
    [switch]$ReuseRunning,
    [switch]$KeepRunning
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv-paddleocr2\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "PaddleOCR venv not found: $python"
}

if (-not $OcrUrl) {
    $OcrUrl = "http://127.0.0.1:$OcrPort"
}

$runRoot = Join-Path $root ".run\ocr-quality"
$ocrTemp = Join-Path $runRoot "temp"
New-Item -ItemType Directory -Force -Path $runRoot | Out-Null
New-Item -ItemType Directory -Force -Path $ocrTemp | Out-Null

function Wait-HttpEndpoint {
    param([string]$Url, [int]$TimeoutSeconds)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    do {
        try {
            Invoke-RestMethod -Uri $Url -TimeoutSec 3 | Out-Null
            return
        } catch {
            Start-Sleep -Milliseconds 500
        }
    } while ((Get-Date) -lt $deadline)
    throw "Timed out waiting for $Url"
}

$worker = $null
$previousEngine = $env:OCR_ENGINE
$previousLang = $env:PADDLEOCR_LANG
$previousProfiles = $env:OCR_PREPROCESS_PROFILES
$previousRegions = $env:OCR_REGION_PROFILES
$previousTemp = $env:TEMP
$previousTmp = $env:TMP

Push-Location $root
try {
    $env:OCR_ENGINE = "paddleocr"
    $env:PADDLEOCR_LANG = "ch"
    $env:OCR_PREPROCESS_PROFILES = "original,scale2_gray,scale3_binary,scale3_sharpen"
    $env:OCR_REGION_PROFILES = "full,bottom_right,bottom_band,right_band"
    $env:TEMP = $ocrTemp
    $env:TMP = $ocrTemp

    if (-not $ReuseRunning) {
        $worker = Start-Process `
            -FilePath $python `
            -ArgumentList @("-m", "uvicorn", "ocr_worker.app.main:app", "--host", "127.0.0.1", "--port", "$OcrPort") `
            -WorkingDirectory $root `
            -RedirectStandardOutput (Join-Path $runRoot "ocr-worker.out.log") `
            -RedirectStandardError (Join-Path $runRoot "ocr-worker.err.log") `
            -WindowStyle Hidden `
            -PassThru
    }

    Wait-HttpEndpoint -Url "$OcrUrl/health" -TimeoutSeconds $WaitSeconds
    & $python (Join-Path $root "tools\e2e\run_ocr_quality_e2e.py") `
        --ocr-url $OcrUrl `
        --min-score $MinScore `
        --output-dir $runRoot
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
} finally {
    $env:OCR_ENGINE = $previousEngine
    $env:PADDLEOCR_LANG = $previousLang
    $env:OCR_PREPROCESS_PROFILES = $previousProfiles
    $env:OCR_REGION_PROFILES = $previousRegions
    $env:TEMP = $previousTemp
    $env:TMP = $previousTmp
    try {
        if ($worker -and -not $KeepRunning) {
            Stop-Process -Id $worker.Id -Force -ErrorAction SilentlyContinue
        }
    } finally {
        Pop-Location
    }
}
