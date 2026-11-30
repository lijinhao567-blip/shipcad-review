from pathlib import Path


SCRIPT = Path("deploy/run-complex-review-e2e.ps1")


def test_runs_complex_scenarios_through_live_golden_runner() -> None:
    script = SCRIPT.read_text(encoding="utf-8")

    assert "test-health.ps1" in script
    assert "-NoFrontend" in script
    assert "tools\\e2e\\run_golden_e2e.py" in script
    assert "datasets\\scenarios\\expected.json" in script
    assert '"--manifest", $manifest' in script
    assert '"--keep-going"' in script
    assert '"--poll-seconds", "$PollSeconds"' in script
    assert '"--base-url", $BackendUrl' in script
    assert '"--username", $Username' in script
    assert '"--password", $Password' in script
