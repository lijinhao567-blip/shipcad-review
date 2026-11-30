from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from cad_worker.app.parser import parse_dxf
from tools.dataset_factory.bulkhead import generate_revision_pair
from tools.dataset_factory.validation import load_and_validate_scenario
from tools.datasets.generate_complex_dxf_dataset import sha256
from tools.datasets.validate_dataset_factory import validate_manifest


ROOT = Path(__file__).resolve().parents[2]
SCENARIO_PATH = ROOT / "datasets" / "factory" / "scenarios" / "bulkhead_revision_pair_001.json"


def copy_generated_factory(tmp_path: Path) -> Path:
    target = tmp_path / "datasets"
    shutil.copytree(ROOT / "datasets" / "factory", target / "factory")
    (target / "parser").mkdir(parents=True)
    shutil.copytree(ROOT / "datasets" / "parser" / "cases", target / "parser" / "cases")
    return target / "factory" / "manifest.json"


def test_revision_pair_generation_is_deterministic(tmp_path: Path) -> None:
    scenario = load_and_validate_scenario(SCENARIO_PATH)
    first_dir = tmp_path / "first"
    second_dir = tmp_path / "second"

    first_files = generate_revision_pair(scenario, first_dir)
    second_files = generate_revision_pair(scenario, second_dir)

    assert [path.name for path in first_files] == [
        "factory_bulkhead_revision_v1.dxf",
        "factory_bulkhead_revision_v2.dxf",
    ]
    assert [sha256(path) for path in first_files] == [
        sha256(path) for path in second_files
    ]


def test_revision_pair_v2_adds_penetration_without_v2_revision_record(tmp_path: Path) -> None:
    scenario = load_and_validate_scenario(SCENARIO_PATH)
    v1_path, v2_path = generate_revision_pair(scenario, tmp_path)

    v1_summary = parse_dxf(v1_path)["summary"]
    v2_summary = parse_dxf(v2_path)["summary"]
    v2_text = "\n".join(v2_summary["texts"])

    assert v2_summary["entityCount"] > v1_summary["entityCount"]
    assert "SYM-REVISION" in v2_summary["layers"]
    assert "TEXT-REVISION" in v2_summary["layers"]
    assert "REV V1 Initial issue" in v2_text
    assert "REV V2" not in v2_text
    assert v2_summary["typeCounts"]["CIRCLE"] == v1_summary["typeCounts"]["CIRCLE"] + 2


def test_generate_dataset_factory_script_runs_from_repo_root() -> None:
    result = subprocess.run(
        [sys.executable, "tools/datasets/generate_dataset_factory.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "Generated 2 dataset-factory samples" in result.stdout


def test_factory_manifest_rejects_hash_mismatch(tmp_path: Path) -> None:
    manifest_path = copy_generated_factory(tmp_path)
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    payload["samples"][0]["sha256"] = "0" * 64
    manifest_path.write_text(json.dumps(payload), encoding="utf-8")

    errors = validate_manifest(manifest_path, render=False)

    assert any("sha256 mismatch" in error for error in errors)
