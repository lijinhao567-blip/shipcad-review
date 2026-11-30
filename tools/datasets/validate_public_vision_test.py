from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
LICENSE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+-]*$")
REVISION_PATTERN = re.compile(r"^(?:[0-9a-fA-F]{7,64}|v?[0-9][A-Za-z0-9._-]*)$")
REDISTRIBUTION_MODES = {"redistributable", "manifest-only"}
MUTABLE_URL_MARKERS = ("/latest", "/main/", "/master/", "/HEAD/")


def validate_public_manifest(
    document: dict,
    *,
    require_final_count: bool = False,
    synthetic_source_groups: set[str] | None = None,
    root: Path | None = None,
    require_files: bool = False,
) -> list[str]:
    errors: list[str] = []
    if document.get("frozen") is not True:
        errors.append("manifest frozen must be true")
    samples = document.get("samples")
    if not isinstance(samples, list):
        return errors + ["manifest samples must be an array"]
    if require_final_count and not 20 <= len(samples) <= 30:
        errors.append("final public vision test must contain 20-30 samples")

    known_synthetic_groups = synthetic_source_groups or set()
    seen_ids: set[str] = set()
    seen_hashes: set[str] = set()
    resolved_root = root.resolve() if root is not None else None
    for index, sample in enumerate(samples):
        prefix = f"samples[{index}]"
        if not isinstance(sample, dict):
            errors.append(f"{prefix} must be an object")
            continue
        sample_id = sample.get("id")
        if not isinstance(sample_id, str) or not sample_id.strip():
            errors.append(f"{prefix}.id is required")
        elif sample_id in seen_ids:
            errors.append(f"{prefix}.id is duplicated: {sample_id}")
        else:
            seen_ids.add(sample_id)

        source_group = sample.get("sourceGroup")
        if not isinstance(source_group, str) or not source_group.strip():
            errors.append(f"{prefix}.sourceGroup is required")
        elif source_group in known_synthetic_groups:
            errors.append(
                f"{prefix}.sourceGroup overlaps synthetic data: {source_group}"
            )

        source_url = sample.get("sourceUrl")
        if not isinstance(source_url, str) or not source_url.startswith("https://"):
            errors.append(f"{prefix}.sourceUrl must be an HTTPS URL")
        elif any(marker in source_url for marker in MUTABLE_URL_MARKERS):
            errors.append(f"{prefix}.sourceUrl must not use a mutable branch or latest URL")

        revision = sample.get("revision")
        if not isinstance(revision, str) or not REVISION_PATTERN.fullmatch(revision):
            errors.append(f"{prefix}.revision must identify an immutable commit or release")

        sha256 = sample.get("sha256")
        if not isinstance(sha256, str) or not SHA256_PATTERN.fullmatch(sha256):
            errors.append(f"{prefix}.sha256 must contain 64 lowercase hexadecimal characters")
        elif sha256 in seen_hashes:
            errors.append(f"{prefix}.sha256 duplicates another source file")
        else:
            seen_hashes.add(sha256)

        license_id = sample.get("license")
        if (
            not isinstance(license_id, str)
            or license_id.lower() in {"unknown", "unlicensed", "none"}
            or not LICENSE_PATTERN.fullmatch(license_id)
        ):
            errors.append(f"{prefix}.license must be an SPDX-style identifier")
        license_url = sample.get("licenseUrl")
        if not isinstance(license_url, str) or not license_url.startswith("https://"):
            errors.append(f"{prefix}.licenseUrl must be an HTTPS URL")
        if sample.get("annotationStatus") != "reviewed":
            errors.append(f"{prefix}.annotationStatus must be reviewed")
        if sample.get("redistribution") not in REDISTRIBUTION_MODES:
            errors.append(
                f"{prefix}.redistribution must be redistributable or manifest-only"
            )

        for field in ("sourceFile", "image", "label"):
            value = sample.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{prefix}.{field} is required")
                continue
            if require_files:
                if resolved_root is None:
                    errors.append("root is required when require_files is true")
                    continue
                path = _safe_child(resolved_root, value, f"{prefix}.{field}", errors)
                if path is None:
                    continue
                if not path.is_file():
                    errors.append(f"{prefix}.{field} does not exist: {value}")
                elif field == "sourceFile" and isinstance(sha256, str):
                    if file_sha256(path) != sha256:
                        errors.append(f"{prefix}.sourceFile sha256 does not match")
    return errors


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_synthetic_source_groups(path: Path | None) -> set[str]:
    if path is None or not path.is_file():
        return set()
    document = json.loads(path.read_text(encoding="utf-8"))
    samples = document.get("samples", [])
    return {
        sample["groupId"]
        for sample in samples
        if isinstance(sample, dict)
        and isinstance(sample.get("groupId"), str)
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate the frozen licensed public vision test manifest."
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("datasets/vision/public_test_manifest.json"),
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(".run/public-vision-test"),
    )
    parser.add_argument(
        "--synthetic-manifest",
        type=Path,
        default=Path(".run/vision-dataset/manifest.json"),
    )
    parser.add_argument("--require-files", action="store_true")
    parser.add_argument(
        "--allow-partial",
        action="store_true",
        help="Validate candidate metadata without enforcing the final 20-30 sample count.",
    )
    args = parser.parse_args()
    document = json.loads(args.manifest.read_text(encoding="utf-8"))
    errors = validate_public_manifest(
        document,
        require_final_count=not args.allow_partial,
        synthetic_source_groups=load_synthetic_source_groups(
            args.synthetic_manifest
        ),
        root=args.root,
        require_files=args.require_files,
    )
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    print(
        "Public vision test manifest: "
        f"{len(document.get('samples', []))} samples, {len(errors)} errors"
    )
    return 1 if errors else 0


def _safe_child(
    root: Path,
    value: str,
    description: str,
    errors: list[str],
) -> Path | None:
    candidate = (root / value).resolve()
    if candidate != root and root not in candidate.parents:
        errors.append(f"{description} must stay inside the public test root")
        return None
    return candidate


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Public vision test validation failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
