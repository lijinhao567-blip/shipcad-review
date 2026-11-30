from __future__ import annotations

import json
from pathlib import Path

from tools.checks.check_mvp_acceptance import check_acceptance


def write_valid_artifacts(root: Path) -> None:
    run_dir = root / ".run"
    run_dir.mkdir()
    (run_dir / "release-preflight.json").write_text(
        json.dumps(
            {
                "ready": True,
                "checks": [
                    {"name": "clean worktree", "status": "PASS", "detail": "worktree is clean"},
                    {"name": "default branch candidate", "status": "WARN", "detail": "feature-branch"},
                ],
            }
        ),
        encoding="utf-8",
    )
    (run_dir / "demo-walkthrough-20260611-143257.md").write_text(
        "# ShipCAD Demo Walkthrough\n\n"
        "## Acceptance Checks\n\n"
        "| Check | Result |\n"
        "| --- | --- |\n"
        "| review task finished | PASS |\n",
        encoding="utf-8",
    )
    (run_dir / "dxf-viewer-webgl-smoke.png").write_bytes(b"png")
    (run_dir / "dxf-viewer-webgl-smoke.json").write_text(
        json.dumps(
            {
                "ok": True,
                "assertions": {
                    "authenticatedUpload": True,
                    "cadWorkerParse": True,
                    "frontendBlobLoad": True,
                    "officialPreviewLoaded": True,
                    "webglCanvasNonBlank": True,
                },
                "artifacts": {"screenshot": str(run_dir / "dxf-viewer-webgl-smoke.png")},
            }
        ),
        encoding="utf-8",
    )
    (run_dir / "dxf-viewer-issue-focus-smoke.png").write_bytes(b"png")
    (run_dir / "dxf-viewer-issue-focus-smoke.json").write_text(
        json.dumps(
            {
                "ok": True,
                "assertions": {
                    "authenticatedUpload": True,
                    "reviewTaskFinished": True,
                    "issueProduced": True,
                    "exactIssueClicked": True,
                    "officialPreviewFocused": True,
                    "redHighlightIncreased": True,
                },
                "artifacts": {"screenshot": str(run_dir / "dxf-viewer-issue-focus-smoke.png")},
            }
        ),
        encoding="utf-8",
    )


def test_accepts_complete_mvp_artifacts(tmp_path: Path) -> None:
    write_valid_artifacts(tmp_path)

    checks = check_acceptance(tmp_path)

    assert all(check.status != "FAIL" for check in checks)
    assert {check.name for check in checks} == {
        "release preflight",
        "demo walkthrough",
        "dxf-viewer WebGL smoke",
        "dxf-viewer issue focus smoke",
    }


def test_rejects_failed_smoke_assertion(tmp_path: Path) -> None:
    write_valid_artifacts(tmp_path)
    smoke_path = tmp_path / ".run" / "dxf-viewer-webgl-smoke.json"
    smoke = json.loads(smoke_path.read_text(encoding="utf-8"))
    smoke["assertions"]["webglCanvasNonBlank"] = False
    smoke_path.write_text(json.dumps(smoke), encoding="utf-8")

    checks = check_acceptance(tmp_path)

    assert any(
        check.name == "dxf-viewer WebGL smoke"
        and check.status == "FAIL"
        and "webglCanvasNonBlank" in check.detail
        for check in checks
    )


def test_rejects_missing_walkthrough(tmp_path: Path) -> None:
    write_valid_artifacts(tmp_path)
    (tmp_path / ".run" / "demo-walkthrough-20260611-143257.md").unlink()

    checks = check_acceptance(tmp_path)

    assert any(
        check.name == "demo walkthrough"
        and check.status == "FAIL"
        and "missing demo walkthrough" in check.detail
        for check in checks
    )
