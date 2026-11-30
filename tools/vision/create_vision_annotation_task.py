from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


PHASE_ONE_CLASSES = [
    {
        "id": 0,
        "name": "welding_symbol",
        "labelRule": "Mark the full visible welding symbol or symbol group only when geometry is unambiguous.",
    },
    {
        "id": 1,
        "name": "section_marker",
        "labelRule": "Mark only clear section indicators, arrows, or section references with visible geometry.",
    },
    {
        "id": 2,
        "name": "title_block",
        "labelRule": "Mark the full title-block rectangle when the drawing title frame is visible.",
    },
    {
        "id": 3,
        "name": "revision_block",
        "labelRule": "Mark the full revision block or revision record area when the revision table is visible.",
    },
]


def create_annotation_task(
    *,
    candidate_root: Path,
    output_root: Path,
) -> dict[str, Any]:
    annotation_path = candidate_root / "annotation-candidates.json"
    annotation = json.loads(annotation_path.read_text(encoding="utf-8"))
    output_root.mkdir(parents=True, exist_ok=True)
    image_dir = output_root / "images"
    image_dir.mkdir(parents=True, exist_ok=True)

    task_images: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for candidate in annotation.get("candidates", []):
        if not is_positive_annotation_candidate(candidate):
            skipped.append(
                {
                    "id": candidate["id"],
                    "reason": "negative-evaluation-candidate",
                    "intendedUse": candidate.get("intendedUse"),
                }
            )
            continue
        source_image = candidate_root / candidate["imageFile"]
        target_image = image_dir / f"{candidate['id']}{source_image.suffix.lower()}"
        shutil.copy2(source_image, target_image)
        task_images.append(
            {
                "id": candidate["id"],
                "sourceTitle": candidate["sourceTitle"],
                "sourceUrl": candidate["sourceUrl"],
                "license": candidate["license"],
                "licenseUrl": candidate["licenseUrl"],
                "image": target_image.relative_to(output_root).as_posix(),
                "expectedClassesToInspect": candidate.get("expectedClassesToInspect", []),
                "taskNotes": candidate.get("riskNotes", ""),
                "annotationStatus": "needs-human-positive-review",
            }
        )

    task = {
        "schemaVersion": 1,
        "datasetVersion": "0.1.0",
        "taskType": "phase-1-positive-annotation-prep",
        "requiresHumanPositiveReview": any(
            item["intendedUse"] == "annotation-candidate"
            for item in annotation.get("candidates", [])
        ),
        "classes": PHASE_ONE_CLASSES,
        "images": task_images,
        "skipped": skipped,
        "exportFormat": {
            "type": "YOLO detection",
            "labelEncoding": "class_id x_center y_center width height",
            "outputSubdirs": ["images", "labels"],
        },
    }
    (output_root / "annotation-task.json").write_text(
        json.dumps(task, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (output_root / "index.md").write_text(task_markdown(task), encoding="utf-8")
    return {
        "taskImageCount": len(task_images),
        "skipped": skipped,
        "requiresHumanPositiveReview": task["requiresHumanPositiveReview"],
    }


def is_positive_annotation_candidate(candidate: dict[str, Any]) -> bool:
    intended_use = candidate.get("intendedUse", "")
    return intended_use == "annotation-candidate"


def task_markdown(task: dict[str, Any]) -> str:
    lines = [
        "# YOLO Phase 1 Annotation Task",
        "",
        "This package prepares review images for human positive annotation. Negative candidates are skipped by default.",
        "",
        f"- Requires human positive review: `{task['requiresHumanPositiveReview']}`",
        "",
        "## Classes",
        "",
        "| ID | Name | Rule |",
        "|---:|---|---|",
    ]
    for class_item in task["classes"]:
        lines.append(
            f"| {class_item['id']} | `{class_item['name']}` | {class_item['labelRule']} |"
        )
    lines.extend(
        [
            "",
            "## Labeling rules",
            "",
            "- Label visible geometry only; do not infer a class from text meaning alone.",
            "- Do not label ordinary structure lines.",
            "- Title and revision blocks should cover the complete rectangular region.",
            "- Skip incomplete or ambiguous objects near image boundaries.",
            "",
            "## Export format",
            "",
            "- YOLO detection text labels",
            "- Empty label files are reserved for reviewed negatives, not positive annotation",
            "",
            "## Images",
            "",
            "| ID | Image | Classes to inspect |",
            "|---|---|---|",
        ]
    )
    for item in task["images"]:
        lines.append(
            f"| `{item['id']}` | `{item['image']}` | {', '.join(item['expectedClassesToInspect'])} |"
        )
    if task["skipped"]:
        lines.extend(["", "## Skipped", "", "| ID | Reason |", "|---|---|"])
        for skipped in task["skipped"]:
            lines.append(f"| `{skipped['id']}` | {skipped['reason']} |")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create a human positive annotation task package from public vision candidates."
    )
    parser.add_argument("--candidate-root", type=Path, default=Path(".run/vision-candidates"))
    parser.add_argument("--output", type=Path, default=Path(".run/vision-annotation-task"))
    args = parser.parse_args()
    candidate_root = repository_path(args.candidate_root, "candidate root")
    output_root = repository_path(args.output, "annotation task output")
    report = create_annotation_task(candidate_root=candidate_root, output_root=output_root)
    print(
        "Vision annotation task prepared: "
        f"{report['taskImageCount']} images, {len(report['skipped'])} skipped; "
        f"report={output_root / 'index.md'}"
    )
    return 0


def repository_path(path: Path, description: str) -> Path:
    resolved = (ROOT / path).resolve() if not path.is_absolute() else path.resolve()
    if resolved != ROOT and ROOT not in resolved.parents:
        raise ValueError(f"{description} must stay inside the repository")
    return resolved


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as exc:
        print(f"Vision annotation task preparation failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
