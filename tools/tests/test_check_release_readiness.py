from tools.check_release_readiness import REQUIRED_FILES


def test_complex_review_manifest_is_required_for_release() -> None:
    assert "datasets/scenarios/expected.json" in REQUIRED_FILES
