from __future__ import annotations

from .types import Bounds


def tile_windows(
    image_width: int,
    image_height: int,
    tile_width: int,
    tile_height: int,
    overlap: float,
) -> list[Bounds]:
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
        Bounds(x, y, x + window_width, y + window_height)
        for y in sorted(set(ys))
        for x in sorted(set(xs))
    ]


def target_intersection(first: Bounds, second: Bounds) -> Bounds | None:
    candidate = Bounds(
        max(first.min_x, second.min_x),
        max(first.min_y, second.min_y),
        min(first.max_x, second.max_x),
        min(first.max_y, second.max_y),
    )
    return candidate if candidate.area > 0 else None


def targets_for_tile(
    targets: list[tuple[str, Bounds]],
    tile: Bounds,
    minimum_retained_fraction: float,
) -> list[tuple[str, Bounds]]:
    if not 0 < minimum_retained_fraction <= 1:
        raise ValueError("minimum retained fraction must be between 0 and 1")

    kept: list[tuple[str, Bounds]] = []
    for target_id, bounds in targets:
        clipped = target_intersection(bounds, tile)
        if (
            clipped is not None
            and bounds.area > 0
            and clipped.area / bounds.area >= minimum_retained_fraction
        ):
            kept.append(
                (
                    target_id,
                    Bounds(
                        clipped.min_x - tile.min_x,
                        clipped.min_y - tile.min_y,
                        clipped.max_x - tile.min_x,
                        clipped.max_y - tile.min_y,
                    ),
                )
            )
    return kept
