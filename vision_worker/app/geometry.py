from __future__ import annotations

import math

from .contracts import Detection, TileMetadata


def tile_windows(
    image_width: int,
    image_height: int,
    tile_width: int,
    tile_height: int,
    overlap: float,
) -> list[TileMetadata]:
    if min(image_width, image_height, tile_width, tile_height) <= 0:
        raise ValueError("image and tile dimensions must be positive")
    if not 0 <= overlap <= 0.5:
        raise ValueError("tile overlap must be between 0 and 0.5")

    window_width = min(tile_width, image_width)
    window_height = min(tile_height, image_height)
    step_x = max(1, round(window_width * (1 - overlap)))
    step_y = max(1, round(window_height * (1 - overlap)))
    xs = list(range(0, max(1, image_width - window_width + 1), step_x))
    ys = list(range(0, max(1, image_height - window_height + 1), step_y))
    xs.append(max(0, image_width - window_width))
    ys.append(max(0, image_height - window_height))
    return [
        TileMetadata(x, y, window_width, window_height)
        for y in sorted(set(ys))
        for x in sorted(set(xs))
    ]


def clip_box(
    xyxy: tuple[float, float, float, float],
    image_width: int,
    image_height: int,
) -> tuple[float, float, float, float]:
    if image_width <= 0 or image_height <= 0:
        raise ValueError("image dimensions must be positive")
    if len(xyxy) != 4 or not all(math.isfinite(value) for value in xyxy):
        raise ValueError("detection bounds must contain four finite values")
    x1, y1, x2, y2 = xyxy
    clipped = (
        max(0.0, x1),
        max(0.0, y1),
        min(float(image_width), x2),
        min(float(image_height), y2),
    )
    if clipped[2] <= clipped[0] or clipped[3] <= clipped[1]:
        raise ValueError("detection bounds must have positive area")
    return clipped


def map_tile_box(
    xyxy: tuple[float, float, float, float],
    tile: TileMetadata,
    image_width: int,
    image_height: int,
) -> tuple[float, float, float, float]:
    return clip_box(
        (
            xyxy[0] + tile.x,
            xyxy[1] + tile.y,
            xyxy[2] + tile.x,
            xyxy[3] + tile.y,
        ),
        image_width,
        image_height,
    )


def intersection_over_union(
    first: tuple[float, float, float, float],
    second: tuple[float, float, float, float],
) -> float:
    intersection_width = max(0.0, min(first[2], second[2]) - max(first[0], second[0]))
    intersection_height = max(
        0.0,
        min(first[3], second[3]) - max(first[1], second[1]),
    )
    intersection = intersection_width * intersection_height
    if intersection <= 0:
        return 0.0
    first_area = (first[2] - first[0]) * (first[3] - first[1])
    second_area = (second[2] - second[0]) * (second[3] - second[1])
    union = first_area + second_area - intersection
    return intersection / union if union > 0 else 0.0


def class_aware_nms(
    detections: list[Detection],
    iou_threshold: float,
) -> list[Detection]:
    if not 0 < iou_threshold < 1:
        raise ValueError("NMS IoU threshold must be between 0 and 1")
    candidates = sorted(
        detections,
        key=lambda item: (-item.confidence, item.class_id, *item.xyxy),
    )
    kept: list[Detection] = []
    for candidate in candidates:
        if any(
            existing.class_id == candidate.class_id
            and intersection_over_union(existing.xyxy, candidate.xyxy) > iou_threshold
            for existing in kept
        ):
            continue
        kept.append(candidate)
    return sorted(
        kept,
        key=lambda item: (
            item.class_id,
            item.xyxy[1],
            item.xyxy[0],
            -item.confidence,
        ),
    )
