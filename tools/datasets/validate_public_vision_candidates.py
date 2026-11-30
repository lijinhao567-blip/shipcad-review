from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


LICENSE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+-]*$")
REVISION_PATTERN = re.compile(r"^[0-9a-fA-F]{40}$")
MUTABLE_URL_MARKERS = ("/latest", "/main/", "/master/", "/HEAD/")
ALLOWED_FORMATS = {"dxf", "dwg"}
ALLOWED_REDISRIBUTION = {"manifest-only"}
ALLOWED_STATUS = {"candidate-unreviewed"}
ALLOWED_USES = {
    "annotation-candidate",
    "negative-evaluation-candidate",
    "compatibility-candidate",
}
ALLOWED_CLASSES = {
    "welding_symbol",
    "section_marker",
    "title_block",
    "revision_block",
    "text_region",
    "dimension_marker",
}


def validate_candidate_manifest(document: dict) -> list[str]:
    errors: list[str] = []
    if document.get("schemaVersion") != 1:
        errors.append("schemaVersion must be 1")
    if not isinstance(document.get("datasetVersion"), str) or not document.get(
        "datasetVersion"
    ):
        errors.append("datasetVersion is required")
    storage_policy = document.get("storagePolicy")
    if (
        not isinstance(storage_policy, str)
        or "not vendored" not in storage_policy.lower()
    ):
        errors.append("storagePolicy must declare that third-party CAD files are not vendored")

    candidates = document.get("candidates")
    if not isinstance(candidates, list):
        return errors + ["candidates must be an array"]

    seen_ids: set[str] = set()
    seen_sources: set[tuple[str, str]] = set()
    for index, candidate in enumerate(candidates):
        prefix = f"candidates[{index}]"
        if not isinstance(candidate, dict):
            errors.append(f"{prefix} must be an object")
            continue

        candidate_id = candidate.get("id")
        if not isinstance(candidate_id, str) or not candidate_id.strip():
            errors.append(f"{prefix}.id is required")
        elif candidate_id in seen_ids:
            errors.append(f"{prefix}.id is duplicated: {candidate_id}")
        else:
            seen_ids.add(candidate_id)

        for field in ("sourceTitle", "sourceRepository", "sourcePath", "sourcePage"):
            value = candidate.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{prefix}.{field} is required")

        source_repository = candidate.get("sourceRepository")
        if not _is_https(source_repository):
            errors.append(f"{prefix}.sourceRepository must be an HTTPS URL")
        source_page = candidate.get("sourcePage")
        if not _is_https(source_page):
            errors.append(f"{prefix}.sourcePage must be an HTTPS URL")
        source_url = candidate.get("sourceUrl")
        if not _is_https(source_url):
            errors.append(f"{prefix}.sourceUrl must be an HTTPS URL")
        elif any(marker in source_url for marker in MUTABLE_URL_MARKERS):
            errors.append(f"{prefix}.sourceUrl must use an immutable commit URL")

        revision = candidate.get("revision")
        if not isinstance(revision, str) or not REVISION_PATTERN.fullmatch(revision):
            errors.append(f"{prefix}.revision must be a 40-character commit SHA")

        source_path = candidate.get("sourcePath")
        if isinstance(source_path, str) and isinstance(revision, str):
            source_key = (revision, source_path)
            if source_key in seen_sources:
                errors.append(f"{prefix}.sourcePath duplicates another candidate")
            seen_sources.add(source_key)

        if candidate.get("format") not in ALLOWED_FORMATS:
            errors.append(f"{prefix}.format must be dxf or dwg")

        license_id = candidate.get("license")
        if (
            not isinstance(license_id, str)
            or license_id.lower() in {"unknown", "unlicensed", "none"}
            or not LICENSE_PATTERN.fullmatch(license_id)
        ):
            errors.append(f"{prefix}.license must be an SPDX-style identifier")
        license_url = candidate.get("licenseUrl")
        if not _is_https(license_url):
            errors.append(f"{prefix}.licenseUrl must be an HTTPS URL")

        if candidate.get("redistribution") not in ALLOWED_REDISRIBUTION:
            errors.append(f"{prefix}.redistribution must be manifest-only for candidates")
        if candidate.get("status") not in ALLOWED_STATUS:
            errors.append(f"{prefix}.status must be candidate-unreviewed")
        if candidate.get("intendedUse") not in ALLOWED_USES:
            errors.append(
                f"{prefix}.intendedUse must be one of {sorted(ALLOWED_USES)}"
            )

        classes = candidate.get("expectedClassesToInspect")
        if not isinstance(classes, list) or not classes:
            errors.append(f"{prefix}.expectedClassesToInspect must be a non-empty array")
        else:
            for class_name in classes:
                if class_name not in ALLOWED_CLASSES:
                    errors.append(
                        f"{prefix}.expectedClassesToInspect contains unknown class: {class_name}"
                    )

        for field in ("inclusionReason", "riskNotes", "nextAction"):
            value = candidate.get(field)
            if not isinstance(value, str) or len(value.strip()) < 10:
                errors.append(f"{prefix}.{field} must explain the candidate decision")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate public YOLO CAD candidate metadata without downloading files."
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("datasets/vision/public_candidate_manifest.json"),
    )
    args = parser.parse_args()
    document = json.loads(args.manifest.read_text(encoding="utf-8"))
    errors = validate_candidate_manifest(document)
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    print(
        "Public vision candidates: "
        f"{len(document.get('candidates', []))} candidates, {len(errors)} errors"
    )
    return 1 if errors else 0


def _is_https(value: object) -> bool:
    return isinstance(value, str) and value.startswith("https://")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Public vision candidate validation failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
