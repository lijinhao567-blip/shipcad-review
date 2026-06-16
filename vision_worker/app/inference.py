from __future__ import annotations

import math

from PIL import Image

from .config import InferenceConfig
from .contracts import Detection, TileMetadata
from .geometry import class_aware_nms, clip_box, map_tile_box, tile_windows
from .model import PHASE_ONE_CLASSES


class InferenceError(RuntimeError):
    pass


def _predict(
    image: Image.Image,
    model,
    confidence: float,
    inference_path: str,
    accepted_class_ids: frozenset[int],
    source_size: tuple[int, int],
    tile: TileMetadata | None = None,
) -> list[Detection]:
    results = model.predict(image, conf=confidence, imgsz=640, verbose=False)
    detections: list[Detection] = []
    for result in results:
        boxes = getattr(result, "boxes", None)
        if boxes is None:
            continue
        for box in boxes:
            class_id = int(box.cls[0].item())
            if class_id not in accepted_class_ids:
                continue
            score = float(box.conf[0].item())
            if not math.isfinite(score) or not 0 <= score <= 1:
                raise RuntimeError("model returned invalid confidence")
            raw_coordinates = box.xyxy[0].tolist()
            if len(raw_coordinates) != 4:
                raise RuntimeError("model returned invalid detection coordinates")
            local = tuple(float(value) for value in raw_coordinates)
            mapped = (
                map_tile_box(local, tile, *source_size)
                if tile is not None
                else clip_box(local, *source_size)
            )
            detections.append(
                Detection(
                    class_id=class_id,
                    class_name=PHASE_ONE_CLASSES[class_id],
                    confidence=score,
                    xyxy=mapped,
                    inference_path=inference_path,
                    tile=tile,
                )
            )
    return detections


def run_dual_path_inference(
    image: Image.Image,
    model,
    config: InferenceConfig,
    confidence: float,
) -> list[Detection]:
    width, height = image.size
    try:
        candidates = _predict(
            image,
            model,
            confidence,
            "full",
            config.large_class_ids,
            (width, height),
        )
    except Exception as exc:
        raise InferenceError("full inference failed") from exc
    windows = tile_windows(
        width,
        height,
        config.tile_width,
        config.tile_height,
        config.tile_overlap,
    )
    for index, tile in enumerate(windows):
        crop = image.crop(
            (
                tile.x,
                tile.y,
                tile.x + tile.width,
                tile.y + tile.height,
            )
        )
        try:
            candidates.extend(
                _predict(
                    crop,
                    model,
                    confidence,
                    "tile",
                    config.small_class_ids,
                    (width, height),
                    tile,
                )
            )
        except Exception as exc:
            raise InferenceError(f"tile inference failed at index {index}") from exc
    return class_aware_nms(candidates, config.nms_iou)
