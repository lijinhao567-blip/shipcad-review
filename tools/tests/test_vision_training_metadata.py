from pathlib import Path

from tools.vision_training.metadata import build_run_metadata


def test_run_metadata_contains_reproducibility_fields(tmp_path):
    dataset_manifest = tmp_path / "manifest.json"
    dataset_manifest.write_text(
        '{"datasetVersion":"0.2.0"}',
        encoding="utf-8",
    )
    weights = tmp_path / "yolov8n.pt"
    weights.write_bytes(b"weights")

    result = build_run_metadata(
        baseline_id="shipcad-yolov8n-phase1",
        dataset_manifest=dataset_manifest,
        base_weights=weights,
        effective_batch_size=8,
        environment={"gpu": {"name": "test", "memoryMiB": 6144}},
    )

    assert len(result["datasetManifestSha256"]) == 64
    assert len(result["baseWeightsSha256"]) == 64
    assert result["datasetVersion"] == "0.2.0"
    assert result["effectiveBatchSize"] == 8
    assert result["environment"]["gpu"]["memoryMiB"] == 6144
