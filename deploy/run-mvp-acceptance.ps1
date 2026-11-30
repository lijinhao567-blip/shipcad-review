param(
    [int]$BackendPort = 8080,
    [int]$FrontendPort = 5173,
    [int]$CadPort = 9000,
    [int]$VisionPort = 9110,
    [int]$OcrPort = 9220,
    [int]$ViewerBrowserDebugPort = 9345,
    [int]$IssueBrowserDebugPort = 9346,
    [int]$WaitSeconds = 240,
    [string]$Username = "admin",
    [string]$Password = "admin123",
    [string]$BrowserPath = "",
    [switch]$ReuseRunning,
    [switch]$KeepRunning,
    [switch]$Headed
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
$runRoot = Join-Path $root ".run"
$summaryDir = Join-Path $runRoot "mvp-acceptance"
$statePath = Join-Path $runRoot "dev-processes.json"
$backendUrl = "http://127.0.0.1:$BackendPort"
$frontendUrl = "http://127.0.0.1:$FrontendPort"
$cadUrl = "http://127.0.0.1:$CadPort"
$startedAt = Get-Date
$startedStack = $false
$runError = $null
$script:stepResults = @()

function Get-SafeErrorMessage([System.Management.Automation.ErrorRecord]$ErrorRecord) {
    $message = $ErrorRecord.Exception.Message -replace "[\r\n]+", " "
    if ($message.Length -gt 500) {
        return $message.Substring(0, 500)
    }
    return $message
}

function Invoke-AcceptanceStep(
    [string]$Name,
    [string]$Command,
    [scriptblock]$Action
) {
    $result = [pscustomobject][ordered]@{
        name = $Name
        status = "RUNNING"
        command = $Command
        startedAt = (Get-Date).ToString("o")
        durationMs = 0
        error = ""
    }
    $script:stepResults += $result
    $stopwatch = [System.Diagnostics.Stopwatch]::StartNew()
    Write-Host ""
    Write-Host "=== $Name ==="
    try {
        $global:LASTEXITCODE = 0
        & $Action
        if ($LASTEXITCODE -ne 0) {
            throw "$Name failed with exit code $LASTEXITCODE"
        }
        $result.status = "PASS"
    } catch {
        $result.status = "FAIL"
        $result.error = Get-SafeErrorMessage $_
        throw
    } finally {
        $stopwatch.Stop()
        $result.durationMs = $stopwatch.ElapsedMilliseconds
    }
}

function Get-LatestArtifact([string]$Pattern) {
    $candidate = Get-ChildItem -Path $Pattern -File -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1
    if ($candidate) {
        return $candidate.FullName
    }
    return $null
}

function ConvertTo-MarkdownCell([object]$Value) {
    if ($null -eq $Value) {
        return ""
    }
    return ([string]$Value) -replace "\|", "\|" -replace "[\r\n]+", " "
}

if (-not (Test-Path $python)) {
    throw "Python venv not found: $python"
}

New-Item -ItemType Directory -Force -Path $summaryDir | Out-Null

try {
    if (-not $ReuseRunning) {
        try {
            Invoke-AcceptanceStep "Start local MVP stack" `
                ".\deploy\start-dev.ps1" {
                    & (Join-Path $PSScriptRoot "start-dev.ps1") `
                        -BackendPort $BackendPort `
                        -FrontendPort $FrontendPort `
                        -CadPort $CadPort `
                        -VisionPort $VisionPort `
                        -OcrPort $OcrPort `
                        -WaitSeconds $WaitSeconds | Out-Host
                }
            $startedStack = $true
        } catch {
            if (Test-Path $statePath) {
                $startedStack = $true
            }
            throw
        }
    } else {
        Invoke-AcceptanceStep "Check reused MVP stack" `
            ".\deploy\test-health.ps1" {
                & (Join-Path $PSScriptRoot "test-health.ps1") `
                    -BackendUrl $backendUrl `
                    -FrontendUrl $frontendUrl `
                    -CadUrl $cadUrl | Out-Host
            }
    }

    Invoke-AcceptanceStep "Run rule golden E2E" `
        ".\deploy\run-demo.ps1" {
            & (Join-Path $PSScriptRoot "run-demo.ps1") `
                -BackendUrl $backendUrl `
                -CadUrl $cadUrl `
                -Username $Username `
                -Password $Password `
                -VisionPort $VisionPort `
                -OcrPort $OcrPort | Out-Host
        }

    Invoke-AcceptanceStep "Run complex review scenarios" `
        ".\deploy\run-complex-review-e2e.ps1" {
            & (Join-Path $PSScriptRoot "run-complex-review-e2e.ps1") `
                -BackendUrl $backendUrl `
                -CadUrl $cadUrl `
                -Username $Username `
                -Password $Password `
                -PollSeconds 120 | Out-Host
        }

    Invoke-AcceptanceStep "Run dataset factory version pair" `
        ".\deploy\run-dataset-factory-e2e.ps1" {
            & (Join-Path $PSScriptRoot "run-dataset-factory-e2e.ps1") `
                -BackendUrl $backendUrl `
                -CadUrl $cadUrl `
                -Username $Username `
                -Password $Password `
                -PollSeconds 120 | Out-Host
        }

    Invoke-AcceptanceStep "Run complete business walkthrough" `
        ".\deploy\run-demo-walkthrough.ps1" {
            & (Join-Path $PSScriptRoot "run-demo-walkthrough.ps1") `
                -BackendUrl $backendUrl `
                -CadUrl $cadUrl `
                -Username $Username `
                -Password $Password | Out-Host
        }

    Invoke-AcceptanceStep "Run official DXF viewer smoke" `
        ".\deploy\run-dxf-viewer-smoke.ps1 -ReuseRunning" {
            & (Join-Path $PSScriptRoot "run-dxf-viewer-smoke.ps1") `
                -BackendUrl $backendUrl `
                -FrontendUrl $frontendUrl `
                -BackendPort $BackendPort `
                -FrontendPort $FrontendPort `
                -CadPort $CadPort `
                -BrowserDebugPort $ViewerBrowserDebugPort `
                -WaitSeconds $WaitSeconds `
                -BrowserPath $BrowserPath `
                -ReuseRunning `
                -Headed:$Headed | Out-Host
        }

    Invoke-AcceptanceStep "Run issue focus smoke" `
        ".\deploy\run-dxf-issue-focus-smoke.ps1 -ReuseRunning" {
            & (Join-Path $PSScriptRoot "run-dxf-issue-focus-smoke.ps1") `
                -BackendUrl $backendUrl `
                -FrontendUrl $frontendUrl `
                -BackendPort $BackendPort `
                -FrontendPort $FrontendPort `
                -CadPort $CadPort `
                -BrowserDebugPort $IssueBrowserDebugPort `
                -WaitSeconds $WaitSeconds `
                -BrowserPath $BrowserPath `
                -ReuseRunning `
                -Headed:$Headed | Out-Host
        }

    Invoke-AcceptanceStep "Run failed-task retry E2E" `
        ".\deploy\run-task-retry-e2e.ps1" {
            & (Join-Path $PSScriptRoot "run-task-retry-e2e.ps1") `
                -BackendUrl $backendUrl `
                -CadUrl $cadUrl `
                -Username $Username `
                -Password $Password `
                -PollSeconds 60 | Out-Host
        }

    Invoke-AcceptanceStep "Run release preflight" `
        ".\.venv\Scripts\python.exe tools\checks\check_release_readiness.py --allow-dirty" {
            & $python (Join-Path $root "tools\checks\check_release_readiness.py") --allow-dirty | Out-Host
        }

    Invoke-AcceptanceStep "Check MVP acceptance artifacts" `
        ".\.venv\Scripts\python.exe tools\checks\check_mvp_acceptance.py" {
            & $python (Join-Path $root "tools\checks\check_mvp_acceptance.py") --repo $root | Out-Host
        }
} catch {
    $runError = $_
} finally {
    if ($startedStack -and -not $KeepRunning) {
        try {
            & (Join-Path $PSScriptRoot "stop-dev.ps1") | Out-Host
        } catch {
            if (-not $runError) {
                $runError = $_
            }
            Write-Warning "Failed to stop the local MVP stack: $(Get-SafeErrorMessage $_)"
        }
    }

    $finishedAt = Get-Date
    $timestamp = $startedAt.ToString("yyyyMMdd-HHmmss")
    $jsonPath = Join-Path $summaryDir "mvp-acceptance-$timestamp.json"
    $markdownPath = Join-Path $summaryDir "mvp-acceptance-$timestamp.md"
    $artifacts = @(
        Get-LatestArtifact (Join-Path $runRoot "demo-walkthrough-*.md")
        Get-LatestArtifact (Join-Path $runRoot "dataset-factory-e2e\*.md")
        Get-LatestArtifact (Join-Path $runRoot "dataset-factory-e2e\*.json")
        Get-LatestArtifact (Join-Path $runRoot "dxf-viewer-webgl-smoke.json")
        Get-LatestArtifact (Join-Path $runRoot "dxf-viewer-webgl-smoke.png")
        Get-LatestArtifact (Join-Path $runRoot "dxf-viewer-issue-focus-smoke.json")
        Get-LatestArtifact (Join-Path $runRoot "dxf-viewer-issue-focus-smoke.png")
        Get-LatestArtifact (Join-Path $runRoot "task-retry-e2e\*.md")
        Get-LatestArtifact (Join-Path $runRoot "release-preflight.json")
    ) | Where-Object { $_ }
    $status = if ($runError) { "FAIL" } else { "PASS" }
    $summary = [pscustomobject][ordered]@{
        status = $status
        startedAt = $startedAt.ToString("o")
        finishedAt = $finishedAt.ToString("o")
        durationMs = [long]($finishedAt - $startedAt).TotalMilliseconds
        reusedRunningStack = [bool]$ReuseRunning
        keptRunningStack = [bool]($startedStack -and $KeepRunning)
        error = if ($runError) { Get-SafeErrorMessage $runError } else { "" }
        steps = $script:stepResults
        artifacts = @($artifacts)
    }
    $summary | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 -Path $jsonPath

    $markdown = @(
        "# ShipCAD MVP Acceptance"
        ""
        "- Status: **$status**"
        "- Started: $($summary.startedAt)"
        "- Finished: $($summary.finishedAt)"
        "- Duration: $([math]::Round($summary.durationMs / 1000, 2)) seconds"
        "- Reused running stack: $($summary.reusedRunningStack)"
        "- Kept running stack: $($summary.keptRunningStack)"
        ""
        "## Steps"
        ""
        "| Step | Status | Duration (ms) | Command | Error |"
        "| --- | --- | ---: | --- | --- |"
    )
    foreach ($step in $script:stepResults) {
        $markdown += "| $(ConvertTo-MarkdownCell $step.name) | $($step.status) | $($step.durationMs) | ``$(ConvertTo-MarkdownCell $step.command)`` | $(ConvertTo-MarkdownCell $step.error) |"
    }
    $markdown += @(
        ""
        "## Artifacts"
        ""
    )
    if ($artifacts.Count -eq 0) {
        $markdown += "- None"
    } else {
        foreach ($artifact in $artifacts) {
            $markdown += "- ``$artifact``"
        }
    }
    if ($runError) {
        $markdown += @(
            ""
            "## Failure"
            ""
            "$(Get-SafeErrorMessage $runError)"
        )
    }
    $markdown | Set-Content -Encoding UTF8 -Path $markdownPath

    Write-Host ""
    Write-Host "MVP acceptance status: $status"
    Write-Host "JSON summary: $jsonPath"
    Write-Host "Markdown summary: $markdownPath"
}

if ($runError) {
    Write-Error (Get-SafeErrorMessage $runError)
    exit 1
}
