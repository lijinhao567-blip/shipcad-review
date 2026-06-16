from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tools.dataset_factory.validation import (
    ScenarioValidationError,
    load_and_validate_scenario,
    load_json,
    validate_semantics,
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


@pytest.mark.parametrize(
    ("loader", "constant"),
    [
        (load_json, "NaN"),
        (load_json, "Infinity"),
        (load_json, "-Infinity"),
        (load_and_validate_scenario, "NaN"),
        (load_and_validate_scenario, "Infinity"),
        (load_and_validate_scenario, "-Infinity"),
    ],
)
def test_rejects_nonstandard_json_constants(
    tmp_path: Path, loader: object, constant: str
) -> None:
    payload = minimal_scenario()
    document = json.dumps(payload).replace("20260612", constant, 1)
    scenario = tmp_path / "invalid-constant.json"
    scenario.write_text(document, encoding="utf-8")

    with pytest.raises(ScenarioValidationError) as exc_info:
        loader(scenario)

    message = str(exc_info.value)
    assert str(scenario) in message
    assert f"invalid JSON constant {constant}" in message


def test_wraps_malformed_json_with_location_and_reason(
    tmp_path: Path,
) -> None:
    scenario = tmp_path / "malformed.json"
    scenario.write_text(
        '{\n  "schemaVersion": "1.0",\n  "seed":\n}',
        encoding="utf-8",
    )

    with pytest.raises(ScenarioValidationError) as exc_info:
        load_json(scenario)

    message = str(exc_info.value)
    assert str(scenario) in message
    assert "line 4" in message
    assert "column 1" in message
    assert "Expecting value" in message


def test_wraps_invalid_utf8_with_path(tmp_path: Path) -> None:
    scenario = tmp_path / "bad-encoding.json"
    scenario.write_bytes(b'{"schemaVersion": "\xff"}')

    with pytest.raises(ScenarioValidationError) as exc_info:
        load_json(scenario)

    message = str(exc_info.value)
    assert str(scenario) in message
    assert "invalid UTF-8" in message


def test_rejects_expected_outcome_version_not_defined(
    tmp_path: Path,
) -> None:
    payload = minimal_scenario()
    payload["expectedOutcomes"][1]["versionNo"] = "V3"
    scenario = write_scenario(tmp_path, payload)

    with pytest.raises(
        ScenarioValidationError,
        match=r"expectedOutcomes",
    ):
        load_and_validate_scenario(scenario)


def test_validate_semantics_accepts_payload_without_path() -> None:
    validate_semantics(minimal_scenario())


def test_rejects_revision_rule_when_revision_record_exists(
    tmp_path: Path,
) -> None:
    payload = minimal_scenario()
    payload["versions"][1]["revisionRecords"].append(
        {"revision": "V2", "description": "Added penetration"}
    )
    scenario = write_scenario(tmp_path, payload)

    with pytest.raises(ScenarioValidationError) as exc_info:
        load_and_validate_scenario(scenario)

    message = str(exc_info.value)
    assert "derived expectedRuleCodes" in message
    assert "expectedOutcomes" in message


def test_rejects_duplicate_version_numbers(tmp_path: Path) -> None:
    payload = minimal_scenario()
    payload["versions"][1]["versionNo"] = "V1"
    scenario = write_scenario(tmp_path, payload)

    with pytest.raises(
        ScenarioValidationError,
        match=r"versions",
    ):
        load_and_validate_scenario(scenario)


def test_rejects_duplicate_expected_outcome_versions(
    tmp_path: Path,
) -> None:
    payload = minimal_scenario()
    payload["expectedOutcomes"].append(
        {
            "versionNo": "V2",
            "expectedRuleCodes": ["REVISION_RECORD_CHANGE_REQUIRED"],
            "expectedIssueCount": 1,
        }
    )
    scenario = write_scenario(tmp_path, payload)

    with pytest.raises(
        ScenarioValidationError,
        match=r"expectedOutcomes",
    ):
        load_and_validate_scenario(scenario)


def test_rejects_reversed_version_sequence(tmp_path: Path) -> None:
    payload = minimal_scenario()
    payload["versions"] = list(reversed(payload["versions"]))
    scenario = write_scenario(tmp_path, payload)

    with pytest.raises(
        ScenarioValidationError,
        match=r"versions",
    ):
        load_and_validate_scenario(scenario)


def test_rejects_skipped_version_sequence(tmp_path: Path) -> None:
    payload = minimal_scenario()
    payload["versions"][1]["versionNo"] = "V3"
    payload["expectedOutcomes"][1]["versionNo"] = "V3"
    scenario = write_scenario(tmp_path, payload)

    with pytest.raises(
        ScenarioValidationError,
        match=r"versions",
    ):
        load_and_validate_scenario(scenario)


def test_rejects_expected_outcomes_order_mismatch(
    tmp_path: Path,
) -> None:
    payload = minimal_scenario()
    payload["expectedOutcomes"] = list(reversed(payload["expectedOutcomes"]))
    scenario = write_scenario(tmp_path, payload)

    with pytest.raises(
        ScenarioValidationError,
        match=r"expectedOutcomes",
    ):
        load_and_validate_scenario(scenario)


def test_rejects_reinforcement_circle_touching_bulkhead_bounds(
    tmp_path: Path,
) -> None:
    payload = minimal_scenario()
    payload["versions"][1]["changes"][0]["center"] = [12, 95]
    scenario = write_scenario(tmp_path, payload)

    with pytest.raises(
        ScenarioValidationError,
        match=r"geometry",
    ):
        load_and_validate_scenario(scenario)


def test_rejects_change_geometry_outside_bulkhead_bounds(
    tmp_path: Path,
) -> None:
    payload = minimal_scenario()
    payload["versions"][1]["changes"][0]["center"] = [355, 95]
    scenario = write_scenario(tmp_path, payload)

    with pytest.raises(
        ScenarioValidationError,
        match=r"geometry",
    ):
        load_and_validate_scenario(scenario)
