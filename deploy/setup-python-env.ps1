param(
    [ValidateSet("cpu", "cuda128")]
    [string]$Profile = "cuda128",
    [string]$PythonLauncher = "py",
    [string[]]$PythonLauncherArgs = @("-3.13"),
    [switch]$Recreate
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$venvRoot = Join-Path $projectRoot ".venv"
$tempRoot = Join-Path $projectRoot ".run\python-temp"
$pipCache = Join-Path $projectRoot ".tools\pip-cache"
$expectedVenv = [System.IO.Path]::GetFullPath($venvRoot)

New-Item -ItemType Directory -Force -Path $tempRoot, $pipCache | Out-Null
$env:TEMP = $tempRoot
$env:TMP = $tempRoot
$env:PIP_CACHE_DIR = $pipCache

if ($Recreate -and (Test-Path -LiteralPath $venvRoot)) {
    $resolvedVenv = [System.IO.Path]::GetFullPath(
        (Resolve-Path -LiteralPath $venvRoot).Path
    )
    if ($resolvedVenv -ne $expectedVenv) {
        throw "Refusing to remove an unexpected virtual environment path: $resolvedVenv"
    }
    Remove-Item -LiteralPath $resolvedVenv -Recurse -Force
}

if (-not (Test-Path -LiteralPath $venvRoot)) {
    & $PythonLauncher @PythonLauncherArgs -m venv $venvRoot
    if ($LASTEXITCODE -ne 0) {
        throw "Python 3.13 virtual environment creation failed."
    }
}

$python = Join-Path $venvRoot "Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "Virtual environment Python was not created: $python"
}

& $python -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) {
    throw "pip upgrade failed."
}

& $python -m pip install `
    -r (Join-Path $projectRoot "cad_worker\requirements.txt") `
    -r (Join-Path $projectRoot "vision_worker\requirements.txt") `
    -r (Join-Path $projectRoot "ocr_worker\requirements.txt")
if ($LASTEXITCODE -ne 0) {
    throw "Python worker dependency installation failed."
}

if ($Profile -eq "cuda128") {
    & $python -m pip install `
        --force-reinstall `
        --no-deps `
        --index-url https://download.pytorch.org/whl/cu128 `
        torch==2.11.0+cu128 `
        torchvision==0.26.0+cu128
    if ($LASTEXITCODE -ne 0) {
        throw "PyTorch CUDA 12.8 wheel installation failed."
    }
}

& $python (Join-Path $projectRoot "tools\checks\check_python_requirements.py")
if ($LASTEXITCODE -ne 0) {
    throw "Pinned requirement validation failed."
}

& $python (Join-Path $projectRoot "tools\environment\verify_python_environment.py") `
    --profile $Profile
if ($LASTEXITCODE -ne 0) {
    throw "Python environment verification failed."
}

& $python (Join-Path $projectRoot "tools\environment\record_python_environment_downloads.py") `
    --project-root $projectRoot `
    --profile $Profile `
    --log-path "D:\Desktop\codex下载清单.md"
if ($LASTEXITCODE -ne 0) {
    throw "Python environment download log recording failed."
}
