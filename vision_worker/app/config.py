from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class InferenceConfig:
    tile_width: int = 1024
    tile_height: int = 1024
    tile_overlap: float = 0.2
    nms_iou: float = 0.5
    max_image_bytes: int = 20 * 1024 * 1024
    max_image_pixels: int = 4096 * 4096
    large_class_ids: frozenset[int] = frozenset({2, 3})
    small_class_ids: frozenset[int] = frozenset({0, 1})

    @classmethod
    def from_environment(
        cls,
        values: Mapping[str, str] | None = None,
    ) -> "InferenceConfig":
        source = os.environ if values is None else values
        config = cls(
            tile_width=int(source.get("YOLO_TILE_WIDTH", "1024")),
            tile_height=int(source.get("YOLO_TILE_HEIGHT", "1024")),
            tile_overlap=float(source.get("YOLO_TILE_OVERLAP", "0.2")),
            nms_iou=float(source.get("YOLO_NMS_IOU", "0.5")),
            max_image_bytes=int(
                source.get("YOLO_MAX_IMAGE_BYTES", str(20 * 1024 * 1024))
            ),
            max_image_pixels=int(
                source.get("YOLO_MAX_IMAGE_PIXELS", str(4096 * 4096))
            ),
        )
        if config.tile_width <= 0 or config.tile_height <= 0:
            raise ValueError("tile dimensions must be positive")
        if not 0 <= config.tile_overlap <= 0.5:
            raise ValueError("YOLO_TILE_OVERLAP must be between 0 and 0.5")
        if not 0 < config.nms_iou < 1:
            raise ValueError("YOLO_NMS_IOU must be between 0 and 1")
        if config.max_image_bytes <= 0 or config.max_image_pixels <= 0:
            raise ValueError("image limits must be positive")
        return config
