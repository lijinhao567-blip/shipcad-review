from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cad_worker.app.renderer import render_dxf_to_png
from tools.datasets.validate_public_vision_candidates import validate_candidate_manifest


IMAGE_WIDTH = 1600
IMAGE_HEIGHT = 1200


def prepare_candidates(
    *,
    manifest_path: Path,
    output_root: Path,
    download: Callable[[str, Path], None] | None = None,
) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    errors = validate_candidate_manifest(manifest)
    if errors:
        raise ValueError("candidate manifest validation failed: " + "; ".join(errors))

    output_root.mkdir(parents=True, exist_ok=True)
    source_root = output_root / "sources"
    image_root = output_root / "images"
    source_root.mkdir(parents=True, exist_ok=True)
    image_root.mkdir(parents=True, exist_ok=True)
    downloader = download or download_file

    prepared: list[dict[str, Any]] = []
    for candidate in manifest["candidates"]:
        if candidate["format"] != "dxf":
            prepared.append(
                {
                    "candidate": candidate,
                    "status": "skipped",
                    "reason": "Only DXF candidates are rendered by this tool.",
                }
            )
            continue
        candidate_id = candidate["id"]
        source_file = resolve_child_path(source_root, f"{candidate_id}.dxf")
        image_file = resolve_child_path(image_root, f"{candidate_id}.png")
        downloader(candidate["sourceUrl"], source_file)
        digest = file_sha256(source_file)
        expected = candidate.get("expectedSha256")
        if isinstance(expected, str) and expected and expected != digest:
            raise ValueError(
                f"{candidate_id}: downloaded sha256 {digest} does not match expectedSha256 {expected}"
            )
        render_metadata = render_dxf_to_png(
            source_file,
            image_file,
            width=IMAGE_WIDTH,
            height=IMAGE_HEIGHT,
            dpi=150,
        )
        prepared.append(
            {
                "candidate": candidate,
                "status": "prepared",
                "sourceFile": source_file,
                "imageFile": image_file,
                "sha256": digest,
                "fileSize": source_file.stat().st_size,
                "renderMetadata": render_metadata,
            }
        )

    annotation_candidates = build_annotation_candidates(
        [item for item in prepared if item["status"] == "prepared"],
        output_root,
    )
    annotation_payload = {
        "schemaVersion": 1,
        "sourceManifest": _relative_to(manifest_path, ROOT),
        "note": "These records are annotation preparation artifacts. They are not reviewed labels and must not be used as model accuracy evidence.",
        "candidates": annotation_candidates,
    }
    (output_root / "annotation-candidates.json").write_text(
        json.dumps(annotation_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    report = {
        "schemaVersion": 1,
        "manifest": _relative_to(manifest_path, ROOT),
        "outputRoot": _relative_to(output_root, ROOT),
        "preparedCount": len(annotation_candidates),
        "skippedCount": len([item for item in prepared if item["status"] == "skipped"]),
        "candidates": [
            _report_item(item, output_root)
            for item in prepared
        ],
    }
    (output_root / "prepare-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def build_annotation_candidates(
    prepared: list[dict[str, Any]],
    output_root: Path,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for item in prepared:
        candidate = item["candidate"]
        image_file = Path(item["imageFile"])
        source_file = Path(item["sourceFile"])
        candidate_id = candidate["id"]
        records.append(
            {
                "id": candidate_id,
                "status": "needs-human-review",
                "sourceTitle": candidate["sourceTitle"],
                "sourceRepository": candidate["sourceRepository"],
                "sourcePath": candidate["sourcePath"],
                "sourceUrl": candidate["sourceUrl"],
                "revision": candidate["revision"],
                "license": candidate["license"],
                "licenseUrl": candidate["licenseUrl"],
                "intendedUse": candidate["intendedUse"],
                "expectedClassesToInspect": candidate["expectedClassesToInspect"],
                "sourceFile": _relative_to(source_file, output_root),
                "imageFile": _relative_to(image_file, output_root),
                "labelFileSuggestion": f"labels/{candidate_id}.txt",
                "sha256": item["sha256"],
                "fileSize": item.get("fileSize"),
                "renderMetadata": item["renderMetadata"],
                "riskNotes": candidate["riskNotes"],
                "nextAction": candidate["nextAction"],
            }
        )
    return records


def download_file(url: str, target: Path) -> None:
    if target.is_file() and target.stat().st_size > 0:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".part")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ShipCAD-public-vision-candidate-preparer/0.1"},
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response, temporary.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_child_path(root: Path, relative_path: str) -> Path:
    resolved_root = root.resolve()
    target = (resolved_root / relative_path).resolve()
    try:
        target.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError(f"path escapes output directory: {relative_path}") from exc
    return target


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Download and render reviewed public vision candidates for manual annotation preparation."
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("datasets/vision/public_candidate_manifest.json"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(".run/vision-candidates"),
    )
    args = parser.parse_args()
    manifest_path = repository_path(args.manifest, "candidate manifest")
    output_root = repository_path(args.output, "candidate output")
    report = prepare_candidates(
        manifest_path=manifest_path,
        output_root=output_root,
    )
    print(
        "Public vision candidates prepared: "
        f"{report['preparedCount']} prepared, {report['skippedCount']} skipped; "
        f"report={output_root / 'prepare-report.json'}"
    )
    return 0


def repository_path(path: Path, description: str) -> Path:
    resolved = (ROOT / path).resolve() if not path.is_absolute() else path.resolve()
    if resolved != ROOT and ROOT not in resolved.parents:
        raise ValueError(f"{description} must stay inside the repository")
    return resolved


def _relative_to(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _report_item(item: dict[str, Any], output_root: Path) -> dict[str, Any]:
    candidate = item["candidate"]
    result = {
        "id": candidate["id"],
        "status": item["status"],
        "sourceUrl": candidate["sourceUrl"],
        "license": candidate["license"],
        "intendedUse": candidate["intendedUse"],
    }
    if item["status"] == "prepared":
        result.update(
            {
                "sourceFile": _relative_to(Path(item["sourceFile"]), output_root),
                "imageFile": _relative_to(Path(item["imageFile"]), output_root),
                "sha256": item["sha256"],
                "fileSize": item["fileSize"],
            }
        )
    else:
        result["reason"] = item.get("reason")
    return result


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as exc:
        print(f"Public vision candidate preparation failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
