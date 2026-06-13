from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "datasets" / "vision" / "schemas" / "generation.schema.json"


def load_generation_config(path: Path) -> dict:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid vision generation configuration: {exc}") from exc

    errors = sorted(
        Draft202012Validator(schema).iter_errors(document),
        key=lambda item: [str(value) for value in item.path],
    )
    if errors:
        detail = "; ".join(error.message for error in errors)
        raise ValueError(f"invalid vision generation configuration: {detail}")

    if sum(document["splitSourceCounts"].values()) != document["sourceCount"]:
        raise ValueError(
            "invalid vision generation configuration: split counts must equal sourceCount"
        )
    return document
