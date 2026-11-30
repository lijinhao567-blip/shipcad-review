import json
from pathlib import Path

from PIL import Image

from tools.vision.diagnose_public_vision_candidates import (
    build_diagnostic_report,
    report_markdown,
    render_prediction_overlay,
)


def test_builds_unlabeled_candidate_diagnostic_report(tmp_path: Path) -> None:
    image = tmp_path / "images" / "sample.png"
    image.parent.mkdir(parents=True)
    Image.new("RGB", (200, 100), "white").save(image)
    annotation = {
        "candidates": [
            {
                "id": "sample",
                "imageFile": "images/sample.png",
                "expectedClassesToInspect": ["section_marker"],
                "intendedUse": "negative-evaluation-candidate",
                "license": "MIT",
                "sourceUrl": "https://example.invalid/sample.dxf",
            }
        ]
    }
    predictions = {
        "sample": [
            {
                "classId": 2,
                "className": "title_block",
                "confidence": 0.82,
                "xyxy": [10, 15, 80, 40],
                "inferencePath": "full",
            }
        ]
    }

    report = build_diagnostic_report(
        annotation,
        predictions,
        root=tmp_path,
        overlay_dir=tmp_path / "overlays",
        model_id="test-model",
        model_sha256="a" * 64,
        confidence=0.25,
    )

    assert report["sampleCount"] == 1
    assert report["predictionCount"] == 1
    assert report["byClass"]["title_block"] == 1
    assert report["candidates"][0]["diagnosticStatus"] == "predicted-on-negative-candidate"
    assert report["candidates"][0]["overlayImage"] == "overlays/sample.png"
    assert (tmp_path / "overlays" / "sample.png").is_file()
    assert "[image](overlays/sample.png)" in report_markdown(report)


def test_render_prediction_overlay_draws_nonblank_box(tmp_path: Path) -> None:
    source = tmp_path / "source.png"
    target = tmp_path / "target.png"
    Image.new("RGB", (120, 80), "white").save(source)

    render_prediction_overlay(
        source,
        target,
        [
            {
                "className": "welding_symbol",
                "confidence": 0.9,
                "xyxy": [10, 10, 60, 40],
            }
        ],
    )

    assert target.is_file()
    assert target.stat().st_size > source.stat().st_size
