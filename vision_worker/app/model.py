from __future__ import annotations

import hashlib
import os
from functools import lru_cache
from pathlib import Path

from .contracts import ModelMetadata


PHASE_ONE_CLASSES = (
    "welding_symbol",
    "section_marker",
    "title_block",
    "revision_block",
)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_model_classes(names) -> None:
    try:
        if isinstance(names, dict):
            if sorted(names) != list(range(len(PHASE_ONE_CLASSES))):
                raise RuntimeError(
                    f"YOLO model taxonomy IDs must be {tuple(range(len(PHASE_ONE_CLASSES)))}"
                )
            normalized = tuple(names[index] for index in range(len(PHASE_ONE_CLASSES)))
        else:
            normalized = tuple(names)
    except (KeyError, TypeError) as exc:
        raise RuntimeError("YOLO model taxonomy is invalid") from exc
    if normalized != PHASE_ONE_CLASSES:
        raise RuntimeError(
            "YOLO model taxonomy mismatch: "
            f"expected {PHASE_ONE_CLASSES}, received {normalized}"
        )


@lru_cache(maxsize=1)
def load_model_bundle() -> tuple[object, ModelMetadata]:
    configured_path = os.getenv("YOLO_MODEL_PATH", "")
    if not configured_path:
        raise RuntimeError("YOLO_MODEL_PATH is not configured")
    model_path = Path(configured_path)
    if not model_path.is_file():
        raise RuntimeError(f"YOLO model file does not exist: {model_path}")
    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise RuntimeError(
            "ultralytics is not installed. Install vision_worker requirements."
        ) from exc

    model = YOLO(model_path)
    validate_model_classes(model.names)
    metadata = ModelMetadata(
        model_id=os.environ.get("YOLO_MODEL_ID", "shipcad-yolov8n-phase1"),
        sha256=file_sha256(model_path),
        class_names=PHASE_ONE_CLASSES,
    )
    return model, metadata
