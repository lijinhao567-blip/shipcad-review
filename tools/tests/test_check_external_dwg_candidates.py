from pathlib import Path

import pytest

from tools.checks.check_external_dwg_candidates import resolve_cache_path, validate_manifest, validate_parser_expectations


def test_resolve_cache_path_rejects_traversal(tmp_path: Path):
    with pytest.raises(ValueError, match="escapes cache directory"):
        resolve_cache_path(tmp_path, "../outside.dwg")


def test_manifest_requires_pinned_remote_cache_metadata():
    payload = {
        "storagePolicy": "wrong",
        "tooling": {"converter": "unknown"},
        "samples": [
            {
                "id": "sample",
                "cacheFile": "sample.dwg",
                "sourceCommit": "main",
                "sourceUrl": "https://raw.githubusercontent.com/example/repo/main/sample.dwg",
                "repositoryInclusion": "vendored",
                "license": "unknown",
                "fileSize": 0,
                "sha256": "bad",
                "parserExpectations": {},
            }
        ],
    }

    errors = validate_manifest(payload)

    assert "storagePolicy must declare remote-cache-only storage" in errors
    assert "tooling.converter must be LibreDWG dwg2dxf" in errors
    assert any("sourceCommit must be a 40-character" in error for error in errors)
    assert any("repositoryInclusion must be remote-cache-only" in error for error in errors)
    assert any("unsupported or unclear license" in error for error in errors)


def test_parser_expectations_validate_structure_and_text():
    summary = {
        "entityCount": 6,
        "layers": ["0", "Tavolo 1"],
        "typeCounts": {"LINE": 3, "TEXT": 1, "CIRCLE": 1, "LWPOLYLINE": 1},
        "texts": ["Jen teksto simpla, cxu ne?"],
        "bounds": {"minX": -50, "minY": -80, "maxX": 220, "maxY": 200},
    }
    expectations = {
        "minEntityCount": 6,
        "requiredLayers": ["Tavolo 1"],
        "requiredEntityTypes": ["LINE", "TEXT", "CIRCLE", "LWPOLYLINE"],
        "minTypeCounts": {"LINE": 3},
        "requiredTexts": ["teksto simpla"],
        "bounds": {"minWidth": 200, "minHeight": 200},
    }

    assert validate_parser_expectations("sample", summary, expectations) == []
