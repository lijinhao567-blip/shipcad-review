from __future__ import annotations

from collections.abc import Sequence

from vision_worker.app.model import PHASE_ONE_CLASSES


EXPECTED_CLASSES = dict(enumerate(PHASE_ONE_CLASSES))


def validate_checkpoint_classes(names) -> None:
    if isinstance(names, dict):
        try:
            normalized = {int(key): value for key, value in names.items()}
        except (TypeError, ValueError) as exc:
            raise ValueError(f"checkpoint class map mismatch: {names}") from exc
    else:
        try:
            normalized = dict(enumerate(names))
        except TypeError as exc:
            raise ValueError(f"checkpoint class map mismatch: {names}") from exc
    if normalized != EXPECTED_CLASSES:
        raise ValueError(f"checkpoint class map mismatch: {normalized}")


def normalize_detection_metrics(
    *,
    class_names: dict[int, str],
    precision: Sequence,
    recall: Sequence,
    map50: Sequence,
    map5095: Sequence,
) -> dict[str, dict]:
    validate_checkpoint_classes(class_names)
    result: dict[str, dict] = {}
    for class_id, class_name in EXPECTED_CLASSES.items():
        values = (
            _value_at(precision, class_id),
            _value_at(recall, class_id),
            _value_at(map50, class_id),
            _value_at(map5095, class_id),
        )
        if any(value is None for value in values):
            result[class_name] = {
                "status": "not_measured",
                "precision": None,
                "recall": None,
                "mAP50": None,
                "mAP50_95": None,
            }
            continue
        result[class_name] = {
            "status": "measured",
            "precision": values[0],
            "recall": values[1],
            "mAP50": values[2],
            "mAP50_95": values[3],
        }
    return result


def extract_ultralytics_metrics(metrics) -> dict:
    validate_checkpoint_classes(metrics.names)
    class_indices = [
        int(value)
        for value in getattr(metrics.box, "ap_class_index", [])
    ]
    aligned = {
        field: {
            class_id: values[position]
            for position, class_id in enumerate(class_indices)
        }
        for field, values in (
            ("precision", metrics.box.p),
            ("recall", metrics.box.r),
            ("map50", metrics.box.ap50),
            ("map5095", metrics.box.ap),
        )
    }
    return {
        "classes": normalize_detection_metrics(
            class_names=EXPECTED_CLASSES,
            precision=aligned["precision"],
            recall=aligned["recall"],
            map50=aligned["map50"],
            map5095=aligned["map5095"],
        ),
        "overall": {
            str(key): float(value)
            for key, value in getattr(metrics, "results_dict", {}).items()
        },
        "speedMsPerImage": {
            str(key): float(value)
            for key, value in getattr(metrics, "speed", {}).items()
        },
    }


def extract_ultralytics_pr_curves(metrics) -> dict[str, dict]:
    validate_checkpoint_classes(metrics.names)
    result = {
        class_name: {
            "status": "not_measured",
            "recall": None,
            "precision": None,
        }
        for class_name in PHASE_ONE_CLASSES
    }
    curve_index = next(
        (
            index
            for index, name in enumerate(getattr(metrics, "curves", []))
            if str(name).startswith("Precision-Recall")
        ),
        None,
    )
    if curve_index is None:
        return result

    recall_axis, precision_rows, _, _ = metrics.curves_results[curve_index]
    recall_values = [float(value) for value in recall_axis]
    class_indices = [
        int(value)
        for value in getattr(metrics.box, "ap_class_index", [])
    ]
    for position, class_id in enumerate(class_indices):
        if class_id not in EXPECTED_CLASSES or position >= len(precision_rows):
            continue
        class_name = EXPECTED_CLASSES[class_id]
        result[class_name] = {
            "status": "measured",
            "recall": recall_values,
            "precision": [
                float(value)
                for value in precision_rows[position]
            ],
        }
    return result


def _value_at(values: Sequence, index: int) -> float | None:
    try:
        return float(values[index])
    except (IndexError, KeyError, TypeError):
        return None
