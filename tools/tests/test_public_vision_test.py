import ezdxf
import pytest

from tools.datasets.build_public_vision_test import (
    title_block_boxes,
    yolo_label_line,
)
from tools.datasets.validate_public_vision_test import validate_public_manifest


def complete_sample(**overrides):
    sample = {
        "id": "sample-1",
        "sourceGroup": "public-repository-a",
        "sourceUrl": "https://example.invalid/commit/file.dxf",
        "revision": "0123456789abcdef",
        "sha256": "a" * 64,
        "license": "MIT",
        "licenseUrl": "https://example.invalid/LICENSE",
        "annotationStatus": "reviewed",
        "redistribution": "manifest-only",
        "sourceFile": "sources/sample-1.dxf",
        "image": "images/test/sample-1.png",
        "label": "labels/test/sample-1.txt",
    }
    sample.update(overrides)
    return sample


def test_rejects_mutable_or_unlicensed_source():
    errors = validate_public_manifest(
        {
            "frozen": True,
            "samples": [
                complete_sample(
                    sourceUrl="https://example.invalid/latest.dxf",
                    revision="",
                    sha256="",
                    license="unknown",
                    licenseUrl="",
                )
            ],
        }
    )

    assert errors


def test_accepts_complete_frozen_entry():
    errors = validate_public_manifest(
        {
            "frozen": True,
            "samples": [complete_sample()],
        }
    )

    assert errors == []


def test_final_manifest_requires_twenty_to_thirty_samples():
    errors = validate_public_manifest(
        {
            "frozen": True,
            "samples": [complete_sample()],
        },
        require_final_count=True,
    )

    assert any("20-30" in error for error in errors)


def test_rejects_source_group_used_by_synthetic_dataset():
    errors = validate_public_manifest(
        {
            "frozen": True,
            "samples": [complete_sample(sourceGroup="vision-source-0001")],
        },
        synthetic_source_groups={"vision-source-0001"},
    )

    assert any("synthetic" in error for error in errors)


def test_rejects_ambiguous_or_redistribution_unknown_annotation():
    errors = validate_public_manifest(
        {
            "frozen": True,
            "samples": [
                complete_sample(
                    annotationStatus="ambiguous",
                    redistribution="unknown",
                )
            ],
        }
    )

    assert any("annotationStatus" in error for error in errors)
    assert any("redistribution" in error for error in errors)


def test_maps_title_block_extents_to_rendered_pixels(tmp_path):
    source = tmp_path / "drawing.dxf"
    document = ezdxf.new("R2010")
    block = document.blocks.new("ISO_TITLEBLOCK")
    block.add_lwpolyline(
        [(0, 0), (20, 0), (20, 10), (0, 10)],
        close=True,
    )
    document.modelspace().add_blockref("ISO_TITLEBLOCK", (80, 5))
    document.saveas(source)

    boxes = title_block_boxes(
        source,
        {
            "modelBounds": {
                "minX": 0,
                "minY": 0,
                "maxX": 100,
                "maxY": 50,
            },
            "rasterBounds": {
                "minX": 0,
                "minY": 0,
                "maxX": 1000,
                "maxY": 500,
            },
        },
        image_width=1000,
        image_height=500,
    )

    assert boxes == [(800.0, 350.0, 1000.0, 450.0)]


def test_converts_pixel_box_to_yolo_label():
    line = yolo_label_line(
        class_id=2,
        box=(800.0, 350.0, 1000.0, 450.0),
        image_width=1000,
        image_height=500,
    )

    assert line == "2 0.90000000 0.80000000 0.20000000 0.20000000"


def test_requires_an_explicit_title_block(tmp_path):
    source = tmp_path / "drawing.dxf"
    document = ezdxf.new("R2010")
    document.modelspace().add_line((0, 0), (10, 10))
    document.saveas(source)

    with pytest.raises(ValueError, match="ISO_TITLEBLOCK"):
        title_block_boxes(
            source,
            {
                "modelBounds": {
                    "minX": 0,
                    "minY": 0,
                    "maxX": 10,
                    "maxY": 10,
                },
                "rasterBounds": {
                    "minX": 0,
                    "minY": 0,
                    "maxX": 100,
                    "maxY": 100,
                },
            },
            image_width=100,
            image_height=100,
        )
