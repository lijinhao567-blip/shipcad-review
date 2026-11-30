import subprocess

from tools.checks.check_release_readiness import REQUIRED_FILES, run_python_check


def test_complex_review_manifest_is_required_for_release() -> None:
    assert "datasets/scenarios/expected.json" in REQUIRED_FILES


def test_public_vision_candidate_manifest_is_required_for_release() -> None:
    assert "datasets/vision/public_candidate_manifest.json" in REQUIRED_FILES


def test_public_vision_candidate_preparer_is_required_for_release() -> None:
    assert "tools/datasets/prepare_public_vision_candidates.py" in REQUIRED_FILES


def test_public_vision_candidate_diagnosis_is_required_for_release() -> None:
    assert "tools/vision/diagnose_public_vision_candidates.py" in REQUIRED_FILES


def test_public_vision_negative_export_is_required_for_release() -> None:
    assert "tools/datasets/export_public_vision_negatives.py" in REQUIRED_FILES


def test_public_vision_annotation_task_is_required_for_release() -> None:
    assert "tools/vision/create_vision_annotation_task.py" in REQUIRED_FILES
    assert "docs/datasets/vision-annotation.md" in REQUIRED_FILES


def test_positive_boost_generation_assets_are_required_for_release() -> None:
    assert "datasets/vision/positive_boost_generation.json" in REQUIRED_FILES
    assert "deploy/run-vision-positive-boost-smoke.ps1" in REQUIRED_FILES


def test_python_subchecks_decode_output_as_utf8_with_replacement(monkeypatch, tmp_path):
    observed = {}

    def fake_run(*args, **kwargs):
        observed.update(kwargs)
        return subprocess.CompletedProcess(args=args[0], returncode=0, stdout="ok\n", stderr="")

    monkeypatch.setattr("tools.checks.check_release_readiness.subprocess.run", fake_run)

    result = run_python_check(tmp_path, "tools/example.py")

    assert result.status == "PASS"
    assert observed["encoding"] == "utf-8"
    assert observed["errors"] == "replace"
