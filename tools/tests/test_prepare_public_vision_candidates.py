import hashlib
import json
from pathlib import Path

import ezdxf
import pytest

from tools.datasets.prepare_public_vision_candidates import (
    build_annotation_candidates,
    prepare_candidates,
    resolve_child_path,
)


def make_dxf(path: Path) -> str:
    document = ezdxf.new("R2010")
    msp = document.modelspace()
    msp.add_line((0, 0), (100, 0))
    msp.add_line((100, 0), (100, 50))
    msp.add_line((100, 50), (0, 50))
    msp.add_line((0, 50), (0, 0))
    msp.add_text("REV A", dxfattribs={"height": 3}).set_placement((5, 5))
    path.parent.mkdir(parents=True, exist_ok=True)
    document.saveas(path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def candidate_manifest(source_url: str) -> dict:
    return {
        "schemaVersion": 1,
        "datasetVersion": "0.1.0",
        "storagePolicy": "Third-party CAD files are not vendored.",
        "candidates": [
            {
                "id": "sample_candidate",
                "sourceTitle": "Sample candidate",
                "sourceRepository": "https://github.com/example/project",
                "sourcePath": "drawings/sample.dxf",
                "sourceUrl": source_url,
                "sourcePage": "https://github.com/example/project/blob/0123456789abcdef0123456789abcdef01234567/drawings/sample.dxf",
                "revision": "0123456789abcdef0123456789abcdef01234567",
                "format": "dxf",
                "license": "MIT",
                "licenseUrl": "https://github.com/example/project/blob/0123456789abcdef0123456789abcdef01234567/LICENSE",
                "redistribution": "manifest-only",
                "status": "candidate-unreviewed",
                "intendedUse": "annotation-candidate",
                "expectedClassesToInspect": ["text_region", "dimension_marker"],
                "inclusionReason": "A small deterministic CAD file for candidate preparation.",
                "riskNotes": "Synthetic local test data only, not a real public CAD sample.",
                "nextAction": "Render and inspect expected classes before annotation.",
            }
        ],
    }


def test_resolve_child_path_rejects_traversal(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="escapes output directory"):
        resolve_child_path(tmp_path, "../outside.dxf")


def test_builds_annotation_candidate_records(tmp_path: Path) -> None:
    source = tmp_path / "sources" / "sample.dxf"
    image = tmp_path / "images" / "sample_candidate.png"
    metadata = {"modelBounds": {"minX": 0, "minY": 0, "maxX": 100, "maxY": 50}}
    candidate = candidate_manifest("https://example.invalid/sample.dxf")["candidates"][0]

    records = build_annotation_candidates(
        [
            {
                "candidate": candidate,
                "sourceFile": source,
                "imageFile": image,
                "sha256": "a" * 64,
                "renderMetadata": metadata,
            }
        ],
        tmp_path,
    )

    assert records[0]["id"] == "sample_candidate"
    assert records[0]["sourceFile"] == "sources/sample.dxf"
    assert records[0]["imageFile"] == "images/sample_candidate.png"
    assert records[0]["status"] == "needs-human-review"
    assert records[0]["expectedClassesToInspect"] == ["text_region", "dimension_marker"]
    assert records[0]["labelFileSuggestion"] == "labels/sample_candidate.txt"


def test_prepare_candidates_downloads_renders_and_writes_report(tmp_path: Path) -> None:
    fixture = tmp_path / "fixture.dxf"
    expected_hash = make_dxf(fixture)
    source_url = "https://raw.githubusercontent.com/example/project/0123456789abcdef0123456789abcdef01234567/drawings/sample.dxf"
    manifest = candidate_manifest(source_url)
    manifest["candidates"][0]["expectedSha256"] = expected_hash
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    output_root = tmp_path / "out"

    def fake_download(url: str, target: Path) -> None:
        assert url == source_url
        target.write_bytes(fixture.read_bytes())

    report = prepare_candidates(
        manifest_path=manifest_path,
        output_root=output_root,
        download=fake_download,
    )

    assert report["preparedCount"] == 1
    assert (output_root / "sources" / "sample_candidate.dxf").is_file()
    assert (output_root / "images" / "sample_candidate.png").is_file()
    annotation = json.loads(
        (output_root / "annotation-candidates.json").read_text(encoding="utf-8")
    )
    assert annotation["candidates"][0]["sha256"] == expected_hash
    assert annotation["candidates"][0]["sourceUrl"] == source_url
