from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def build_run_metadata(
    *,
    baseline_id: str,
    dataset_manifest: Path,
    base_weights: Path,
    effective_batch_size: int,
    environment: dict,
    config_path: Path | None = None,
    selected_checkpoint: Path | None = None,
    training_arguments: dict | None = None,
    started_at: str | None = None,
    finished_at: str | None = None,
    stopping_epoch: int | None = None,
) -> dict:
    dataset_document = json.loads(
        dataset_manifest.read_text(encoding="utf-8")
    )
    return {
        "schemaVersion": 1,
        "baselineId": baseline_id,
        "datasetVersion": dataset_document.get("datasetVersion"),
        "startedAt": started_at or utc_timestamp(),
        "finishedAt": finished_at or utc_timestamp(),
        "configSha256": file_sha256(config_path) if config_path else None,
        "datasetManifestSha256": file_sha256(dataset_manifest),
        "baseWeightsSha256": file_sha256(base_weights),
        "selectedCheckpointSha256": (
            file_sha256(selected_checkpoint) if selected_checkpoint else None
        ),
        "effectiveBatchSize": effective_batch_size,
        "stoppingEpoch": stopping_epoch,
        "trainingArguments": _json_safe(training_arguments or {}),
        "environment": environment,
    }


def _json_safe(value: Any) -> Any:
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value
