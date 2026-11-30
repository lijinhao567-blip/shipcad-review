param(
    [int]$OcrPort = 9266,
    [string]$OcrUrl = "",
    [string]$SampleImage = "",
    [int]$WaitSeconds = 120,
    [switch]$ReuseRunning,
    [switch]$KeepRunning
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv-paddleocr2\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "PaddleOCR venv not found: $python. Create it with paddlepaddle==2.6.2 and paddleocr==2.10.0."
}

if (-not $OcrUrl) {
    $OcrUrl = "http://127.0.0.1:$OcrPort"
}

$runRoot = Join-Path $root ".run\paddleocr-smoke"
$tempRoot = "D:\Desktop\ShipCADTools\paddleocr-smoke"
New-Item -ItemType Directory -Force -Path $runRoot | Out-Null
New-Item -ItemType Directory -Force -Path $tempRoot | Out-Null

if (-not $SampleImage) {
    $SampleImage = Join-Path $tempRoot "sample.png"
    $script = @"
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
sample = Path(r"$SampleImage")
sample.parent.mkdir(parents=True, exist_ok=True)
img = Image.new("RGB", (760, 220), "white")
draw = ImageDraw.Draw(img)
font = ImageFont.truetype("arial.ttf", 42)
draw.text((30, 35), "DRAWING NO: A22-001", fill="black", font=font)
draw.text((30, 110), "REV: V1  TBD", fill="black", font=font)
img.save(sample)
"@
    $script | & $python -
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

$worker = $null
$previousEngine = $env:OCR_ENGINE
$previousLang = $env:PADDLEOCR_LANG
$previousTemp = $env:TEMP
$previousTmp = $env:TMP

Push-Location $root
try {
    $env:OCR_ENGINE = "paddleocr"
    $env:PADDLEOCR_LANG = "ch"
    $env:TEMP = $tempRoot
    $env:TMP = $tempRoot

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
    $capabilities = Invoke-RestMethod -Uri "$OcrUrl/capabilities" -TimeoutSec 30
    if ($capabilities.defaultEngine -ne "paddleocr") {
        $detail = $capabilities | ConvertTo-Json -Depth 8
        throw "OCR Worker did not select PaddleOCR as the default engine. Capabilities=$detail"
    }

    $responseText = & curl.exe -sS -X POST -F "file=@$SampleImage;type=image/png" "$OcrUrl/ocr?confidence=0.5"
    if ($LASTEXITCODE -ne 0) {
        throw "curl.exe failed while calling /ocr with exit code $LASTEXITCODE"
    }
    $ocr = $responseText | ConvertFrom-Json
    if ($ocr.engine -ne "paddleocr") {
        throw "OCR response did not use PaddleOCR. Response=$responseText"
    }
    $count = @($ocr.regions).Count
    if ($count -lt 1) {
        throw "PaddleOCR did not return any text regions. Response=$responseText"
    }
    Write-Host "PaddleOCR smoke passed. engine=paddleocr; regions=$count; sample=$SampleImage"
} finally {
    $env:OCR_ENGINE = $previousEngine
    $env:PADDLEOCR_LANG = $previousLang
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
