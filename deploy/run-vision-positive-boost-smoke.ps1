param(
    [string]$Python = ".\.venv\Scripts\python.exe",
    [string]$Output = ".run\vision-positive-boost",
    [int]$MinimumObservationsPerClass = 120
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $RepoRoot

if (-not (Test-Path -LiteralPath $Python)) {
    throw "Python executable not found: $Python"
}

& $Python tools\datasets\generate_vision_dataset.py `
    --config datasets\vision\positive_boost_generation.json `
    --output $Output `
    --minimum-observations-per-class $MinimumObservationsPerClass `
    --clean

& $Python tools\datasets\validate_vision_dataset.py `
    --root $Output `
    --require-samples `
    --minimum-observations-per-class $MinimumObservationsPerClass

$statsPath = Join-Path $Output "statistics.json"
$stats = Get-Content -LiteralPath $statsPath -Raw | ConvertFrom-Json
$observations = $stats.renderedObservationsByClass
Write-Host "Vision positive boost smoke PASS"
Write-Host ("welding_symbol={0} section_marker={1} title_block={2} revision_block={3}" -f `
    $observations.welding_symbol, `
    $observations.section_marker, `
    $observations.title_block, `
    $observations.revision_block)
