from __future__ import annotations

import math

from .types import Bounds


def _validate_bounds(bounds: Bounds) -> None:
    values = (bounds.min_x, bounds.min_y, bounds.max_x, bounds.max_y)
    if not all(math.isfinite(value) for value in values) or bounds.area <= 0:
        raise ValueError("bounds must be finite and have positive area")


def _validate_image_size(image_width: int, image_height: int) -> None:
    if image_width <= 0 or image_height <= 0:
        raise ValueError("image dimensions must be positive")


def cad_to_raster_box(
    cad: Bounds,
    model: Bounds,
    image_width: int,
    image_height: int,
    raster_bounds: Bounds | None = None,
) -> Bounds:
    _validate_bounds(cad)
    _validate_bounds(model)
    _validate_image_size(image_width, image_height)
    viewport = raster_bounds or Bounds(0, 0, image_width, image_height)
    _validate_bounds(viewport)
    if (
        viewport.min_x < 0
        or viewport.min_y < 0
        or viewport.max_x > image_width
        or viewport.max_y > image_height
    ):
        raise ValueError("raster bounds must stay inside image dimensions")
    scale_x = (viewport.max_x - viewport.min_x) / (model.max_x - model.min_x)
    scale_y = (viewport.max_y - viewport.min_y) / (model.max_y - model.min_y)
    return Bounds(
        viewport.min_x + (cad.min_x - model.min_x) * scale_x,
        viewport.min_y + (model.max_y - cad.max_y) * scale_y,
        viewport.min_x + (cad.max_x - model.min_x) * scale_x,
        viewport.min_y + (model.max_y - cad.min_y) * scale_y,
    )


def clip_box(bounds: Bounds, image_width: int, image_height: int) -> Bounds:
    _validate_bounds(bounds)
    _validate_image_size(image_width, image_height)
    clipped = Bounds(
        max(0.0, bounds.min_x),
        max(0.0, bounds.min_y),
        min(float(image_width), bounds.max_x),
        min(float(image_height), bounds.max_y),
    )
    _validate_bounds(clipped)
    return clipped


def to_yolo_box(
    bounds: Bounds,
    image_width: int,
    image_height: int,
) -> tuple[float, float, float, float]:
    _validate_bounds(bounds)
    _validate_image_size(image_width, image_height)
    width = bounds.max_x - bounds.min_x
    height = bounds.max_y - bounds.min_y
    return (
        ((bounds.min_x + bounds.max_x) / 2) / image_width,
        ((bounds.min_y + bounds.max_y) / 2) / image_height,
        width / image_width,
        height / image_height,
    )
