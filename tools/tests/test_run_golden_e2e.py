import pytest

from tools.e2e import run_golden_e2e


def test_assert_geometry_center_accepts_matching_coordinates() -> None:
    run_golden_e2e.assert_geometry_center(
        "PENETRATION_REINFORCEMENT_REQUIRED",
        {"geometry": {"center": [95.0, 42.0]}},
        [95.0, 42.0],
    )


def test_assert_geometry_center_rejects_different_coordinates() -> None:
    with pytest.raises(AssertionError, match="geometry center mismatch"):
        run_golden_e2e.assert_geometry_center(
            "PENETRATION_REINFORCEMENT_REQUIRED",
            {"geometry": {"center": [45.0, 42.0]}},
            [95.0, 42.0],
        )
