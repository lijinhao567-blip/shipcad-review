import json
from pathlib import Path

from tools.vision.summarize_vision_evaluation import build_summary


def test_builds_domain_separated_vision_summary(tmp_path: Path) -> None:
    metrics_root = tmp_path / "evaluation"
    (metrics_root / "synthetic-test").mkdir(parents=True)
    (metrics_root / "public-test").mkdir(parents=True)
    (metrics_root / "synthetic-test" / "metrics.json").write_text(
        json.dumps({
            "domain": "synthetic-test",
            "datasetManifestSha256": "a" * 64,
            "overall": {
                "metrics/precision(B)": 0.99,
                "metrics/recall(B)": 1.0,
                "metrics/mAP50(B)": 0.995,
                "metrics/mAP50-95(B)": 0.994,
            },
            "classes": {
                "title_block": {
                    "status": "measured",
                    "precision": 1.0,
                    "recall": 1.0,
                    "mAP50": 0.995,
                    "mAP50_95": 0.995,
                },
            },
        }),
        encoding="utf-8",
    )
    (metrics_root / "public-test" / "metrics.json").write_text(
        json.dumps({
            "domain": "public-test",
            "datasetManifestSha256": "b" * 64,
            "overall": {
                "metrics/precision(B)": 0.0,
                "metrics/recall(B)": 0.0,
                "metrics/mAP50(B)": 0.0,
                "metrics/mAP50-95(B)": 0.0,
            },
            "classes": {
                "title_block": {
                    "status": "measured",
                    "precision": 0.0,
                    "recall": 0.0,
                    "mAP50": 0.0,
                    "mAP50_95": 0.0,
                },
                "welding_symbol": {
                    "status": "not_measured",
                    "precision": None,
                    "recall": None,
                    "mAP50": None,
                    "mAP50_95": None,
                },
            },
        }),
        encoding="utf-8",
    )
    manifest = tmp_path / "public_manifest.json"
    manifest.write_text(
        json.dumps({
            "scope": "Independent public engineering-drawing test set.",
            "samples": [
                {
                    "id": "sample_1",
                    "sourceRepository": "https://github.com/example/project",
                    "license": "GPL-3.0-only",
                    "classesPresent": ["title_block"],
                },
                {
                    "id": "sample_2",
                    "sourceRepository": "https://github.com/example/project",
                    "license": "GPL-3.0-only",
                    "classesPresent": ["title_block"],
                },
            ],
        }),
        encoding="utf-8",
    )

    summary = build_summary(metrics_root, manifest)

    assert "合成数据" in summary
    assert "公开测试数据" in summary
    assert "https://github.com/example/project" in summary
    assert "GPL-3.0-only" in summary
    assert "public-test" in summary
    assert "0.0000" in summary
    assert "不能混合成一个总体准确率" in summary
