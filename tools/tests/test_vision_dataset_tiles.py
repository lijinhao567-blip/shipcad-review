from __future__ import annotations

from tools.vision_dataset.tiles import target_intersection, targets_for_tile, tile_windows
from tools.vision_dataset.types import Bounds


def test_tile_windows_cover_right_and_bottom_edges() -> None:
    windows = tile_windows(2500, 1800, 1024, 1024, 0.2)

    assert windows[0] == Bounds(0, 0, 1024, 1024)
    assert any(window.max_x == 2500 for window in windows)
    assert any(window.max_y == 1800 for window in windows)


def test_tile_window_shrinks_for_small_image() -> None:
    assert tile_windows(640, 480, 1024, 1024, 0.2) == [
        Bounds(0, 0, 640, 480)
    ]


def test_partly_cut_target_obeys_retained_fraction() -> None:
    target = Bounds(900, 100, 1100, 300)

    kept = targets_for_tile(
        [("target-1", target)],
        Bounds(0, 0, 1000, 1000),
        0.65,
    )

    assert kept == []


def test_kept_target_is_mapped_to_tile_coordinates() -> None:
    target = Bounds(900, 100, 1000, 300)

    kept = targets_for_tile(
        [("target-1", target)],
        Bounds(800, 0, 1200, 400),
        0.65,
    )

    assert kept == [("target-1", Bounds(100, 100, 200, 300))]


def test_disjoint_bounds_have_no_intersection() -> None:
    assert target_intersection(
        Bounds(0, 0, 10, 10),
        Bounds(20, 20, 30, 30),
    ) is None
