from tools.datasets.validate_public_vision_candidates import validate_candidate_manifest


def complete_candidate(**overrides):
    candidate = {
        "id": "candidate-1",
        "sourceTitle": "Candidate drawing",
        "sourceRepository": "https://github.com/example/project",
        "sourcePath": "drawings/sample.dxf",
        "sourceUrl": "https://raw.githubusercontent.com/example/project/0123456789abcdef0123456789abcdef01234567/drawings/sample.dxf",
        "sourcePage": "https://github.com/example/project/blob/0123456789abcdef0123456789abcdef01234567/drawings/sample.dxf",
        "revision": "0123456789abcdef0123456789abcdef01234567",
        "format": "dxf",
        "license": "MIT",
        "licenseUrl": "https://github.com/example/project/blob/0123456789abcdef0123456789abcdef01234567/LICENSE",
        "redistribution": "manifest-only",
        "status": "candidate-unreviewed",
        "intendedUse": "annotation-candidate",
        "expectedClassesToInspect": ["title_block", "revision_block"],
        "inclusionReason": "Contains a conventional engineering drawing layout.",
        "riskNotes": "Not ship-domain; requires manual review before use.",
        "nextAction": "Render, inspect and annotate if symbols are visible.",
    }
    candidate.update(overrides)
    return candidate


def test_accepts_manifest_only_unreviewed_candidate():
    errors = validate_candidate_manifest(
        {
            "schemaVersion": 1,
            "datasetVersion": "0.1.0",
            "storagePolicy": "Third-party CAD files are not vendored.",
            "candidates": [complete_candidate()],
        }
    )

    assert errors == []


def test_rejects_mutable_unlicensed_or_reviewed_candidate():
    errors = validate_candidate_manifest(
        {
            "schemaVersion": 1,
            "datasetVersion": "0.1.0",
            "storagePolicy": "wrong",
            "candidates": [
                complete_candidate(
                    sourceUrl="https://raw.githubusercontent.com/example/project/main/drawings/sample.dxf",
                    revision="main",
                    license="unknown",
                    licenseUrl="",
                    redistribution="redistributable",
                    status="reviewed",
                    expectedClassesToInspect=[],
                )
            ],
        }
    )

    assert any("storagePolicy" in error for error in errors)
    assert any("sourceUrl" in error for error in errors)
    assert any("revision" in error for error in errors)
    assert any("license" in error for error in errors)
    assert any("redistribution" in error for error in errors)
    assert any("status" in error for error in errors)
    assert any("expectedClassesToInspect" in error for error in errors)


def test_rejects_duplicate_candidate_ids():
    candidate = complete_candidate(id="duplicated")
    errors = validate_candidate_manifest(
        {
            "schemaVersion": 1,
            "datasetVersion": "0.1.0",
            "storagePolicy": "Third-party CAD files are not vendored.",
            "candidates": [candidate, complete_candidate(id="duplicated")],
        }
    )

    assert any("duplicated" in error for error in errors)
