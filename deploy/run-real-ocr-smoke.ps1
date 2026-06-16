param(
    [string]$OcrUrl = "",
    [int]$OcrPort = 9200,
    [string]$TesseractCmd = "",
    [string]$OcrLang = "",
    [string]$SampleImage = "",
    [double]$Confidence = 0.5,
    [int]$WaitSeconds = 60,
    [switch]$ReuseRunning,
    [switch]$KeepRunning
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Python venv not found: $python"
}

if (-not $OcrUrl) {
    $OcrUrl = "http://127.0.0.1:$OcrPort"
}
if (-not $TesseractCmd) {
    $TesseractCmd = $env:TESSERACT_CMD
}
if (-not $TesseractCmd) {
    $TesseractCmd = [Environment]::GetEnvironmentVariable("TESSERACT_CMD", "User")
}
if (-not $OcrLang) {
    $OcrLang = if ($env:OCR_LANG) { $env:OCR_LANG } else { [Environment]::GetEnvironmentVariable("OCR_LANG", "User") }
}
if (-not $OcrLang) {
    $OcrLang = "eng+chi_sim"
}
if (-not $SampleImage) {
    $candidate = Join-Path $root "datasets\vision\previews\vision-source-0001-full-v00.png"
    if (Test-Path $candidate) {
        $SampleImage = $candidate
    } else {
        $SampleImage = Get-ChildItem -LiteralPath (Join-Path $root "datasets\vision\previews") -Filter "*.png" |
            Sort-Object Name |
            Select-Object -First 1 -ExpandProperty FullName
    }
}
$SampleImage = (Resolve-Path -LiteralPath $SampleImage).Path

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

$runRoot = Join-Path $root ".run\real-ocr-smoke"
$ocrTemp = Join-Path $root ".run\ocr-temp"
New-Item -ItemType Directory -Force -Path $runRoot | Out-Null
New-Item -ItemType Directory -Force -Path $ocrTemp | Out-Null
$worker = $null
$previousTesseract = $env:TESSERACT_CMD
$previousOcrLang = $env:OCR_LANG
$previousTemp = $env:TEMP
$previousTmp = $env:TMP

Push-Location $root
try {
    if ($TesseractCmd) {
        $env:TESSERACT_CMD = $TesseractCmd
    }
    $env:OCR_LANG = $OcrLang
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
    $capabilities = Invoke-RestMethod -Uri "$OcrUrl/capabilities" -TimeoutSec 10
    if (-not $capabilities.commandAvailable) {
        $configuredCommand = if ($capabilities.command) { $capabilities.command } else { "tesseract" }
        throw "Tesseract is not available to OCR Worker. Install Tesseract under a D: tools directory or set TESSERACT_CMD to its executable path, then rerun. Current command=$configuredCommand; OCR_LANG=$OcrLang"
    }

    $formFile = "file=@$SampleImage;type=image/png"
    $responseText = & curl.exe -sS -X POST -F $formFile "$OcrUrl/ocr?confidence=$Confidence"
    if ($LASTEXITCODE -ne 0) {
        throw "curl.exe failed while calling /ocr with exit code $LASTEXITCODE"
    }
    $ocr = $responseText | ConvertFrom-Json
    if ($null -eq $ocr.regions) {
        throw "OCR /ocr did not return a regions array. Response=$responseText"
    }
    $count = @($ocr.regions).Count
    Write-Host "Real OCR smoke passed. commandAvailable=true; language=$OcrLang; regions=$count; sample=$SampleImage"
} finally {
    $env:TESSERACT_CMD = $previousTesseract
    $env:OCR_LANG = $previousOcrLang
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
