from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path


GENERATOR_VERSION = "vision-factory-1"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def split_group_ids(
    group_ids: list[str],
    counts: dict[str, int],
    seed: int,
) -> dict[str, str]:
    if sum(counts.values()) != len(group_ids):
        raise ValueError("split counts must equal the number of group IDs")
    if set(counts) != {"train", "val", "test"}:
        raise ValueError("split counts must define train, val, and test")

    ordered = sorted(group_ids)
    random.Random(seed).shuffle(ordered)
    train_end = counts["train"]
    val_end = train_end + counts["val"]
    return {
        group_id: (
            "train"
            if index < train_end
            else "val"
            if index < val_end
            else "test"
        )
        for index, group_id in enumerate(ordered)
    }


def write_json(path: Path, document: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(document, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
