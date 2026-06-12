from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any

from cad_worker.app.parser import parse_dxf


GENERATOR = "tools/generate_dataset_factory.py"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_manifest(
    scenario: dict[str, Any],
    files: list[Path],
    manifest_dir: Path,
) -> dict[str, Any]:
    samples = [
        _sample_for_file(scenario, version, file_path, manifest_dir)
        for version, file_path in zip(scenario["versions"], files, strict=True)
    ]
    return {
        "datasetVersion": "1.0.0",
        "generatedBy": GENERATOR,
        "scenario": f"scenarios/{scenario['scenarioId']}.json",
        "scenarioId": scenario["scenarioId"],
        "seed": scenario["seed"],
        "samples": samples,
    }


def _sample_for_file(
    scenario: dict[str, Any],
    version: dict[str, Any],
    file_path: Path,
    manifest_dir: Path,
) -> dict[str, Any]:
    summary = parse_dxf(file_path)["summary"]
    outcome = _outcome_for_version(scenario, version["versionNo"])
    return {
        "id": f"{scenario['scenarioId']}_{str(version['versionNo']).lower()}",
        "file": _relative_file(file_path, manifest_dir),
        "format": "dxf",
        "title": f"{scenario['drawing']['drawingNo']} {version['versionNo']}",
        "description": "Deterministic dataset-factory bulkhead revision sample.",
        "source": "Self-created synthetic CAD fixture generated from a reviewed dataset-factory scenario.",
        "license": scenario["license"],
        "generatedBy": GENERATOR,
        "scenarioId": scenario["scenarioId"],
        "versionNo": version["versionNo"],
        "seed": scenario["seed"],
        "sha256": sha256(file_path),
        "expectedRuleCodes": outcome["expectedRuleCodes"],
        "expectedIssueCount": outcome["expectedIssueCount"],
        "parserExpectations": _parser_expectations(summary),
        "previewExpectations": _preview_expectations(summary),
    }


def _outcome_for_version(
    scenario: dict[str, Any], version_no: str
) -> dict[str, Any]:
    for outcome in scenario["expectedOutcomes"]:
        if outcome["versionNo"] == version_no:
            return outcome
    raise ValueError(f"missing expected outcome for {version_no}")


def _parser_expectations(summary: dict[str, Any]) -> dict[str, Any]:
    type_counts = {
        key: int(value)
        for key, value in sorted(summary["typeCounts"].items())
    }
    layers = [
        layer
        for layer in summary["layers"]
        if layer not in {"0", "Defpoints"}
    ]
    return {
        "minEntityCount": int(summary["entityCount"]),
        "requiredLayers": layers,
        "requiredBlocks": sorted(set(summary["blocks"])),
        "requiredEntityTypes": sorted(type_counts),
        "minTypeCounts": type_counts,
        "requiredTexts": ["W.T. BULKHEAD", "REV V1 Initial issue"],
        "bounds": _bounds_expectation(summary),
    }


def _preview_expectations(summary: dict[str, Any]) -> dict[str, Any]:
    layers = [
        layer
        for layer in summary["layers"]
        if layer not in {"0", "Defpoints"}
    ]
    return {
        "dxfViewerParser": "required",
        "minDxfViewerEntities": max(1, int(summary["entityCount"]) - 5),
        "minLayerCount": len(layers),
        "requiresWebglSmoke": True,
    }


def _bounds_expectation(summary: dict[str, Any]) -> dict[str, float]:
    bounds = summary.get("bounds") or {}
    width = float(bounds.get("maxX", 0)) - float(bounds.get("minX", 0))
    height = float(bounds.get("maxY", 0)) - float(bounds.get("minY", 0))
    return {
        "minWidth": round(width, 3),
        "minHeight": round(height, 3),
    }


def _relative_file(file_path: Path, manifest_dir: Path) -> str:
    return Path(os.path.relpath(file_path, manifest_dir)).as_posix()
