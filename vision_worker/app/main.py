from __future__ import annotations

import logging
import os
from io import BytesIO
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from PIL import Image, UnidentifiedImageError

from .config import InferenceConfig
from .inference import InferenceError, run_dual_path_inference
from .model import PHASE_ONE_CLASSES, load_model_bundle


app = FastAPI(title="ShipCAD YOLOv8 Vision Worker", version="0.2.0")
logger = logging.getLogger(__name__)

SUPPORTED_SUFFIXES = {".png", ".jpg", ".jpeg"}
SUPPORTED_CONTENT_TYPES = {"image/png", "image/jpeg", "image/jpg"}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/capabilities")
def capabilities() -> dict:
    try:
        config = InferenceConfig.from_environment()
    except ValueError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Vision inference configuration is invalid: {exc}",
        ) from exc

    model_configured = bool(os.getenv("YOLO_MODEL_PATH", ""))
    result = {
        "engine": "ultralytics-yolov8",
        "license": "AGPL-3.0",
        "modelConfigured": model_configured,
        "modelLoadable": False,
        "model": None,
        "classNames": list(PHASE_ONE_CLASSES),
        "inferencePaths": {
            "full": ["title_block", "revision_block"],
            "tile": ["welding_symbol", "section_marker"],
        },
        "inference": {
            "tileWidth": config.tile_width,
            "tileHeight": config.tile_height,
            "tileOverlap": config.tile_overlap,
            "nmsIou": config.nms_iou,
        },
        "outputs": [
            "bounding_box",
            "class_id",
            "class_name",
            "confidence",
            "image_size",
            "inference_path",
            "tile",
            "model_metadata",
        ],
        "quality": {
            "role": "visual-evidence",
            "accuracyClaim": "not-validated-for-production",
            "limitations": [
                "YOLO evidence does not make review decisions without CAD/rule/KG context.",
                "Current checkpoint is suitable for engineering-chain demonstration, not final ship drawing accuracy claims.",
                "No detection means no visual evidence was produced; it does not prove the symbol is absent.",
            ],
        },
    }
    if model_configured:
        try:
            _, metadata = load_model_bundle()
        except RuntimeError:
            return result
        result["modelLoadable"] = True
        result["model"] = metadata.to_api()
    return result


def decode_image(payload: bytes) -> Image.Image:
    with Image.open(BytesIO(payload)) as candidate:
        candidate.verify()
    with Image.open(BytesIO(payload)) as candidate:
        return candidate.convert("RGB")


@app.post("/detect")
async def detect(
    file: UploadFile = File(...),
    confidence: float = Query(default=0.25, ge=0.01, le=1.0),
) -> dict:
    try:
        config = InferenceConfig.from_environment()
    except ValueError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Vision inference configuration is invalid: {exc}",
        ) from exc

    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise HTTPException(
            status_code=400,
            detail="Only PNG and JPG image filenames are supported.",
        )
    content_type = (file.content_type or "").lower()
    if content_type not in SUPPORTED_CONTENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Image content type must be image/png or image/jpeg.",
        )

    payload = await file.read(config.max_image_bytes + 1)
    if len(payload) > config.max_image_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"Image exceeds byte limit of {config.max_image_bytes}.",
        )
    try:
        image = decode_image(payload)
    except Image.DecompressionBombError as exc:
        raise HTTPException(
            status_code=400,
            detail="Image exceeds the safe pixel limit.",
        ) from exc
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Invalid image payload.") from exc

    width, height = image.size
    if width * height > config.max_image_pixels:
        raise HTTPException(
            status_code=400,
            detail=f"Image exceeds pixel limit of {config.max_image_pixels}.",
        )

    try:
        model, metadata = load_model_bundle()
    except RuntimeError as exc:
        logger.warning("YOLO model load failed: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="YOLO model is unavailable or invalid.",
        ) from exc
    try:
        detections = run_dual_path_inference(
            image,
            model,
            config,
            confidence,
        )
    except InferenceError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"YOLOv8 detection failed: {exc}",
        ) from exc
    except Exception as exc:
        logger.warning("Unexpected YOLO inference failure: %s", exc)
        raise HTTPException(
            status_code=422,
            detail="YOLOv8 detection failed.",
        ) from exc

    return {
        "detections": [item.to_api() for item in detections],
        "imageWidth": width,
        "imageHeight": height,
        "engine": "ultralytics-yolov8",
        "model": metadata.to_api(),
        "inference": {
            "tileWidth": config.tile_width,
            "tileHeight": config.tile_height,
            "tileOverlap": config.tile_overlap,
            "nmsIou": config.nms_iou,
        },
    }
