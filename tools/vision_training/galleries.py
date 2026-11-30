from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from vision_worker.app.geometry import intersection_over_union


FAILURE_KINDS = ("false_positives", "false_negatives")


def ensure_gallery_directories(
    output_root: Path,
    class_names: dict[int, str],
) -> dict[str, dict[int, Path]]:
    roots: dict[str, dict[int, Path]] = {}
    for failure_kind in FAILURE_KINDS:
        roots[failure_kind] = {}
        for class_id, class_name in sorted(class_names.items()):
            directory = output_root / failure_kind / class_name
            directory.mkdir(parents=True, exist_ok=True)
            roots[failure_kind][class_id] = directory
    return roots


def match_detection_failures(
    ground_truth: list[dict],
    predictions: list[dict],
    *,
    iou_threshold: float = 0.5,
) -> tuple[list[dict], list[dict]]:
    if not 0 <= iou_threshold <= 1:
        raise ValueError("IoU threshold must be between 0 and 1")

    unmatched_ground_truth = set(range(len(ground_truth)))
    false_positives: list[dict] = []
    ordered_predictions = sorted(
        predictions,
        key=lambda item: float(item["confidence"]),
        reverse=True,
    )
    for prediction in ordered_predictions:
        candidates = [
            index
            for index in unmatched_ground_truth
            if int(ground_truth[index]["classId"]) == int(prediction["classId"])
        ]
        best_index = None
        best_iou = -1.0
        for index in candidates:
            overlap = intersection_over_union(
                tuple(float(value) for value in prediction["xyxy"]),
                tuple(float(value) for value in ground_truth[index]["xyxy"]),
            )
            if overlap > best_iou:
                best_iou = overlap
                best_index = index
        if best_index is not None and best_iou >= iou_threshold:
            unmatched_ground_truth.remove(best_index)
        else:
            false_positives.append(dict(prediction))

    false_negatives = [
        dict(ground_truth[index])
        for index in unmatched_ground_truth
    ]
    false_negatives.sort(key=_box_area)
    return false_positives, false_negatives


def render_failure_galleries(
    samples: list[dict],
    output_root: Path,
    class_names: dict[int, str],
    *,
    iou_threshold: float = 0.5,
    max_examples: int = 50,
) -> dict[str, dict[str, int]]:
    if max_examples <= 0:
        raise ValueError("max_examples must be positive")
    directories = ensure_gallery_directories(output_root, class_names)
    collected: dict[str, dict[int, list[dict]]] = {
        failure_kind: {
            class_id: []
            for class_id in class_names
        }
        for failure_kind in FAILURE_KINDS
    }
    for sample in samples:
        false_positives, false_negatives = match_detection_failures(
            sample["groundTruth"],
            sample["predictions"],
            iou_threshold=iou_threshold,
        )
        for failure_kind, failures in (
            ("false_positives", false_positives),
            ("false_negatives", false_negatives),
        ):
            for failure in failures:
                class_id = int(failure["classId"])
                if class_id not in class_names:
                    raise ValueError(f"unknown class ID in gallery sample: {class_id}")
                collected[failure_kind][class_id].append(
                    {
                        "imagePath": Path(sample["imagePath"]),
                        "failure": failure,
                    }
                )

    counts: dict[str, dict[str, int]] = {
        failure_kind: {}
        for failure_kind in FAILURE_KINDS
    }
    for failure_kind in FAILURE_KINDS:
        for class_id, class_name in class_names.items():
            items = collected[failure_kind][class_id]
            if failure_kind == "false_positives":
                items.sort(
                    key=lambda item: float(item["failure"]["confidence"]),
                    reverse=True,
                )
            else:
                items.sort(key=lambda item: _box_area(item["failure"]))
            counts[failure_kind][class_name] = len(items)
            for rank, item in enumerate(items[:max_examples], start=1):
                _render_failure(
                    item["imagePath"],
                    item["failure"],
                    directories[failure_kind][class_id],
                    failure_kind,
                    class_name,
                    rank,
                )
    return counts


def _render_failure(
    image_path: Path,
    failure: dict,
    output_directory: Path,
    failure_kind: str,
    class_name: str,
    rank: int,
) -> None:
    with Image.open(image_path) as source:
        image = source.convert("RGB")
    draw = ImageDraw.Draw(image)
    color = "#c62828" if failure_kind == "false_positives" else "#ef6c00"
    coordinates = tuple(float(value) for value in failure["xyxy"])
    draw.rectangle(coordinates, outline=color, width=4)
    label = class_name
    if failure_kind == "false_positives":
        label += f" {float(failure['confidence']):.3f}"
    draw.text(
        (coordinates[0] + 4, max(0.0, coordinates[1] - 14)),
        label,
        fill=color,
    )
    safe_stem = "".join(
        character if character.isalnum() or character in "-_" else "_"
        for character in image_path.stem
    )
    image.save(output_directory / f"{rank:03d}-{safe_stem}.png")


def _box_area(item: dict) -> float:
    left, top, right, bottom = (float(value) for value in item["xyxy"])
    return max(0.0, right - left) * max(0.0, bottom - top)
