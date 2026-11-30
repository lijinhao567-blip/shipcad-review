from __future__ import annotations

import math

import pytest

from tools.vision_dataset.coordinates import cad_to_raster_box, clip_box, to_yolo_box
from tools.vision_dataset.types import Bounds


def test_maps_cad_bounds_with_y_axis_inversion() -> None:
    result = cad_to_raster_box(
        Bounds(25, 25, 75, 75),
        Bounds(0, 0, 100, 100),
        image_width=1000,
        image_height=500,
    )

    assert result == Bounds(250, 125, 750, 375)


def test_converts_raster_box_to_normalized_yolo() -> None:
    assert to_yolo_box(
        Bounds(250, 125, 750, 375),
        1000,
        500,
    ) == pytest.approx((0.5, 0.5, 0.5, 0.5))


def test_maps_cad_bounds_inside_letterboxed_raster_viewport() -> None:
    result = cad_to_raster_box(
        Bounds(25, 25, 75, 75),
        Bounds(0, 0, 100, 100),
        image_width=1000,
        image_height=500,
        raster_bounds=Bounds(100, 50, 900, 450),
    )

    assert result == Bounds(300, 150, 700, 350)


def test_clips_box_to_image() -> None:
    assert clip_box(Bounds(-20, -10, 120, 80), 100, 60) == Bounds(0, 0, 100, 60)


@pytest.mark.parametrize(
    "bounds",
    [
        Bounds(1, 1, 1, 2),
        Bounds(math.nan, 1, 2, 2),
    ],
)
def test_rejects_invalid_bounds(bounds: Bounds) -> None:
    with pytest.raises(ValueError, match="bounds"):
        to_yolo_box(bounds, 100, 100)


def test_rejects_non_positive_image_size() -> None:
    with pytest.raises(ValueError, match="image dimensions"):
        to_yolo_box(Bounds(1, 1, 2, 2), 0, 100)
