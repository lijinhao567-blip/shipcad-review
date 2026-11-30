from pathlib import Path


SCRIPT = Path("deploy/run-mvp-acceptance.ps1")


def script_text() -> str:
    return SCRIPT.read_text(encoding="utf-8")


def test_runs_required_acceptance_steps_in_order() -> None:
    script = script_text()
    commands = [
        "run-demo.ps1",
        "run-complex-review-e2e.ps1",
        "run-demo-walkthrough.ps1",
        "run-dxf-viewer-smoke.ps1",
        "run-dxf-issue-focus-smoke.ps1",
        "run-task-retry-e2e.ps1",
        "check_release_readiness.py",
        "check_mvp_acceptance.py",
    ]

    positions = [script.index(command) for command in commands]

    assert positions == sorted(positions)


def test_records_complex_review_scenarios_as_a_named_step() -> None:
    script = script_text()

    assert 'Invoke-AcceptanceStep "Run complex review scenarios"' in script
    assert "run-complex-review-e2e.ps1" in script


def test_propagates_service_and_browser_ports() -> None:
    script = script_text()

    for token in (
        "-BackendPort $BackendPort",
        "-FrontendPort $FrontendPort",
        "-CadPort $CadPort",
        "-VisionPort $VisionPort",
        "-OcrPort $OcrPort",
        "-BrowserDebugPort $ViewerBrowserDebugPort",
        "-BrowserDebugPort $IssueBrowserDebugPort",
    ):
        assert token in script


def test_cleanup_only_applies_to_owned_stack() -> None:
    script = script_text()

    assert "if ($startedStack -and -not $KeepRunning)" in script
    assert "stop-dev.ps1" in script
    assert "-ReuseRunning" in script


def test_writes_json_and_markdown_summaries() -> None:
    script = script_text()

    assert "mvp-acceptance-$timestamp.json" in script
    assert "mvp-acceptance-$timestamp.md" in script
    assert "ConvertTo-Json" in script


def test_local_mvp_preflight_allows_dirty_worktree() -> None:
    script = script_text()

    assert "tools\\checks\\check_release_readiness.py" in script
    assert "--allow-dirty" in script
