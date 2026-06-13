import json
from pathlib import Path

import pytest

from tools.vision_training.config import load_training_config, training_arguments


def test_standard_training_arguments():
    config = load_training_config(Path("datasets/vision/training.json"))

    arguments = training_arguments(
        config,
        Path(".run/vision-dataset/data.yaml"),
        Path(".run/run"),
    )

    assert arguments["imgsz"] == 640
    assert arguments["batch"] == 8
    assert arguments["epochs"] == 100
    assert arguments["patience"] == 20
    assert arguments["seed"] == 20260613
    assert arguments["deterministic"] is True
    assert arguments["project"] == ".run/run"
    assert arguments["fliplr"] == 0.0
    assert arguments["flipud"] == 0.0


def test_rejects_nonzero_flip_augmentation(tmp_path):
    document = json.loads(
        Path("datasets/vision/training.json").read_text(encoding="utf-8")
    )
    document["augmentation"]["fliplr"] = 0.5
    path = tmp_path / "training.json"
    path.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(ValueError, match="training configuration"):
        load_training_config(path)


def test_rejects_unapproved_base_model_path(tmp_path):
    document = json.loads(
        Path("datasets/vision/training.json").read_text(encoding="utf-8")
    )
    document["baseModel"] = "models/unverified.pt"
    path = tmp_path / "training.json"
    path.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(ValueError, match="training configuration"):
        load_training_config(path)
