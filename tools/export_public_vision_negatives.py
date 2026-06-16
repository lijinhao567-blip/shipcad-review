from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def export_reviewed_negatives(*, root: Path, output_root: Path) -> dict[str, Any]:
    annotation_path = root / "annotation-candidates.json"
    diagnosis_path = root / "diagnosis" / "diagnosis.json"
    annotation = json.loads(annotation_path.read_text(encoding="utf-8"))
    diagnosis = json.loads(diagnosis_path.read_text(encoding="utf-8"))
    diagnosis_by_id = {
        candidate["id"]: candidate
        for candidate in diagnosis.get("candidates", [])
        if isinstance(candidate, dict) and isinstance(candidate.get("id"), str)
    }

    image_dir = output_root / "images" / "test"
    label_dir = output_root / "labels" / "test"
    image_dir.mkdir(parents=True, exist_ok=True)
    label_dir.mkdir(parents=True, exist_ok=True)

    samples: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for candidate in annotation.get("candidates", []):
        candidate_id = candidate["id"]
        diagnostic = diagnosis_by_id.get(candidate_id, {})
        if not is_reviewable_negative(candidate, diagnostic):
            skipped.append(
                {
                    "id": candidate_id,
                    "reason": diagnostic.get("diagnosticStatus", "not-reviewable-negative"),
                    "predictionCount": diagnostic.get("predictionCount"),
                }
            )
            continue
        source_image = root / candidate["imageFile"]
        target_image = image_dir / f"{candidate_id}{source_image.suffix.lower()}"
        target_label = label_dir / f"{candidate_id}.txt"
        shutil.copy2(source_image, target_image)
        target_label.write_text("", encoding="utf-8")
        samples.append(
            {
                "id": candidate_id,
                "image": target_image.relative_to(output_root).as_posix(),
                "label": target_label.relative_to(output_root).as_posix(),
                "split": "test",
                "sourceType": "public",
                "source": candidate["sourceTitle"],
                "sourceUrl": candidate["sourceUrl"],
                "license": candidate["license"],
                "licenseUrl": candidate["licenseUrl"],
                "publicReleaseApproved": True,
                "annotationStatus": "reviewed-negative",
                "reviewBasis": diagnostic.get("diagnosticStatus", "manual-negative-review"),
                "expectedClassesInspected": candidate.get("expectedClassesToInspect", []),
                "groupId": candidate_id,
                "sha256": file_sha256(target_image),
            }
        )

    report = {
        "schemaVersion": 1,
        "sourceRoot": _relative_to(root, ROOT),
        "outputRoot": _relative_to(output_root, ROOT),
        "note": "Reviewed negative samples contain empty YOLO label files and are not sufficient to train positive symbol detection by themselves.",
        "exportedCount": len(samples),
        "skippedCount": len(skipped),
        "samples": samples,
        "skipped": skipped,
    }
    (output_root / "manifest.json").write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "datasetVersion": "0.1.0-negative-review",
                "purpose": "Reviewed public negative samples for YOLO false-positive control.",
                "samples": samples,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (output_root / "review-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (output_root / "review-report.md").write_text(
        report_markdown(report),
        encoding="utf-8",
    )
    return report


def is_reviewable_negative(candidate: dict[str, Any], diagnostic: dict[str, Any]) -> bool:
    if int(diagnostic.get("predictionCount") or 0) != 0:
        return False
    status = diagnostic.get("diagnosticStatus")
    intended_use = candidate.get("intendedUse", "")
    return status == "no-predictions" or "negative" in intended_use


def report_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Reviewed Public Vision Negatives",
        "",
        "These samples have empty YOLO labels and are intended for false-positive control. They are not positive symbol annotations.",
        "",
        f"- Exported: `{report['exportedCount']}`",
        f"- Skipped: `{report['skippedCount']}`",
        "",
        "| Sample | Source | Basis | Label |",
        "|---|---|---|---|",
    ]
    for sample in report["samples"]:
        lines.append(
            f"| `{sample['id']}` | {sample['source']} | {sample['reviewBasis']} | `{sample['label']}` |"
        )
    if report["skipped"]:
        lines.extend(["", "## Skipped", "", "| Sample | Reason | Predictions |", "|---|---|---:|"])
        for skipped in report["skipped"]:
            lines.append(
                f"| `{skipped['id']}` | {skipped['reason']} | {skipped.get('predictionCount', '')} |"
            )
    lines.append("")
    return "\n".join(lines)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export reviewed public YOLO negative samples from candidate diagnosis artifacts."
    )
    parser.add_argument("--root", type=Path, default=Path(".run/vision-candidates"))
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(".run/vision-reviewed-negatives"),
    )
    args = parser.parse_args()
    root = repository_path(args.root, "candidate root")
    output_root = repository_path(args.output, "negative output")
    report = export_reviewed_negatives(root=root, output_root=output_root)
    print(
        "Reviewed public vision negatives: "
        f"{report['exportedCount']} exported, {report['skippedCount']} skipped; "
        f"report={output_root / 'review-report.md'}"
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


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as exc:
        print(f"Reviewed public vision negative export failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
