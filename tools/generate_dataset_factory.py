from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.dataset_factory.bulkhead import generate_revision_pair
from tools.dataset_factory.manifest import GENERATOR, build_manifest
from tools.dataset_factory.validation import load_and_validate_scenario


SCENARIO_PATH = ROOT / "datasets" / "factory" / "scenarios" / "bulkhead_revision_pair_001.json"
FACTORY_MANIFEST_PATH = ROOT / "datasets" / "factory" / "manifest.json"
PARSER_CASE_DIR = ROOT / "datasets" / "parser" / "cases"
PARSER_MANIFEST_PATH = ROOT / "datasets" / "parser" / "manifest.json"


def main() -> None:
    scenario = load_and_validate_scenario(SCENARIO_PATH)
    files = generate_revision_pair(scenario, PARSER_CASE_DIR)
    factory_manifest = build_manifest(scenario, files, FACTORY_MANIFEST_PATH.parent)
    FACTORY_MANIFEST_PATH.write_text(
        json.dumps(factory_manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    _merge_parser_manifest(factory_manifest)
    print(f"Generated {len(files)} dataset-factory samples in {PARSER_CASE_DIR}")


def _merge_parser_manifest(factory_manifest: dict[str, Any]) -> None:
    existing = _load_manifest(PARSER_MANIFEST_PATH)
    preserved = [
        sample
        for sample in existing.get("samples", [])
        if sample.get("generatedBy") != GENERATOR
    ]
    samples = preserved + [
        _parser_manifest_sample(sample)
        for sample in factory_manifest["samples"]
    ]
    parser_manifest = {
        "datasetVersion": "0.3.0",
        "generatedBy": "multiple deterministic generators",
        "samples": samples,
    }
    PARSER_MANIFEST_PATH.write_text(
        json.dumps(parser_manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _load_manifest(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"samples": []}
    return json.loads(path.read_text(encoding="utf-8"))


def _parser_manifest_sample(sample: dict[str, Any]) -> dict[str, Any]:
    converted = dict(sample)
    converted["file"] = f"cases/{Path(str(sample['file'])).name}"
    return converted


if __name__ == "__main__":
    main()
