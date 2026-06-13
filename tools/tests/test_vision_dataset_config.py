from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.vision_dataset.config import load_generation_config


def test_loads_standard_generation_config() -> None:
    config = load_generation_config(Path("datasets/vision/generation.json"))

    assert config["sourceCount"] == 200
    assert config["splitSourceCounts"] == {"train": 140, "val": 30, "test": 30}
    assert config["render"]["variantsPerSource"] == 4
    assert config["minimumObservationsPerClass"] == 800


def test_rejects_split_count_mismatch(tmp_path: Path) -> None:
    source = json.loads(Path("datasets/vision/generation.json").read_text(encoding="utf-8"))
    source["sourceCount"] = 10
    source["splitSourceCounts"] = {"train": 7, "val": 2, "test": 2}
    path = tmp_path / "generation.json"
    path.write_text(json.dumps(source), encoding="utf-8")

    with pytest.raises(ValueError, match="split counts must equal sourceCount"):
        load_generation_config(path)


def test_rejects_changed_phase_one_class_order(tmp_path: Path) -> None:
    source = json.loads(Path("datasets/vision/generation.json").read_text(encoding="utf-8"))
    source["classNames"][0:2] = ["section_marker", "welding_symbol"]
    path = tmp_path / "generation.json"
    path.write_text(json.dumps(source), encoding="utf-8")

    with pytest.raises(ValueError, match="generation configuration"):
        load_generation_config(path)
