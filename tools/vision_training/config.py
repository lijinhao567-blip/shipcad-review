from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "datasets" / "vision" / "schemas" / "training.schema.json"
BASELINE_ID = "shipcad-yolov8n-phase1"
BASELINE_SEED = 20260613


def load_training_config(path: Path) -> dict:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid vision training configuration: {exc}") from exc

    errors = sorted(
        Draft202012Validator(schema).iter_errors(document),
        key=lambda item: [str(value) for value in item.path],
    )
    if errors:
        detail = "; ".join(error.message for error in errors)
        raise ValueError(f"invalid vision training configuration: {detail}")
    if document["baselineId"] != BASELINE_ID or document["seed"] != BASELINE_SEED:
        raise ValueError(
            "invalid vision training configuration: baseline identity is fixed"
        )
    if document["fallbackBatchSize"] >= document["batchSize"]:
        raise ValueError(
            "invalid vision training configuration: fallback batch must be smaller"
        )
    return document


def training_arguments(
    config: dict,
    data_yaml: Path,
    run_root: Path,
) -> dict:
    augmentation = config["augmentation"]
    return {
        "data": data_yaml.as_posix(),
        "imgsz": config["imageSize"],
        "batch": config["batchSize"],
        "epochs": config["epochs"],
        "patience": config["patience"],
        "seed": config["seed"],
        "deterministic": True,
        "workers": config["workers"],
        "device": config["device"],
        "project": run_root.as_posix(),
        "name": config["baselineId"],
        "exist_ok": False,
        "degrees": augmentation["degrees"],
        "translate": augmentation["translate"],
        "scale": augmentation["scale"],
        "fliplr": augmentation["fliplr"],
        "flipud": augmentation["flipud"],
        "hsv_h": augmentation["hsvH"],
        "hsv_s": augmentation["hsvS"],
        "hsv_v": augmentation["hsvV"],
    }
