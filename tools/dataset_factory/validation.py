from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA = (
    ROOT / "datasets" / "factory" / "schemas" / "scenario.schema.json"
)
REQUIRED_PROPERTY_PATTERN = re.compile(
    r"^'(.+)' is a required property$"
)
REVISION_RULE = "REVISION_RECORD_CHANGE_REQUIRED"


class ScenarioValidationError(ValueError):
    """Raised when a dataset-factory scenario violates its schema."""


def load_json(path: Path) -> dict[str, Any]:
    def reject_constant(value: str) -> None:
        raise ScenarioValidationError(
            f"{path}: invalid JSON constant {value}"
        )

    try:
        document = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise ScenarioValidationError(f"{path}: invalid UTF-8: {error.reason}") from error
    try:
        payload = json.loads(
            document,
            parse_constant=reject_constant,
        )
    except json.JSONDecodeError as error:
        raise ScenarioValidationError(
            f"{path}: line {error.lineno} column {error.colno}: "
            f"{error.msg}"
        ) from error
    if not isinstance(payload, dict):
        raise ScenarioValidationError(f"{path}: <root>: root must be an object")
    return payload


def _error_field(error: ValidationError) -> str:
    path = [str(part) for part in error.absolute_path]
    if error.validator == "required":
        match = REQUIRED_PROPERTY_PATTERN.fullmatch(error.message)
        if match:
            path.append(match.group(1))
    return ".".join(path) or "<root>"


def derived_rule_codes(version: dict[str, Any]) -> list[str]:
    version_no = version["versionNo"]
    has_revision_record = any(
        record["revision"] == version_no
        for record in version.get("revisionRecords", [])
    )
    if version.get("changes") and not has_revision_record:
        return [REVISION_RULE]
    return []


def _message_prefix(path: Path | None) -> str:
    if path is None:
        return ""
    return f"{path}: "


def _ensure_version_numbers_are_unique(
    path: Path | None, versions: list[dict[str, Any]]
) -> None:
    seen: set[str] = set()
    duplicates: list[str] = []
    for version in versions:
        version_no = version["versionNo"]
        if version_no in seen:
            duplicates.append(version_no)
        seen.add(version_no)
    if duplicates:
        raise ScenarioValidationError(
            f"{_message_prefix(path)}versions: duplicate versionNo {duplicates[0]}"
        )


def _validate_version_sequence(
    path: Path | None, versions: list[dict[str, Any]]
) -> None:
    actual = [version["versionNo"] for version in versions]
    expected = [f"V{index}" for index in range(1, len(versions) + 1)]
    if actual != expected:
        raise ScenarioValidationError(
            f"{_message_prefix(path)}versions: versionNo sequence {actual} "
            f"must equal {expected}"
        )


def _validate_expected_outcomes(
    path: Path | None,
    versions: list[dict[str, Any]],
    expected_outcomes: list[dict[str, Any]],
) -> None:
    version_numbers = [version["versionNo"] for version in versions]
    outcome_versions = [
        outcome["versionNo"] for outcome in expected_outcomes
    ]
    if len(outcome_versions) != len(version_numbers):
        raise ScenarioValidationError(
            f"{_message_prefix(path)}expectedOutcomes: must contain one "
            "outcome per version"
        )
    if len(set(outcome_versions)) != len(outcome_versions):
        raise ScenarioValidationError(
            f"{_message_prefix(path)}expectedOutcomes: duplicate versionNo"
        )
    if outcome_versions != version_numbers:
        raise ScenarioValidationError(
            f"{_message_prefix(path)}expectedOutcomes: versionNo sequence "
            f"{outcome_versions} must equal versions {version_numbers}"
        )

    versions_by_no = {
        version["versionNo"]: version for version in versions
    }
    for outcome in expected_outcomes:
        version_no = outcome["versionNo"]
        derived_codes = derived_rule_codes(versions_by_no[version_no])
        if outcome["expectedRuleCodes"] != derived_codes:
            raise ScenarioValidationError(
                f"{_message_prefix(path)}expectedOutcomes.{version_no}.expectedRuleCodes: "
                f"must match derived expectedRuleCodes {derived_codes}"
            )
        if outcome["expectedIssueCount"] != len(derived_codes):
            raise ScenarioValidationError(
                f"{_message_prefix(path)}expectedOutcomes.{version_no}.expectedIssueCount: "
                f"must equal derived issue count {len(derived_codes)}"
            )


def _validate_change_geometry(
    path: Path | None,
    geometry: dict[str, Any],
    versions: list[dict[str, Any]],
) -> None:
    width = geometry["width"]
    height = geometry["height"]
    for version in versions:
        version_no = version["versionNo"]
        for index, change in enumerate(version.get("changes", [])):
            radius = change["radius"]
            reinforcement_radius = change["reinforcementRadius"]
            if reinforcement_radius <= radius:
                raise ScenarioValidationError(
                    f"{_message_prefix(path)}versions.{version_no}.changes.{index}."
                    "reinforcementRadius: must be greater than radius"
                )
            center_x, center_y = change["center"]
            if (
                center_x - reinforcement_radius <= 0
                or center_y - reinforcement_radius <= 0
                or center_x + reinforcement_radius >= width
                or center_y + reinforcement_radius >= height
            ):
                raise ScenarioValidationError(
                    f"{_message_prefix(path)}versions.{version_no}.changes.{index}.geometry: "
                    "reinforcement circle must be within bulkhead bounds"
                )


def validate_semantics(
    payload: dict[str, Any], path: Path | None = None
) -> None:
    versions = payload["versions"]
    _ensure_version_numbers_are_unique(path, versions)
    _validate_version_sequence(path, versions)
    _validate_change_geometry(path, payload["geometry"], versions)
    _validate_expected_outcomes(
        path,
        versions,
        payload["expectedOutcomes"],
    )


def load_and_validate_scenario(
    path: Path, schema_path: Path = DEFAULT_SCHEMA
) -> dict[str, Any]:
    payload = load_json(path)
    schema = load_json(schema_path)
    validator = Draft202012Validator(schema)
    errors = sorted(
        validator.iter_errors(payload),
        key=lambda item: tuple(str(part) for part in item.absolute_path),
    )
    if errors:
        error = errors[0]
        raise ScenarioValidationError(
            f"{path}: {_error_field(error)}: {error.message}"
        )
    validate_semantics(payload, path)
    return payload
