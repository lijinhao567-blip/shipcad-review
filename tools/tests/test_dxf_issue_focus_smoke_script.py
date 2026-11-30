from pathlib import Path


SCRIPT = Path("tools/e2e/run_dxf_viewer_issue_focus_smoke.mjs")


def test_selects_created_review_task_before_preview_version() -> None:
    script = SCRIPT.read_text(encoding="utf-8")

    task_selection = script.index("await selectReviewTask(cdp, taskId, args.timeoutMs)")
    version_selection = script.index("await selectPreviewVersion(cdp, versionId, args.timeoutMs)")

    assert task_selection < version_selection
    assert "async function selectReviewTask(cdp, taskId, timeoutMs)" in script
    assert "created.task.id" in script
