param(
    [string]$VisionUrl = "",
    [int]$VisionPort = 9100,
    [string]$ModelPath = "",
    [string]$ModelId = "shipcad-yolov8n-phase1",
    [string]$SampleImage = "",
    [double]$Confidence = 0.25,
    [int]$WaitSeconds = 120,
    [switch]$ReuseRunning,
    [switch]$KeepRunning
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
if (-not $ModelPath) {
    $ModelPath = Join-Path $root "models\shipcad-yolov8n-phase1.pt"
}
$ModelPath = (Resolve-Path -LiteralPath $ModelPath).Path
if (-not (Test-Path $ModelPath)) {
    throw "YOLO model file not found: $ModelPath"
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

$runRoot = Join-Path $root ".run\real-yolo-smoke"
New-Item -ItemType Directory -Force -Path $runRoot | Out-Null
$worker = $null
$previousModelPath = $env:YOLO_MODEL_PATH
$previousModelId = $env:YOLO_MODEL_ID

Push-Location $root
try {
    $env:YOLO_MODEL_PATH = $ModelPath
    $env:YOLO_MODEL_ID = $ModelId

    if (-not $ReuseRunning) {
        $worker = Start-Process `
            -FilePath $python `
            -ArgumentList @("-m", "uvicorn", "vision_worker.app.main:app", "--host", "127.0.0.1", "--port", "$VisionPort") `
            -WorkingDirectory $root `
            -RedirectStandardOutput (Join-Path $runRoot "vision-worker.out.log") `
            -RedirectStandardError (Join-Path $runRoot "vision-worker.err.log") `
            -WindowStyle Hidden `
            -PassThru
    }

    Wait-HttpEndpoint -Url "$VisionUrl/health" -TimeoutSeconds $WaitSeconds
    $capabilities = Invoke-RestMethod -Uri "$VisionUrl/capabilities" -TimeoutSec 30
    if (-not $capabilities.modelLoadable) {
        $detail = $capabilities | ConvertTo-Json -Depth 8
        throw "YOLO model is not loadable through /capabilities. YOLO_MODEL_PATH=$ModelPath. Capabilities=$detail"
    }

    $formFile = "file=@$SampleImage;type=image/png"
    $responseText = & curl.exe -sS -X POST -F $formFile "$VisionUrl/detect?confidence=$Confidence"
    if ($LASTEXITCODE -ne 0) {
        throw "curl.exe failed while calling /detect with exit code $LASTEXITCODE"
    }
    $detection = $responseText | ConvertFrom-Json
    if ($null -eq $detection.detections) {
        throw "YOLO /detect did not return a detections array. Response=$responseText"
    }
    $count = @($detection.detections).Count
    Write-Host "Real YOLO smoke passed. modelLoadable=true; modelId=$ModelId; detections=$count; sample=$SampleImage"
} finally {
    $env:YOLO_MODEL_PATH = $previousModelPath
    $env:YOLO_MODEL_ID = $previousModelId
    try {
        if ($worker -and -not $KeepRunning) {
            Stop-Process -Id $worker.Id -Force -ErrorAction SilentlyContinue
        }
    } finally {
        Pop-Location
    }
}
