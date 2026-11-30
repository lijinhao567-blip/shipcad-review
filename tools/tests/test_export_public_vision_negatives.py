import json
from pathlib import Path

from PIL import Image

from tools.datasets.export_public_vision_negatives import export_reviewed_negatives


def test_exports_reviewed_negative_samples_with_empty_labels(tmp_path: Path) -> None:
    root = tmp_path / "candidates"
    (root / "images").mkdir(parents=True)
    Image.new("RGB", (120, 80), "white").save(root / "images" / "negative.png")
    annotation = {
        "candidates": [
            {
                "id": "negative_sample",
                "sourceTitle": "Negative sample",
                "sourceUrl": "https://example.invalid/negative.dxf",
                "license": "MIT",
                "licenseUrl": "https://example.invalid/LICENSE",
                "imageFile": "images/negative.png",
                "expectedClassesToInspect": ["section_marker"],
                "intendedUse": "negative-evaluation-candidate",
            }
        ]
    }
    diagnosis = {
        "candidates": [
            {
                "id": "negative_sample",
                "diagnosticStatus": "no-predictions",
                "predictionCount": 0,
            }
        ]
    }
    (root / "annotation-candidates.json").write_text(
        json.dumps(annotation),
        encoding="utf-8",
    )
    (root / "diagnosis").mkdir()
    (root / "diagnosis" / "diagnosis.json").write_text(
        json.dumps(diagnosis),
        encoding="utf-8",
    )
    output = tmp_path / "out"

    report = export_reviewed_negatives(root=root, output_root=output)

    assert report["exportedCount"] == 1
    assert (output / "images" / "test" / "negative_sample.png").is_file()
    assert (output / "labels" / "test" / "negative_sample.txt").read_text() == ""
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    sample = manifest["samples"][0]
    assert sample["annotationStatus"] == "reviewed-negative"
    assert sample["reviewBasis"] == "no-predictions"
    assert sample["label"] == "labels/test/negative_sample.txt"


def test_does_not_export_candidate_with_predictions(tmp_path: Path) -> None:
    root = tmp_path / "candidates"
    (root / "images").mkdir(parents=True)
    Image.new("RGB", (120, 80), "white").save(root / "images" / "maybe.png")
    (root / "annotation-candidates.json").write_text(
        json.dumps(
            {
                "candidates": [
                    {
                        "id": "maybe_positive",
                        "sourceTitle": "Maybe positive",
                        "sourceUrl": "https://example.invalid/maybe.dxf",
                        "license": "MIT",
                        "licenseUrl": "https://example.invalid/LICENSE",
                        "imageFile": "images/maybe.png",
                        "expectedClassesToInspect": ["title_block"],
                        "intendedUse": "annotation-candidate",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    (root / "diagnosis").mkdir()
    (root / "diagnosis" / "diagnosis.json").write_text(
        json.dumps(
            {
                "candidates": [
                    {
                        "id": "maybe_positive",
                        "diagnosticStatus": "candidate-has-expected-prediction",
                        "predictionCount": 1,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    report = export_reviewed_negatives(root=root, output_root=tmp_path / "out")

    assert report["exportedCount"] == 0
    assert report["skipped"][0]["id"] == "maybe_positive"
