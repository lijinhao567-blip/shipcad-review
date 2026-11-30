import json
from pathlib import Path

import pytest

from tools.vision_training.config import load_training_config, training_arguments
from tools.vision.train_vision_baseline import (
    prepare_runtime_data_yaml,
    training_working_directory,
    train_with_batch_fallback,
)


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


class FakeModel:
    def __init__(self):
        self.batches = []

    def train(self, **arguments):
        self.batches.append(arguments["batch"])
        if arguments["batch"] == 8:
            raise RuntimeError("CUDA out of memory")
        return {"save_dir": ".run/fake"}


def test_retries_once_with_configured_fallback_batch():
    model = FakeModel()

    result, effective_batch = train_with_batch_fallback(
        model,
        {"batch": 8},
        4,
    )

    assert result == {"save_dir": ".run/fake"}
    assert effective_batch == 4
    assert model.batches == [8, 4]


def test_does_not_hide_non_oom_failure():
    class BrokenModel:
        def train(self, **arguments):
            raise RuntimeError("dataset missing")

    with pytest.raises(RuntimeError, match="dataset missing"):
        train_with_batch_fallback(BrokenModel(), {"batch": 8}, 4)


def test_does_not_retry_non_cuda_out_of_memory():
    class HostMemoryFailure:
        def __init__(self):
            self.calls = 0

        def train(self, **arguments):
            self.calls += 1
            raise RuntimeError("host out of memory")

    model = HostMemoryFailure()
    with pytest.raises(RuntimeError, match="host out of memory"):
        train_with_batch_fallback(model, {"batch": 8}, 4)
    assert model.calls == 1


def test_runtime_data_yaml_uses_absolute_dataset_root(tmp_path):
    dataset_root = tmp_path / "dataset"
    dataset_root.mkdir()
    source = dataset_root / "data.yaml"
    source.write_text(
        "path: .\n"
        "train: images/train\n"
        "val: images/val\n"
        "test: images/test\n"
        "names:\n"
        "  0: welding_symbol\n",
        encoding="utf-8",
    )
    run_directory = tmp_path / "run"
    run_directory.mkdir()

    runtime_yaml = prepare_runtime_data_yaml(
        source,
        dataset_root,
        run_directory,
    )

    runtime_text = runtime_yaml.read_text(encoding="utf-8")
    assert f"path: {dataset_root.resolve().as_posix()}" in runtime_text
    assert "train: images/train" in runtime_text
    assert source.read_text(encoding="utf-8").startswith("path: .\n")


def test_training_working_directory_contains_framework_side_effects(tmp_path):
    original = Path.cwd()

    with training_working_directory(tmp_path):
        assert Path.cwd() == tmp_path.resolve()

    assert Path.cwd() == original
