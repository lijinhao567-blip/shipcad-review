from __future__ import annotations

import hashlib
import json
import math
import random
import shutil
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image

from tools.datasets.validate_vision_dataset import validate_dataset

from .coordinates import cad_to_raster_box, clip_box, to_yolo_box
from .manifest import GENERATOR_VERSION, sha256, split_group_ids, write_json
from .previews import write_box_preview, write_yolo_label_preview
from .rendering import render_source_variants
from .sources import SUPPORTED_TEMPLATES, build_source
from .tiles import targets_for_tile, tile_windows
from .types import Bounds, VisionTarget


ROOT = Path(__file__).resolve().parents[2]
RUN_ROOT = (ROOT / ".run").resolve()
VISION_RESOURCES = ROOT / "datasets" / "vision"


@dataclass(frozen=True)
class RasterTarget:
    target: VisionTarget
    bounds: Bounds


def safe_clean_output(output_root: Path) -> None:
    resolved = output_root.resolve()
    if resolved == RUN_ROOT or RUN_ROOT not in resolved.parents:
        raise ValueError("clean output must stay inside the repository .run directory")
    if resolved.exists():
        shutil.rmtree(resolved)


def generate_dataset(
    config: dict[str, Any],
    output_root: Path,
    *,
    source_limit: int | None = None,
    minimum_observations_per_class: int | None = None,
) -> dict[str, Any]:
    source_count = source_limit or int(config["sourceCount"])
    if source_count < 3:
        raise ValueError("vision dataset generation requires at least three sources")
    if output_root.exists() and any(output_root.iterdir()):
        raise ValueError(f"output directory is not empty: {output_root}")

    split_counts = (
        _smoke_split_counts(source_count)
        if source_limit is not None
        else dict(config["splitSourceCounts"])
    )
    group_ids = [f"vision-source-{index:04d}" for index in range(1, source_count + 1)]
    group_splits = split_group_ids(group_ids, split_counts, int(config["seed"]))
    _prepare_output(output_root)

    samples: list[dict[str, Any]] = []
    unique_target_counts: Counter[str] = Counter()
    observation_counts: Counter[str] = Counter()
    template_counts: Counter[str] = Counter()
    box_area_fractions: dict[str, list[float]] = {
        class_name: [] for class_name in config["classNames"]
    }
    preview_count = 0

    for index, group_id in enumerate(group_ids):
        template = config["templates"][index % len(config["templates"])]
        seed = int(config["seed"]) + index
        split = group_splits[group_id]
        template_counts[template] += 1
        source_path = output_root / "sources" / f"{group_id}.dxf"
        source = build_source(template, seed, group_id, source_path)
        source_hash = sha256(source_path)
        unique_target_counts.update(target.class_name for target in source.targets)
        source_samples, source_observations, areas, wrote_preview = _generate_source_observations(
            source=source,
            source_path=source_path,
            source_hash=source_hash,
            split=split,
            config=config,
            output_root=output_root,
            preview_index=preview_count,
        )
        samples.extend(source_samples)
        observation_counts.update(source_observations)
        for class_name, values in areas.items():
            box_area_fractions[class_name].extend(values)
        if wrote_preview:
            preview_count += 1

    samples.sort(key=lambda item: item["image"])
    statistics = {
        "sourceGroups": dict(sorted(Counter(group_splits.values()).items())),
        "uniqueCadTargetsByClass": _complete_counts(
            config["classNames"], unique_target_counts
        ),
        "renderedObservationsByClass": _complete_counts(
            config["classNames"], observation_counts
        ),
        "negativeImages": sum(not sample["targetIds"] for sample in samples),
        "imagesByChannel": dict(
            sorted(Counter(sample["channel"] for sample in samples).items())
        ),
        "sourceTemplates": dict(sorted(template_counts.items())),
        "boxAreaFractionByClass": {
            class_name: _distribution(box_area_fractions[class_name])
            for class_name in config["classNames"]
        },
    }
    manifest = {
        "schemaVersion": 2,
        "datasetVersion": config["datasetVersion"],
        "generatorVersion": GENERATOR_VERSION,
        "configurationSha256": _document_sha256(config),
        "classesSha256": sha256(output_root / "classes.json"),
        "statistics": statistics,
        "samples": samples,
    }
    write_json(output_root / "manifest.json", manifest)
    write_json(output_root / "statistics.json", statistics)

    required_minimum = (
        int(config["minimumObservationsPerClass"])
        if minimum_observations_per_class is None
        else minimum_observations_per_class
    )
    result = validate_dataset(
        output_root,
        require_samples=True,
        minimum_observations_per_class=required_minimum,
    )
    if result.errors:
        raise RuntimeError(
            "generated vision dataset failed validation: " + "; ".join(result.errors)
        )
    return statistics


def _prepare_output(output_root: Path) -> None:
    output_root.mkdir(parents=True, exist_ok=True)
    for split in ("train", "val", "test"):
        (output_root / "images" / split).mkdir(parents=True, exist_ok=True)
        (output_root / "labels" / split).mkdir(parents=True, exist_ok=True)
    (output_root / "sources").mkdir(parents=True, exist_ok=True)
    (output_root / "previews").mkdir(parents=True, exist_ok=True)
    (output_root / ".work").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(VISION_RESOURCES / "classes.json", output_root / "classes.json")
    shutil.copyfile(VISION_RESOURCES / "data.yaml", output_root / "data.yaml")


def _generate_source_observations(
    *,
    source,
    source_path: Path,
    source_hash: str,
    split: str,
    config: dict[str, Any],
    output_root: Path,
    preview_index: int,
) -> tuple[list[dict[str, Any]], Counter[str], dict[str, list[float]], bool]:
    work_dir = output_root / ".work" / source.group_id
    render = config["render"]
    metadata, variant_paths = render_source_variants(
        source_path,
        work_dir,
        width=int(render["width"]),
        height=int(render["height"]),
        count=int(render["variantsPerSource"]),
        seed=source.seed,
    )
    image_width = int(metadata["width"])
    image_height = int(metadata["height"])
    model_bounds = _bounds(metadata["modelBounds"])
    raster_bounds = _bounds(metadata["rasterBounds"])
    raster_targets = [
        RasterTarget(
            target,
            clip_box(
                cad_to_raster_box(
                    target.cad_bounds,
                    model_bounds,
                    image_width,
                    image_height,
                    raster_bounds,
                ),
                image_width,
                image_height,
            ),
        )
        for target in source.targets
    ]
    samples: list[dict[str, Any]] = []
    observation_counts: Counter[str] = Counter()
    area_fractions: dict[str, list[float]] = {
        class_name: [] for class_name in config["classNames"]
    }

    final_variant_paths: list[Path] = []
    for variant_index, temporary_path in enumerate(variant_paths):
        stem = f"{source.group_id}-full-v{variant_index:02d}"
        image_path = output_root / "images" / split / f"{stem}.png"
        temporary_path.replace(image_path)
        final_variant_paths.append(image_path)
        large_targets = [
            item for item in raster_targets if item.target.class_id in {2, 3}
        ]
        label_path = output_root / "labels" / split / f"{stem}.txt"
        _write_labels(
            label_path,
            large_targets,
            image_width,
            image_height,
            observation_counts,
            area_fractions,
        )
        samples.append(
            _sample(
                output_root=output_root,
                image_path=image_path,
                label_path=label_path,
                split=split,
                channel="full",
                source=source,
                source_hash=source_hash,
                render_variant=variant_index,
                targets=large_targets,
            )
        )
        tile_samples = _generate_tiles(
            image_path=image_path,
            split=split,
            variant_index=variant_index,
            raster_targets=raster_targets,
            source=source,
            source_hash=source_hash,
            config=config,
            output_root=output_root,
            observation_counts=observation_counts,
            area_fractions=area_fractions,
        )
        samples.extend(tile_samples)

    wrote_preview = preview_index < 10
    if wrote_preview:
        write_box_preview(
            final_variant_paths[0],
            output_root / "previews" / f"{source.group_id}-full-v00.png",
            [(item.target.class_name, item.bounds) for item in raster_targets],
        )
        tile_preview = next(
            (
                sample
                for sample in samples
                if sample["channel"] == "tile" and sample["targetIds"]
            ),
            None,
        )
        if tile_preview is not None:
            tile_image = output_root / tile_preview["image"]
            tile_label = output_root / tile_preview["label"]
            write_yolo_label_preview(
                tile_image,
                tile_label,
                output_root
                / "previews"
                / f"{Path(tile_preview['image']).stem}-preview.png",
                list(config["classNames"]),
            )
    shutil.rmtree(work_dir)
    return samples, observation_counts, area_fractions, wrote_preview


def _generate_tiles(
    *,
    image_path: Path,
    split: str,
    variant_index: int,
    raster_targets: list[RasterTarget],
    source,
    source_hash: str,
    config: dict[str, Any],
    output_root: Path,
    observation_counts: Counter[str],
    area_fractions: dict[str, list[float]],
) -> list[dict[str, Any]]:
    tile_config = config["tile"]
    with Image.open(image_path) as opened:
        image = opened.convert("RGB")
    windows = tile_windows(
        image.width,
        image.height,
        int(tile_config["width"]),
        int(tile_config["height"]),
        float(tile_config["overlap"]),
    )
    small_targets = [
        item for item in raster_targets if item.target.class_id in {0, 1}
    ]
    by_id = {item.target.target_id: item for item in small_targets}
    target_boxes = [(item.target.target_id, item.bounds) for item in small_targets]
    positives: list[tuple[int, Bounds, list[RasterTarget]]] = []
    negatives: list[tuple[int, Bounds, list[RasterTarget]]] = []
    for window_index, window in enumerate(windows):
        kept = targets_for_tile(
            target_boxes,
            window,
            float(tile_config["minimumRetainedFraction"]),
        )
        mapped = [
            RasterTarget(by_id[target_id].target, bounds)
            for target_id, bounds in kept
        ]
        item = (window_index, window, mapped)
        (positives if mapped else negatives).append(item)

    negative_count = min(
        len(negatives),
        math.ceil(len(positives) * float(tile_config["negativeTileRatio"])),
    )
    selected_negatives = random.Random(
        source.seed + variant_index * 10007
    ).sample(negatives, negative_count) if negative_count else []
    selected = sorted(positives + selected_negatives, key=lambda item: item[0])
    samples: list[dict[str, Any]] = []
    for window_index, window, targets in selected:
        stem = (
            f"{source.group_id}-tile-{window_index:03d}-v{variant_index:02d}"
        )
        image_output = output_root / "images" / split / f"{stem}.png"
        label_output = output_root / "labels" / split / f"{stem}.txt"
        crop = image.crop(
            (
                round(window.min_x),
                round(window.min_y),
                round(window.max_x),
                round(window.max_y),
            )
        )
        crop.save(image_output, format="PNG")
        _write_labels(
            label_output,
            targets,
            crop.width,
            crop.height,
            observation_counts,
            area_fractions,
        )
        sample = _sample(
            output_root=output_root,
            image_path=image_output,
            label_path=label_output,
            split=split,
            channel="tile",
            source=source,
            source_hash=source_hash,
            render_variant=variant_index,
            targets=targets,
        )
        sample["tile"] = {
            "x": round(window.min_x),
            "y": round(window.min_y),
            "width": crop.width,
            "height": crop.height,
        }
        samples.append(sample)
    return samples


def _write_labels(
    path: Path,
    targets: list[RasterTarget],
    image_width: int,
    image_height: int,
    observation_counts: Counter[str],
    area_fractions: dict[str, list[float]],
) -> None:
    lines: list[str] = []
    for item in sorted(
        targets,
        key=lambda value: (value.target.class_id, value.target.target_id),
    ):
        normalized = to_yolo_box(item.bounds, image_width, image_height)
        lines.append(
            f"{item.target.class_id} "
            + " ".join(f"{value:.10f}" for value in normalized)
        )
        observation_counts[item.target.class_name] += 1
        area_fractions[item.target.class_name].append(normalized[2] * normalized[3])
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def _sample(
    *,
    output_root: Path,
    image_path: Path,
    label_path: Path,
    split: str,
    channel: str,
    source,
    source_hash: str,
    render_variant: int,
    targets: list[RasterTarget],
) -> dict[str, Any]:
    return {
        "image": image_path.relative_to(output_root).as_posix(),
        "label": label_path.relative_to(output_root).as_posix(),
        "split": split,
        "channel": channel,
        "groupId": source.group_id,
        "scenarioId": source.scenario_id,
        "seed": source.seed,
        "renderVariant": render_variant,
        "sourceType": "synthetic",
        "source": "Self-created deterministic CAD fixture generated by ShipCAD.",
        "license": "AGPL-3.0-only",
        "publicReleaseApproved": True,
        "annotationStatus": "reviewed",
        "sha256": sha256(image_path),
        "sourceDxfSha256": source_hash,
        "targetIds": [item.target.target_id for item in targets],
    }


def _bounds(document: dict[str, Any]) -> Bounds:
    return Bounds(
        float(document["minX"]),
        float(document["minY"]),
        float(document["maxX"]),
        float(document["maxY"]),
    )


def _smoke_split_counts(source_count: int) -> dict[str, int]:
    test = max(1, int(source_count * 0.15))
    val = max(1, round(source_count * 0.15))
    train = source_count - val - test
    if train < 1:
        raise ValueError("source limit must leave at least one group per split")
    return {"train": train, "val": val, "test": test}


def _complete_counts(
    class_names: list[str],
    counts: Counter[str],
) -> dict[str, int]:
    return {class_name: int(counts[class_name]) for class_name in class_names}


def _distribution(values: list[float]) -> dict[str, float | int | None]:
    if not values:
        return {"count": 0, "min": None, "median": None, "max": None}
    ordered = sorted(values)
    middle = len(ordered) // 2
    median = (
        ordered[middle]
        if len(ordered) % 2
        else (ordered[middle - 1] + ordered[middle]) / 2
    )
    return {
        "count": len(ordered),
        "min": round(ordered[0], 10),
        "median": round(median, 10),
        "max": round(ordered[-1], 10),
    }


def _document_sha256(document: dict[str, Any]) -> str:
    encoded = json.dumps(
        document,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
