from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.datasets.validate_vision_dataset import validate_dataset
from tools.vision_training.config import (
    load_training_config,
    training_arguments,
)
from tools.vision_training.environment import collect_environment
from tools.vision_training.metadata import build_run_metadata, utc_timestamp


MINIMUM_GPU_MEMORY_MIB = 5500


def train_with_batch_fallback(model, arguments: dict, fallback_batch: int):
    try:
        return model.train(**arguments), arguments["batch"]
    except RuntimeError as exc:
        message = str(exc).lower()
        if "cuda" not in message or "out of memory" not in message:
            raise
        retry = dict(arguments)
        retry["batch"] = fallback_batch
        return model.train(**retry), fallback_batch


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Train the reproducible ShipCAD YOLOv8n Phase 1 baseline."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("datasets/vision/training.json"),
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path(".run/vision-dataset"),
    )
    parser.add_argument(
        "--run-root",
        type=Path,
        default=Path(".run/vision-training"),
    )
    parser.add_argument("--epochs", type=int)
    args = parser.parse_args()

    config_path = _repository_path(args.config, "training configuration")
    dataset_root = _repository_path(args.dataset, "vision dataset")
    run_root = _repository_path(args.run_root, "training run root")
    config = load_training_config(config_path)
    if args.epochs is not None and args.epochs <= 0:
        parser.error("--epochs must be positive")

    validation = validate_dataset(dataset_root, require_samples=True)
    if validation.errors:
        raise RuntimeError(
            "vision dataset validation failed: " + "; ".join(validation.errors)
        )
    data_yaml = dataset_root / "data.yaml"
    manifest_path = dataset_root / "manifest.json"
    base_weights = _repository_path(Path(config["baseModel"]), "base weights")
    if not base_weights.is_file():
        raise RuntimeError(f"base YOLO weight is missing: {base_weights}")

    environment = collect_environment()
    gpu = environment["gpu"]
    if not gpu["available"]:
        raise RuntimeError("CUDA GPU is required for the standard vision baseline")
    if int(gpu["memoryMiB"]) < MINIMUM_GPU_MEMORY_MIB:
        raise RuntimeError(
            "vision baseline requires at least "
            f"{MINIMUM_GPU_MEMORY_MIB} MiB GPU memory"
        )

    run_directory = run_root / _run_timestamp()
    run_directory.mkdir(parents=True, exist_ok=False)
    runtime_data_yaml = prepare_runtime_data_yaml(
        data_yaml,
        dataset_root,
        run_directory,
    )
    arguments = training_arguments(
        config,
        runtime_data_yaml,
        run_directory.resolve(),
    )
    if args.epochs is not None:
        arguments["epochs"] = args.epochs

    from ultralytics import YOLO

    with training_working_directory(run_directory):
        model = YOLO(base_weights)
        started_at = utc_timestamp()
        result, effective_batch = train_with_batch_fallback(
            model,
            arguments,
            int(config["fallbackBatchSize"]),
        )
        finished_at = utc_timestamp()
    save_directory = _training_save_directory(model, result)
    best_checkpoint = save_directory / "weights" / "best.pt"
    if not best_checkpoint.is_file():
        raise RuntimeError(
            f"training completed without best checkpoint: {best_checkpoint}"
        )

    stopping_epoch = _stopping_epoch(model)
    metadata = build_run_metadata(
        baseline_id=config["baselineId"],
        dataset_manifest=manifest_path,
        base_weights=base_weights,
        effective_batch_size=effective_batch,
        environment=environment,
        config_path=config_path,
        selected_checkpoint=best_checkpoint,
        training_arguments=arguments,
        started_at=started_at,
        finished_at=finished_at,
        stopping_epoch=stopping_epoch,
    )
    metadata_path = run_directory / "run-metadata.json"
    metadata_path.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    standard_dataset = dataset_root == (ROOT / ".run" / "vision-dataset").resolve()
    if args.epochs is None and standard_dataset:
        published_model = ROOT / "models" / "shipcad-yolov8n-phase1.pt"
        published_model.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(best_checkpoint, published_model)

    print(f"Vision training run: {run_directory}")
    print(f"Best checkpoint: {best_checkpoint}")
    print(f"Effective batch size: {effective_batch}")
    return 0


def _repository_path(path: Path, description: str) -> Path:
    resolved = (ROOT / path).resolve() if not path.is_absolute() else path.resolve()
    if resolved != ROOT and ROOT not in resolved.parents:
        raise ValueError(f"{description} must stay inside the repository")
    return resolved


def prepare_runtime_data_yaml(
    source: Path,
    dataset_root: Path,
    run_directory: Path,
) -> Path:
    document = yaml.safe_load(source.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise ValueError("vision dataset data.yaml must contain a mapping")
    document["path"] = dataset_root.resolve().as_posix()
    destination = run_directory / "data.runtime.yaml"
    destination.write_text(
        yaml.safe_dump(
            document,
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    return destination.resolve()


@contextmanager
def training_working_directory(directory: Path):
    previous = Path.cwd()
    os.chdir(directory.resolve())
    try:
        yield
    finally:
        os.chdir(previous)


def _run_timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _training_save_directory(model, result) -> Path:
    if isinstance(result, dict) and result.get("save_dir"):
        return Path(result["save_dir"]).resolve()
    result_save_dir = getattr(result, "save_dir", None)
    if result_save_dir:
        return Path(result_save_dir).resolve()
    trainer = getattr(model, "trainer", None)
    trainer_save_dir = getattr(trainer, "save_dir", None)
    if trainer_save_dir:
        return Path(trainer_save_dir).resolve()
    raise RuntimeError("Ultralytics training result did not expose a save directory")


def _stopping_epoch(model) -> int | None:
    trainer = getattr(model, "trainer", None)
    epoch = getattr(trainer, "epoch", None)
    return int(epoch) + 1 if isinstance(epoch, int) else None


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Vision training failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
