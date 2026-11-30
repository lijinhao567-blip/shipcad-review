from __future__ import annotations

import argparse
import gc
import json
import math
import shutil
import statistics
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.vision.train_vision_baseline import prepare_runtime_data_yaml
from tools.datasets.validate_vision_dataset import validate_dataset
from tools.vision_training.galleries import render_failure_galleries
from tools.vision_training.metadata import file_sha256
from tools.vision_training.metrics import (
    EXPECTED_CLASSES,
    extract_ultralytics_metrics,
    extract_ultralytics_pr_curves,
    validate_checkpoint_classes,
)
from vision_worker.app.config import InferenceConfig
from vision_worker.app.inference import run_dual_path_inference


DEFAULT_CONFIDENCE = 0.25
DEFAULT_MAX_GALLERY_EXAMPLES = 50
DEFAULT_LATENCY_IMAGES = 20


def load_yolo_ground_truth(
    label_path: Path,
    *,
    width: int,
    height: int,
) -> list[dict]:
    result: list[dict] = []
    for line_number, raw_line in enumerate(
        label_path.read_text(encoding="utf-8").splitlines(),
        start=1,
    ):
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 5:
            raise ValueError(f"{label_path}:{line_number}: expected 5 fields")
        try:
            class_id = int(parts[0])
            x_center, y_center, box_width, box_height = (
                float(value)
                for value in parts[1:]
            )
        except ValueError as exc:
            raise ValueError(
                f"{label_path}:{line_number}: invalid YOLO label"
            ) from exc
        left = (x_center - box_width / 2) * width
        top = (y_center - box_height / 2) * height
        right = (x_center + box_width / 2) * width
        bottom = (y_center + box_height / 2) * height
        result.append(
            {
                "classId": class_id,
                "xyxy": [left, top, right, bottom],
            }
        )
    return result


def confidence_distribution(
    predictions: list[dict],
    *,
    bin_count: int = 10,
) -> dict:
    if bin_count <= 0:
        raise ValueError("bin_count must be positive")
    edges = [round(index / bin_count, 6) for index in range(bin_count + 1)]
    counts = [0] * bin_count
    for prediction in predictions:
        confidence = float(prediction["confidence"])
        if not 0 <= confidence <= 1:
            raise ValueError("prediction confidence must be between 0 and 1")
        index = min(int(confidence * bin_count), bin_count - 1)
        counts[index] += 1
    return {
        "binCount": bin_count,
        "edges": edges,
        "counts": counts,
        "totalPredictions": len(predictions),
    }


def render_precision_recall_curve(
    destination: Path,
    class_name: str,
    curve: dict,
) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (800, 600), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    plot_left, plot_top, plot_right, plot_bottom = 90, 60, 750, 520
    draw.rectangle(
        (plot_left, plot_top, plot_right, plot_bottom),
        outline="#333333",
        width=2,
    )
    draw.text((plot_left, 25), f"Precision-Recall: {class_name}", fill="#111111", font=font)
    draw.text((plot_left, 545), "Recall", fill="#111111", font=font)
    draw.text((20, plot_top), "Precision", fill="#111111", font=font)
    for index in range(6):
        value = index / 5
        x = plot_left + value * (plot_right - plot_left)
        y = plot_bottom - value * (plot_bottom - plot_top)
        draw.line((x, plot_bottom, x, plot_bottom + 6), fill="#333333", width=1)
        draw.line((plot_left - 6, y, plot_left, y), fill="#333333", width=1)
        draw.text((x - 8, plot_bottom + 10), f"{value:.1f}", fill="#555555", font=font)
        draw.text((45, y - 5), f"{value:.1f}", fill="#555555", font=font)
    if curve["status"] == "measured":
        points = [
            (
                plot_left + float(recall) * (plot_right - plot_left),
                plot_bottom - float(precision) * (plot_bottom - plot_top),
            )
            for recall, precision in zip(
                curve["recall"],
                curve["precision"],
                strict=True,
            )
        ]
        if len(points) >= 2:
            draw.line(points, fill="#1565c0", width=3)
        elif points:
            x, y = points[0]
            draw.ellipse((x - 2, y - 2, x + 2, y + 2), fill="#1565c0")
    else:
        draw.text(
            (plot_left + 250, plot_top + 220),
            "not_measured",
            fill="#8a1c1c",
            font=font,
        )
    image.save(destination)


def domain_summary_markdown(
    *,
    domain_name: str,
    metrics: dict,
    gallery_counts: dict,
    confidence_threshold: float,
) -> str:
    lines = [
        f"# Vision Evaluation: {domain_name}",
        "",
        "[Confusion matrix](confusion_matrix.png)",
        "",
        "| Class | Status | Precision | Recall | mAP50 | mAP50-95 | PR curve | FP | FN |",
        "|---|---|---:|---:|---:|---:|---|---:|---:|",
    ]
    for class_name in EXPECTED_CLASSES.values():
        values = metrics["classes"][class_name]
        lines.append(
            "| "
            + " | ".join(
                [
                    class_name,
                    values["status"],
                    _metric_text(values["precision"]),
                    _metric_text(values["recall"]),
                    _metric_text(values["mAP50"]),
                    _metric_text(values["mAP50_95"]),
                    f"[{class_name}](pr_curves/{class_name}.png)",
                    str(gallery_counts["false_positives"][class_name]),
                    str(gallery_counts["false_negatives"][class_name]),
                ]
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "False-positive and false-negative galleries use "
            f"confidence threshold `{confidence_threshold:g}` and IoU `0.5`.",
            "",
            "Metrics are reported for this domain only. "
            "A `not_measured` class remains visible instead of being omitted.",
            "",
        ]
    )
    return "\n".join(lines)


def evaluate_domain(
    *,
    model,
    dataset_root: Path,
    split: str,
    domain_name: str,
    output_directory: Path,
    confidence: float,
) -> dict:
    validation = validate_dataset(dataset_root, require_samples=True)
    if validation.errors:
        raise RuntimeError(
            f"{domain_name} dataset validation failed: "
            + "; ".join(validation.errors)
        )
    domain_directory = output_directory / domain_name
    domain_directory.mkdir(parents=True, exist_ok=False)
    runtime_yaml = prepare_runtime_data_yaml(
        dataset_root / "data.yaml",
        dataset_root,
        domain_directory,
    )
    metrics_object = model.val(
        data=runtime_yaml.as_posix(),
        split=split,
        imgsz=640,
        batch=8,
        device=0,
        workers=0,
        plots=True,
        project=domain_directory.as_posix(),
        name="ultralytics",
        exist_ok=True,
        verbose=False,
    )
    try:
        validate_checkpoint_classes(metrics_object.names)
        metrics = extract_ultralytics_metrics(metrics_object)
        metrics["domain"] = domain_name
        metrics["split"] = split
        metrics["galleryConfidenceThreshold"] = confidence
        metrics["datasetManifestSha256"] = file_sha256(
            dataset_root / "manifest.json"
        )
        _write_json(domain_directory / "metrics.json", metrics)

        source_confusion = Path(metrics_object.save_dir) / "confusion_matrix.png"
        if not source_confusion.is_file():
            raise RuntimeError(f"Ultralytics did not generate {source_confusion}")
        shutil.copy2(source_confusion, domain_directory / "confusion_matrix.png")

        curves = extract_ultralytics_pr_curves(metrics_object)
        for class_name, curve in curves.items():
            render_precision_recall_curve(
                domain_directory / "pr_curves" / f"{class_name}.png",
                class_name,
                curve,
            )
    finally:
        del metrics_object
        release_model_runtime(model, "validator", "metrics")

    samples = collect_prediction_samples(
        model,
        dataset_root,
        split,
        confidence=confidence,
    )
    release_model_runtime(model, "predictor")
    gallery_counts = render_failure_galleries(
        samples,
        domain_directory,
        EXPECTED_CLASSES,
        max_examples=DEFAULT_MAX_GALLERY_EXAMPLES,
    )
    predictions = [
        prediction
        for sample in samples
        for prediction in sample["predictions"]
    ]
    distribution = confidence_distribution(predictions)
    distribution["threshold"] = confidence
    _write_json(
        domain_directory / "confidence_distribution.json",
        distribution,
    )
    latency = measure_dual_path_latency(
        model,
        [sample["imagePath"] for sample in samples],
        confidence=confidence,
    )
    release_model_runtime(model, "predictor")
    _write_json(domain_directory / "latency.json", latency)
    (domain_directory / "summary.md").write_text(
        domain_summary_markdown(
            domain_name=domain_name,
            metrics=metrics,
            gallery_counts=gallery_counts,
            confidence_threshold=confidence,
        ),
        encoding="utf-8",
    )
    return {
        "domain": domain_name,
        "split": split,
        "metrics": metrics,
        "galleryCounts": gallery_counts,
        "confidenceDistribution": distribution,
        "latency": latency,
    }


def collect_prediction_samples(
    model,
    dataset_root: Path,
    split: str,
    *,
    confidence: float,
) -> list[dict]:
    image_directory = dataset_root / "images" / split
    image_paths = sorted(
        path
        for path in image_directory.iterdir()
        if path.suffix.lower() in {".jpg", ".jpeg", ".png"}
    )
    if not image_paths:
        raise RuntimeError(f"no images found for {split}: {image_directory}")
    results = model.predict(
        source=image_directory.as_posix(),
        conf=confidence,
        imgsz=640,
        device=0,
        batch=8,
        stream=True,
        verbose=False,
    )
    samples: list[dict] = []
    expected_paths = {path.resolve() for path in image_paths}
    seen_paths: set[Path] = set()
    for result in results:
        image_path = Path(result.path).resolve()
        if image_path not in expected_paths:
            raise RuntimeError(
                f"prediction returned an unexpected image: {image_path}"
            )
        if image_path in seen_paths:
            raise RuntimeError(
                f"prediction returned a duplicate image: {image_path}"
            )
        seen_paths.add(image_path)
        height, width = result.orig_shape
        label_path = dataset_root / "labels" / split / f"{image_path.stem}.txt"
        predictions: list[dict] = []
        boxes = getattr(result, "boxes", None)
        if boxes is not None:
            for box in boxes:
                predictions.append(
                    {
                        "classId": int(box.cls[0].item()),
                        "confidence": float(box.conf[0].item()),
                        "xyxy": [
                            float(value)
                            for value in box.xyxy[0].tolist()
                        ],
                    }
                )
        samples.append(
            {
                "imagePath": image_path,
                "groundTruth": load_yolo_ground_truth(
                    label_path,
                    width=width,
                    height=height,
                ),
                "predictions": predictions,
            }
        )
    missing_paths = expected_paths - seen_paths
    if missing_paths:
        first_missing = min(missing_paths)
        raise RuntimeError(
            "prediction did not return every image; "
            f"first missing image: {first_missing}"
        )
    return sorted(samples, key=lambda sample: sample["imagePath"].name)


def release_model_runtime(model, *attributes: str) -> None:
    for attribute in attributes:
        if hasattr(model, attribute):
            setattr(model, attribute, None)
    gc.collect()
    try:
        import torch
    except ImportError:
        return
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def measure_dual_path_latency(
    model,
    image_paths: list[Path],
    *,
    confidence: float,
    max_images: int = DEFAULT_LATENCY_IMAGES,
) -> dict:
    config = InferenceConfig()
    durations: list[float] = []
    full_detections = 0
    tiled_detections = 0
    measured_images = image_paths[:max_images]
    for image_path in measured_images:
        with Image.open(image_path) as source:
            image = source.convert("RGB")
        started = time.perf_counter()
        detections = run_dual_path_inference(
            image,
            model,
            config,
            confidence,
        )
        durations.append((time.perf_counter() - started) * 1000)
        full_detections += sum(
            item.inference_path == "full"
            for item in detections
        )
        tiled_detections += sum(
            item.inference_path == "tile"
            for item in detections
        )
    if not durations:
        return {
            "images": 0,
            "medianMs": None,
            "p95Ms": None,
            "fullImageDetections": 0,
            "tiledDetections": 0,
        }
    return {
        "images": len(durations),
        "medianMs": statistics.median(durations),
        "p95Ms": _percentile(durations, 0.95),
        "fullImageDetections": full_detections,
        "tiledDetections": tiled_detections,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate the ShipCAD YOLOv8 Phase 1 baseline by domain."
    )
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--synthetic", type=Path, required=True)
    parser.add_argument("--public", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--confidence", type=float, default=DEFAULT_CONFIDENCE)
    args = parser.parse_args()
    if not 0 < args.confidence < 1:
        parser.error("--confidence must be between 0 and 1")

    model_path = _repository_path(args.model, "model")
    synthetic_root = _repository_path(args.synthetic, "synthetic dataset")
    public_root = (
        _repository_path(args.public, "public dataset")
        if args.public is not None
        else None
    )
    output_directory = _repository_path(args.output, "evaluation output")
    if not model_path.is_file():
        raise RuntimeError(f"model does not exist: {model_path}")
    output_directory.mkdir(parents=True, exist_ok=False)

    from ultralytics import YOLO

    model = YOLO(model_path)
    validate_checkpoint_classes(model.names)
    domains = [
        evaluate_domain(
            model=model,
            dataset_root=synthetic_root,
            split="val",
            domain_name="synthetic-val",
            output_directory=output_directory,
            confidence=args.confidence,
        ),
        evaluate_domain(
            model=model,
            dataset_root=synthetic_root,
            split="test",
            domain_name="synthetic-test",
            output_directory=output_directory,
            confidence=args.confidence,
        ),
    ]
    if public_root is not None:
        domains.append(
            evaluate_domain(
                model=model,
                dataset_root=public_root,
                split="test",
                domain_name="public-test",
                output_directory=output_directory,
                confidence=args.confidence,
            )
        )
    report = {
        "schemaVersion": 1,
        "modelSha256": file_sha256(model_path),
        "confidenceThreshold": args.confidence,
        "domains": {
            item["domain"]: item
            for item in domains
        },
    }
    _write_json(output_directory / "metrics.json", report)
    (output_directory / "summary.md").write_text(
        "# Vision Baseline Evaluation\n\n"
        + "\n".join(
            f"- [{item['domain']}]({item['domain']}/summary.md)"
            for item in domains
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Vision evaluation: {output_directory}")
    return 0


def _metric_text(value) -> str:
    return "n/a" if value is None else f"{float(value):.4f}"


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = max(0, math.ceil(fraction * len(ordered)) - 1)
    return ordered[index]


def _write_json(path: Path, document: dict) -> None:
    path.write_text(
        json.dumps(document, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _repository_path(path: Path, description: str) -> Path:
    resolved = (ROOT / path).resolve() if not path.is_absolute() else path.resolve()
    if resolved != ROOT and ROOT not in resolved.parents:
        raise ValueError(f"{description} must stay inside the repository")
    return resolved


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Vision evaluation failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
