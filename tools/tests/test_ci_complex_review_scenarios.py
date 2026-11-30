from pathlib import Path


def test_live_api_ci_runs_complex_review_scenarios_after_rule_golden() -> None:
    workflow = Path(".github/workflows/ci.yml").read_text(encoding="utf-8")

    golden_position = workflow.index("Run golden dataset E2E")
    scenario_position = workflow.index("Run complex review scenarios")
    retry_position = workflow.index("Run task retry E2E")

    assert golden_position < scenario_position < retry_position
    assert (
        "python tools/e2e/run_golden_e2e.py "
        "--manifest datasets/scenarios/expected.json --keep-going"
    ) in workflow
