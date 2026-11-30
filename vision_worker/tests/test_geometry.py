import pytest

from vision_worker.app.contracts import Detection, TileMetadata
from vision_worker.app.geometry import (
    class_aware_nms,
    clip_box,
    map_tile_box,
    tile_windows,
)


def detection(
    class_id: int,
    confidence: float,
    box: tuple[float, float, float, float],
) -> Detection:
    return Detection(class_id, str(class_id), confidence, box, "tile", None)


def test_tile_windows_cover_source_edges():
    windows = tile_windows(2500, 1800, 1024, 1024, 0.2)

    assert windows[0] == TileMetadata(0, 0, 1024, 1024)
    assert any(item.x + item.width == 2500 for item in windows)
    assert any(item.y + item.height == 1800 for item in windows)


def test_maps_tile_box_to_source_coordinates():
    tile = TileMetadata(800, 400, 1024, 1024)

    assert map_tile_box(
        (10, 20, 110, 220),
        tile,
        2500,
        1800,
    ) == (810, 420, 910, 620)


def test_nms_removes_same_class_overlap_but_keeps_other_class():
    kept = class_aware_nms(
        [
            detection(0, 0.9, (0, 0, 100, 100)),
            detection(0, 0.8, (5, 5, 105, 105)),
            detection(1, 0.7, (5, 5, 105, 105)),
        ],
        iou_threshold=0.5,
    )

    assert [(item.class_id, item.confidence) for item in kept] == [
        (0, 0.9),
        (1, 0.7),
    ]


@pytest.mark.parametrize(
    "box",
    [
        (float("nan"), 0, 10, 10),
        (10, 10, 10, 20),
        (20, 20, 10, 30),
    ],
)
def test_clip_box_rejects_invalid_bounds(box):
    with pytest.raises(ValueError, match="bounds"):
        clip_box(box, 100, 100)
