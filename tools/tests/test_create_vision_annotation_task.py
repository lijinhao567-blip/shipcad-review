import json
from pathlib import Path

from PIL import Image

from tools.vision.create_vision_annotation_task import create_annotation_task


def test_creates_annotation_task_manifest_and_index(tmp_path: Path) -> None:
    root = tmp_path / "candidates"
    (root / "images").mkdir(parents=True)
    Image.new("RGB", (160, 100), "white").save(root / "images" / "candidate.png")
    (root / "annotation-candidates.json").write_text(
        json.dumps(
            {
                "candidates": [
                    {
                        "id": "candidate",
                        "sourceTitle": "Candidate drawing",
                        "sourceUrl": "https://example.invalid/candidate.dxf",
                        "license": "MIT",
                        "licenseUrl": "https://example.invalid/LICENSE",
                        "imageFile": "images/candidate.png",
                        "expectedClassesToInspect": [
                            "welding_symbol",
                            "section_marker",
                        ],
                        "intendedUse": "annotation-candidate",
                        "riskNotes": "Needs manual review.",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    output = tmp_path / "task"

    report = create_annotation_task(candidate_root=root, output_root=output)

    assert report["taskImageCount"] == 1
    assert report["requiresHumanPositiveReview"] is True
    assert (output / "images" / "candidate.png").is_file()
    assert (output / "annotation-task.json").is_file()
    assert (output / "index.md").is_file()
    task = json.loads((output / "annotation-task.json").read_text(encoding="utf-8"))
    assert task["classes"][0]["name"] == "welding_symbol"
    assert task["images"][0]["expectedClassesToInspect"] == [
        "welding_symbol",
        "section_marker",
    ]
    assert task["exportFormat"]["type"] == "YOLO detection"
    assert "Do not label ordinary structure lines." in (
        output / "index.md"
    ).read_text(encoding="utf-8")


def test_skips_negative_only_candidates_by_default(tmp_path: Path) -> None:
    root = tmp_path / "candidates"
    (root / "images").mkdir(parents=True)
    Image.new("RGB", (160, 100), "white").save(root / "images" / "negative.png")
    (root / "annotation-candidates.json").write_text(
        json.dumps(
            {
                "candidates": [
                    {
                        "id": "negative",
                        "sourceTitle": "Negative drawing",
                        "sourceUrl": "https://example.invalid/negative.dxf",
                        "license": "MIT",
                        "licenseUrl": "https://example.invalid/LICENSE",
                        "imageFile": "images/negative.png",
                        "expectedClassesToInspect": ["dimension_marker"],
                        "intendedUse": "negative-evaluation-candidate",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    report = create_annotation_task(candidate_root=root, output_root=tmp_path / "task")

    assert report["taskImageCount"] == 0
    assert report["skipped"][0]["id"] == "negative"
