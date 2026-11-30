from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from cad_worker.app.parser import parse_dxf
from tools.checks.check_complex_dxf_dataset import validate_parser_expectations, validate_render
from tools.dataset_factory.manifest import GENERATOR, sha256
from tools.dataset_factory.validation import load_and_validate_scenario


DEFAULT_MANIFEST = ROOT / "datasets" / "factory" / "manifest.json"


def validate_manifest(manifest_path: Path, render: bool = True) -> list[str]:
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    root = manifest_path.parent
    scenario_path = manifest_path.parent / payload["scenario"]
    load_and_validate_scenario(scenario_path)

    errors: list[str] = []
    for sample in payload["samples"]:
        errors.extend(validate_sample(root, sample, render))
    return errors


def validate_sample(root: Path, sample: dict[str, Any], render: bool) -> list[str]:
    errors: list[str] = []
    sample_id = str(sample.get("id") or "<missing-id>")
    relative_file = sample.get("file")
    if not isinstance(relative_file, str):
        return [f"{sample_id}: file must be a string"]

    path = (root / relative_file).resolve()
    if not path.exists():
        return [f"{sample_id}: file does not exist: {relative_file}"]
    if sample.get("license") != "AGPL-3.0-only":
        errors.append(f"{sample_id}: license must be AGPL-3.0-only")
    if sample.get("generatedBy") != GENERATOR:
        errors.append(f"{sample_id}: unexpected generator")

    actual_hash = sha256(path)
    if sample.get("sha256") != actual_hash:
        errors.append(
            f"{sample_id}: sha256 mismatch expected={sample.get('sha256')} actual={actual_hash}"
        )

    parsed = parse_dxf(path)
    errors.extend(
        validate_parser_expectations(
            sample_id,
            parsed["summary"],
            parsed["entities"],
            sample.get("parserExpectations") or {},
        )
    )
    if render:
        errors.extend(validate_render(sample_id, path, sample.get("previewExpectations") or {}))
    return errors


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate generated dataset-factory DXF fixtures.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--skip-render", action="store_true", help="Only validate hashes and parser expectations")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    manifest_path = args.manifest.resolve()
    errors = validate_manifest(manifest_path, render=not args.skip_render)
    if errors:
        print("Dataset factory validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    print(f"Dataset factory: {len(payload['samples'])} samples validated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
