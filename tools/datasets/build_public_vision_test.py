from __future__ import annotations

import argparse
import json
import shutil
import sys
import urllib.request
from pathlib import Path

import ezdxf
from ezdxf import bbox


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cad_worker.app.renderer import render_dxf_to_png
from tools.datasets.validate_public_vision_test import (
    file_sha256,
    load_synthetic_source_groups,
    validate_public_manifest,
)
from tools.datasets.validate_vision_dataset import validate_dataset


IMAGE_WIDTH = 1600
IMAGE_HEIGHT = 1200
TITLE_BLOCK_CLASS_ID = 2


def title_block_boxes(
    source: Path,
    render_metadata: dict,
    *,
    image_width: int,
    image_height: int,
) -> list[tuple[float, float, float, float]]:
    document = ezdxf.readfile(source)
    inserts = [
        entity
        for entity in document.modelspace()
        if entity.dxftype() == "INSERT"
        and str(entity.dxf.name).upper() == "ISO_TITLEBLOCK"
    ]
    if not inserts:
        raise ValueError(f"{source} has no ISO_TITLEBLOCK block reference")

    model = render_metadata["modelBounds"]
    raster = render_metadata["rasterBounds"]
    model_width = float(model["maxX"]) - float(model["minX"])
    model_height = float(model["maxY"]) - float(model["minY"])
    raster_width = float(raster["maxX"]) - float(raster["minX"])
    raster_height = float(raster["maxY"]) - float(raster["minY"])
    if min(model_width, model_height, raster_width, raster_height) <= 0:
        raise ValueError("render metadata contains empty bounds")

    boxes: list[tuple[float, float, float, float]] = []
    for insert in inserts:
        extent = bbox.extents([insert], fast=True)
        if not extent.has_data:
            raise ValueError(f"{source} ISO_TITLEBLOCK has no geometric extent")
        left = _map_x(extent.extmin.x, model, raster, model_width, raster_width)
        right = _map_x(extent.extmax.x, model, raster, model_width, raster_width)
        top = _map_y(extent.extmax.y, model, raster, model_height, raster_height)
        bottom = _map_y(extent.extmin.y, model, raster, model_height, raster_height)
        boxes.append(
            (
                _clamp(left, image_width),
                _clamp(top, image_height),
                _clamp(right, image_width),
                _clamp(bottom, image_height),
            )
        )
    return sorted(boxes)


def yolo_label_line(
    *,
    class_id: int,
    box: tuple[float, float, float, float],
    image_width: int,
    image_height: int,
) -> str:
    left, top, right, bottom = box
    if not 0 <= left < right <= image_width:
        raise ValueError("box must fit inside image width")
    if not 0 <= top < bottom <= image_height:
        raise ValueError("box must fit inside image height")
    x_center = ((left + right) / 2) / image_width
    y_center = ((top + bottom) / 2) / image_height
    width = (right - left) / image_width
    height = (bottom - top) / image_height
    return (
        f"{class_id} {x_center:.8f} {y_center:.8f} "
        f"{width:.8f} {height:.8f}"
    )


def build_public_dataset(
    *,
    manifest_path: Path,
    output_root: Path,
    synthetic_manifest: Path | None,
) -> dict:
    document = json.loads(manifest_path.read_text(encoding="utf-8"))
    errors = validate_public_manifest(
        document,
        require_final_count=True,
        synthetic_source_groups=load_synthetic_source_groups(
            synthetic_manifest
        ),
    )
    if errors:
        raise ValueError("public manifest validation failed: " + "; ".join(errors))

    for split in ("train", "val", "test"):
        (output_root / "images" / split).mkdir(parents=True, exist_ok=True)
        (output_root / "labels" / split).mkdir(parents=True, exist_ok=True)
    (output_root / "sources").mkdir(parents=True, exist_ok=True)
    runtime_samples: list[dict] = []
    results: list[dict] = []
    for sample in document["samples"]:
        source = output_root / sample["sourceFile"]
        image = output_root / sample["image"]
        label = output_root / sample["label"]
        _download_verified(sample["sourceUrl"], source, sample["sha256"])
        render_metadata = render_dxf_to_png(
            source,
            image,
            width=IMAGE_WIDTH,
            height=IMAGE_HEIGHT,
            dpi=150,
        )
        boxes = title_block_boxes(
            source,
            render_metadata,
            image_width=IMAGE_WIDTH,
            image_height=IMAGE_HEIGHT,
        )
        label.parent.mkdir(parents=True, exist_ok=True)
        label.write_text(
            "\n".join(
                yolo_label_line(
                    class_id=TITLE_BLOCK_CLASS_ID,
                    box=box,
                    image_width=IMAGE_WIDTH,
                    image_height=IMAGE_HEIGHT,
                )
                for box in boxes
            )
            + "\n",
            encoding="utf-8",
        )
        image_relative = image.relative_to(output_root).as_posix()
        label_relative = label.relative_to(output_root).as_posix()
        runtime_samples.append(
            {
                "annotationStatus": "reviewed",
                "groupId": sample["sourceGroup"],
                "image": image_relative,
                "label": label_relative,
                "license": sample["license"],
                "licenseUrl": sample["licenseUrl"],
                "publicReleaseApproved": True,
                "sha256": file_sha256(image),
                "source": sample.get("sourceTitle", sample["id"]),
                "sourceType": "public",
                "sourceUrl": sample["sourceUrl"],
                "split": "test",
            }
        )
        results.append(
            {
                "id": sample["id"],
                "sourceSha256": file_sha256(source),
                "imageSha256": file_sha256(image),
                "titleBlockCount": len(boxes),
                "boxes": [list(box) for box in boxes],
            }
        )

    shutil.copy2(ROOT / "datasets" / "vision" / "classes.json", output_root / "classes.json")
    shutil.copy2(ROOT / "datasets" / "vision" / "data.yaml", output_root / "data.yaml")
    (output_root / "manifest.json").write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "datasetVersion": document.get("datasetVersion", "0.1.0"),
                "samples": runtime_samples,
            },
            indent=2,
            ensure_ascii=False,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    validation = validate_dataset(output_root, require_samples=True)
    if validation.errors:
        raise RuntimeError(
            "built public dataset is invalid: "
            + "; ".join(validation.errors)
        )
    report = {
        "schemaVersion": 1,
        "manifest": manifest_path.as_posix(),
        "sampleCount": len(results),
        "imageCount": validation.images,
        "boxCount": validation.boxes,
        "results": results,
    }
    (output_root / "build-report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build the frozen public ShipCAD vision test dataset."
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("datasets/vision/public_test_manifest.json"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(".run/public-vision-test"),
    )
    parser.add_argument(
        "--synthetic-manifest",
        type=Path,
        default=Path(".run/vision-dataset/manifest.json"),
    )
    args = parser.parse_args()
    manifest_path = _repository_path(args.manifest, "public manifest")
    output_root = _repository_path(args.output, "public test output")
    synthetic_manifest = _repository_path(
        args.synthetic_manifest,
        "synthetic manifest",
    )
    report = build_public_dataset(
        manifest_path=manifest_path,
        output_root=output_root,
        synthetic_manifest=synthetic_manifest,
    )
    print(
        "Public vision test built: "
        f"{report['sampleCount']} samples, {report['boxCount']} boxes"
    )
    return 0


def _download_verified(url: str, target: Path, expected_hash: str) -> None:
    if target.is_file() and file_sha256(target) == expected_hash:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".part")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ShipCAD-public-vision-test-builder/0.1"},
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response, temporary.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
        actual_hash = file_sha256(temporary)
        if actual_hash != expected_hash:
            raise ValueError(
                f"downloaded sha256 {actual_hash} does not match {expected_hash}"
            )
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def _map_x(value, model, raster, model_width, raster_width) -> float:
    fraction = (float(value) - float(model["minX"])) / model_width
    return float(raster["minX"]) + fraction * raster_width


def _map_y(value, model, raster, model_height, raster_height) -> float:
    fraction = (float(value) - float(model["minY"])) / model_height
    return float(raster["maxY"]) - fraction * raster_height


def _clamp(value: float, maximum: int) -> float:
    return min(max(float(value), 0.0), float(maximum))


def _repository_path(path: Path, description: str) -> Path:
    resolved = (ROOT / path).resolve() if not path.is_absolute() else path.resolve()
    if resolved != ROOT and ROOT not in resolved.parents:
        raise ValueError(f"{description} must stay inside the repository")
    return resolved


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as exc:
        print(f"Public vision test build failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
