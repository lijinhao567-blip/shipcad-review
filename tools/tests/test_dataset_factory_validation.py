from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tools.dataset_factory.validation import (
    ScenarioValidationError,
    load_and_validate_scenario,
)


def minimal_scenario() -> dict[str, Any]:
    return {
        "schemaVersion": "1.0",
        "scenarioId": "bulkhead_revision_pair_test",
        "seed": 20260612,
        "domainTemplate": "bulkhead_penetration_plan",
        "license": "AGPL-3.0-only",
        "generationMode": "deterministic",
        "drawing": {"drawingNo": "BH-REV-TEST", "units": "mm"},
        "geometry": {"width": 360, "height": 180, "frameSpacing": 30},
        "versions": [
            {
                "versionNo": "V1",
                "revisionRecords": [
                    {"revision": "V1", "description": "Initial issue"}
                ],
                "changes": [],
            },
            {
                "versionNo": "V2",
                "revisionRecords": [
                    {"revision": "V1", "description": "Initial issue"}
                ],
                "changes": [
                    {
                        "type": "add_penetration",
                        "center": [260, 95],
                        "radius": 8,
                        "reinforcementRadius": 12,
                    }
                ],
            },
        ],
        "expectedOutcomes": [
            {
                "versionNo": "V1",
                "expectedRuleCodes": [],
                "expectedIssueCount": 0,
            },
            {
                "versionNo": "V2",
                "expectedRuleCodes": ["REVISION_RECORD_CHANGE_REQUIRED"],
                "expectedIssueCount": 1,
            },
        ],
    }


def write_scenario(tmp_path: Path, payload: dict[str, Any]) -> Path:
    scenario = tmp_path / "scenario.json"
    scenario.write_text(json.dumps(payload), encoding="utf-8")
    return scenario


def test_accepts_minimal_revision_pair(tmp_path: Path) -> None:
    scenario = write_scenario(tmp_path, minimal_scenario())

    result = load_and_validate_scenario(scenario)

    assert result["scenarioId"] == "bulkhead_revision_pair_test"


@pytest.mark.parametrize("invalid_versions", [None, [], "V1,V2"])
def test_rejects_missing_or_invalid_versions(
    tmp_path: Path, invalid_versions: object
) -> None:
    payload = minimal_scenario()
    if invalid_versions is None:
        del payload["versions"]
    else:
        payload["versions"] = invalid_versions
    scenario = write_scenario(tmp_path, payload)

    with pytest.raises(ScenarioValidationError, match=r": versions:"):
        load_and_validate_scenario(scenario)


def test_required_error_path_matches_missing_field_message(
    tmp_path: Path,
) -> None:
    payload = minimal_scenario()
    del payload["scenarioId"]
    del payload["domainTemplate"]
    scenario = write_scenario(tmp_path, payload)

    with pytest.raises(ScenarioValidationError) as exc_info:
        load_and_validate_scenario(scenario)

    assert (
        str(exc_info.value).removeprefix(f"{scenario}: ")
        == "scenarioId: 'scenarioId' is a required property"
    )
