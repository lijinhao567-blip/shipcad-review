from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.vision_training.metadata import file_sha256
from vision_worker.app.config import InferenceConfig
from vision_worker.app.inference import run_dual_path_inference
from vision_worker.app.model import PHASE_ONE_CLASSES, validate_model_classes


CLASS_COLORS = {
    "welding_symbol": "#c62828",
    "section_marker": "#1565c0",
    "title_block": "#2e7d32",
    "revision_block": "#ef6c00",
}


def run_model_predictions(
    *,
    annotation: dict[str, Any],
    root: Path,
    model_path: Path,
    confidence: float,
) -> tuple[dict[str, list[dict[str, Any]]], str, str]:
    from ultralytics import YOLO

    model = YOLO(model_path)
    validate_model_classes(model.names)
    config = InferenceConfig()
    predictions: dict[str, list[dict[str, Any]]] = {}
    for candidate in annotation.get("candidates", []):
        image_path = root / candidate["imageFile"]
        with Image.open(image_path) as opened:
            image = opened.convert("RGB")
        detections = run_dual_path_inference(image, model, config, confidence)
        predictions[candidate["id"]] = [
            {
                "classId": detection.class_id,
                "className": detection.class_name,
                "confidence": detection.confidence,
                "xyxy": list(detection.xyxy),
                "inferencePath": detection.inference_path,
            }
            for detection in detections
        ]
    return predictions, model_path.name, file_sha256(model_path)


def build_diagnostic_report(
    annotation: dict[str, Any],
    predictions: dict[str, list[dict[str, Any]]],
    *,
    root: Path,
    overlay_dir: Path,
    model_id: str,
    model_sha256: str,
    confidence: float,
) -> dict[str, Any]:
    overlay_dir.mkdir(parents=True, exist_ok=True)
    class_counts: Counter[str] = Counter()
    candidate_results: list[dict[str, Any]] = []
    for candidate in annotation.get("candidates", []):
        candidate_id = candidate["id"]
        candidate_predictions = predictions.get(candidate_id, [])
        for prediction in candidate_predictions:
            class_counts[prediction["className"]] += 1
        image_path = root / candidate["imageFile"]
        overlay_path = overlay_dir / f"{candidate_id}.png"
        render_prediction_overlay(image_path, overlay_path, candidate_predictions)
        candidate_results.append(
            {
                "id": candidate_id,
                "intendedUse": candidate["intendedUse"],
                "expectedClassesToInspect": candidate["expectedClassesToInspect"],
                "license": candidate["license"],
                "sourceUrl": candidate["sourceUrl"],
                "imageFile": candidate["imageFile"],
                "overlayImage": _relative_to(overlay_path, root),
                "predictionCount": len(candidate_predictions),
                "predictions": candidate_predictions,
                "diagnosticStatus": diagnostic_status(candidate, candidate_predictions),
            }
        )
    return {
        "schemaVersion": 1,
        "modelId": model_id,
        "modelSha256": model_sha256,
        "confidenceThreshold": confidence,
        "note": "Unlabeled candidate diagnosis only. Counts are model predictions, not accuracy metrics.",
        "sampleCount": len(candidate_results),
        "predictionCount": sum(item["predictionCount"] for item in candidate_results),
        "byClass": {class_name: class_counts.get(class_name, 0) for class_name in PHASE_ONE_CLASSES},
        "candidates": candidate_results,
    }


def diagnostic_status(
    candidate: dict[str, Any],
    predictions: list[dict[str, Any]],
) -> str:
    if not predictions:
        return "no-predictions"
    if "negative" in candidate.get("intendedUse", ""):
        return "predicted-on-negative-candidate"
    expected = set(candidate.get("expectedClassesToInspect", []))
    predicted = {prediction["className"] for prediction in predictions}
    if predicted & expected:
        return "candidate-has-expected-prediction"
    return "candidate-has-unexpected-prediction"


def render_prediction_overlay(
    source: Path,
    target: Path,
    predictions: list[dict[str, Any]],
) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as opened:
        image = opened.convert("RGB")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    for prediction in predictions:
        left, top, right, bottom = [float(value) for value in prediction["xyxy"]]
        class_name = prediction["className"]
        color = CLASS_COLORS.get(class_name, "#6a1b9a")
        draw.rectangle((left, top, right, bottom), outline=color, width=4)
        label = f"{class_name} {float(prediction['confidence']):.2f}"
        text_box = draw.textbbox((left, top), label, font=font)
        text_width = text_box[2] - text_box[0]
        text_height = text_box[3] - text_box[1]
        label_top = max(0, top - text_height - 6)
        draw.rectangle(
            (left, label_top, left + text_width + 8, label_top + text_height + 6),
            fill=color,
        )
        draw.text((left + 4, label_top + 3), label, fill="white", font=font)
    image.save(target)


def report_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Public Vision Candidate Diagnosis",
        "",
        "This is an unlabeled candidate diagnosis. It reports current-model predictions only, not precision, recall or mAP.",
        "",
        f"- Model: `{report['modelId']}`",
        f"- Confidence threshold: `{report['confidenceThreshold']}`",
        f"- Samples: `{report['sampleCount']}`",
        f"- Predictions: `{report['predictionCount']}`",
        "",
        "| Class | Prediction count |",
        "|---|---:|",
    ]
    for class_name, count in report["byClass"].items():
        lines.append(f"| `{class_name}` | {count} |")
    lines.extend(["", "| Candidate | Use | Status | Predictions | Overlay |", "|---|---|---|---:|---|"])
    for candidate in report["candidates"]:
        overlay = _markdown_overlay_path(candidate["overlayImage"])
        lines.append(
            "| "
            + " | ".join(
                [
                    f"`{candidate['id']}`",
                    candidate["intendedUse"],
                    candidate["diagnosticStatus"],
                    str(candidate["predictionCount"]),
                    f"[image]({overlay})",
                ]
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)


def diagnose_candidates(
    *,
    root: Path,
    model_path: Path,
    output_dir: Path,
    confidence: float,
) -> dict[str, Any]:
    annotation_path = root / "annotation-candidates.json"
    annotation = json.loads(annotation_path.read_text(encoding="utf-8"))
    predictions, model_id, model_sha256 = run_model_predictions(
        annotation=annotation,
        root=root,
        model_path=model_path,
        confidence=confidence,
    )
    report = build_diagnostic_report(
        annotation,
        predictions,
        root=root,
        overlay_dir=output_dir / "overlays",
        model_id=model_id,
        model_sha256=model_sha256,
        confidence=confidence,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "diagnosis.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (output_dir / "diagnosis.md").write_text(report_markdown(report), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run unlabeled YOLO diagnostics on prepared public vision candidates."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(".run/vision-candidates"),
    )
    parser.add_argument(
        "--model",
        type=Path,
        default=Path("models/shipcad-yolov8n-phase1.pt"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(".run/vision-candidates/diagnosis"),
    )
    parser.add_argument("--confidence", type=float, default=0.25)
    args = parser.parse_args()
    if not 0 < args.confidence < 1:
        parser.error("--confidence must be between 0 and 1")
    root = repository_path(args.root, "candidate root")
    model_path = repository_path(args.model, "model")
    output_dir = repository_path(args.output, "diagnosis output")
    if not model_path.is_file():
        raise RuntimeError(f"model does not exist: {model_path}")
    report = diagnose_candidates(
        root=root,
        model_path=model_path,
        output_dir=output_dir,
        confidence=args.confidence,
    )
    print(
        "Public vision candidate diagnosis: "
        f"{report['sampleCount']} samples, {report['predictionCount']} predictions; "
        f"report={output_dir / 'diagnosis.md'}"
    )
    return 0


def repository_path(path: Path, description: str) -> Path:
    resolved = (ROOT / path).resolve() if not path.is_absolute() else path.resolve()
    if resolved != ROOT and ROOT not in resolved.parents:
        raise ValueError(f"{description} must stay inside the repository")
    return resolved


def _relative_to(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _markdown_overlay_path(path: str) -> str:
    prefix = "diagnosis/"
    if path.startswith(prefix):
        return path[len(prefix):]
    return path


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as exc:
        print(f"Public vision candidate diagnosis failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
