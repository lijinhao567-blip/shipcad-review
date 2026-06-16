import json
from pathlib import Path

from tools.vision_dataset.config import load_generation_config


def test_positive_boost_config_is_small_and_phase_one_complete() -> None:
    config = load_generation_config(Path("datasets/vision/positive_boost_generation.json"))

    assert config["sourceCount"] == 30
    assert sum(config["splitSourceCounts"].values()) == 30
    assert config["minimumObservationsPerClass"] == 120
    assert config["classNames"] == [
        "welding_symbol",
        "section_marker",
        "title_block",
        "revision_block",
    ]


def test_positive_boost_generation_script_is_documented() -> None:
    script = Path("deploy/run-vision-positive-boost-smoke.ps1")

    assert script.is_file()
    text = script.read_text(encoding="utf-8")
    assert "positive_boost_generation.json" in text
    assert "validate_vision_dataset.py" in text
