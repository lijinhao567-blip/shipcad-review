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
    return payload
