from types import SimpleNamespace

import pytest
from PIL import Image

from tools.vision_training.galleries import (
    ensure_gallery_directories,
    match_detection_failures,
    render_failure_galleries,
)
from tools.vision_training.metrics import (
    extract_ultralytics_metrics,
    extract_ultralytics_pr_curves,
    normalize_detection_metrics,
    validate_checkpoint_classes,
)
from tools.vision.evaluate_vision_baseline import (
    collect_prediction_samples,
    confidence_distribution,
    domain_summary_markdown,
    load_yolo_ground_truth,
    release_model_runtime,
    render_precision_recall_curve,
)


CLASS_NAMES = {
    0: "welding_symbol",
    1: "section_marker",
    2: "title_block",
    3: "revision_block",
}


def test_normalizes_every_phase_one_class():
    result = normalize_detection_metrics(
        class_names=CLASS_NAMES,
        precision=[0.1, 0.2, 0.3, 0.4],
        recall=[0.5, 0.6, 0.7, 0.8],
        map50=[0.2, 0.3, 0.4, 0.5],
        map5095=[0.1, 0.15, 0.2, 0.25],
    )

    assert list(result) == [
        "welding_symbol",
        "section_marker",
        "title_block",
        "revision_block",
    ]
    assert result["title_block"]["mAP50"] == 0.4


def test_missing_class_metric_is_explicit():
    result = normalize_detection_metrics(
        class_names=CLASS_NAMES,
        precision=[0.1],
        recall=[0.5],
        map50=[0.2],
        map5095=[0.1],
    )

    assert result["revision_block"] == {
        "status": "not_measured",
        "precision": None,
        "recall": None,
        "mAP50": None,
        "mAP50_95": None,
    }


def test_rejects_checkpoint_with_swapped_class_ids():
    swapped = dict(CLASS_NAMES)
    swapped[0], swapped[1] = swapped[1], swapped[0]

    with pytest.raises(ValueError, match="checkpoint class map mismatch"):
        validate_checkpoint_classes(swapped)


def test_matches_by_class_and_iou_then_sorts_failures():
    ground_truth = [
        {"classId": 0, "xyxy": [0, 0, 10, 10]},
        {"classId": 0, "xyxy": [20, 20, 22, 22]},
        {"classId": 1, "xyxy": [40, 40, 50, 50]},
    ]
    predictions = [
        {"classId": 0, "confidence": 0.6, "xyxy": [0, 0, 10, 10]},
        {"classId": 1, "confidence": 0.7, "xyxy": [0, 0, 10, 10]},
        {"classId": 2, "confidence": 0.9, "xyxy": [60, 60, 70, 70]},
    ]

    false_positives, false_negatives = match_detection_failures(
        ground_truth,
        predictions,
        iou_threshold=0.5,
    )

    assert [item["confidence"] for item in false_positives] == [0.9, 0.7]
    assert [item["classId"] for item in false_negatives] == [0, 1]


def test_gallery_directories_exist_for_every_class(tmp_path):
    roots = ensure_gallery_directories(tmp_path, CLASS_NAMES)

    assert roots["false_positives"][0] == (
        tmp_path / "false_positives" / "welding_symbol"
    )
    for failure_kind in ("false_positives", "false_negatives"):
        for class_name in CLASS_NAMES.values():
            assert (tmp_path / failure_kind / class_name).is_dir()


def test_extracts_metrics_using_reported_class_indices():
    metrics = SimpleNamespace(
        names=CLASS_NAMES,
        box=SimpleNamespace(
            ap_class_index=[0, 2],
            p=[0.1, 0.3],
            r=[0.5, 0.7],
            ap50=[0.2, 0.4],
            ap=[0.1, 0.2],
        ),
        speed={"inference": 4.2},
    )

    result = extract_ultralytics_metrics(metrics)

    assert result["classes"]["welding_symbol"]["precision"] == 0.1
    assert result["classes"]["title_block"]["mAP50"] == 0.4
    assert result["classes"]["section_marker"]["status"] == "not_measured"
    assert result["speedMsPerImage"]["inference"] == 4.2


def test_extracts_per_class_precision_recall_curves():
    metrics = SimpleNamespace(
        names=CLASS_NAMES,
        box=SimpleNamespace(ap_class_index=[0, 2]),
        curves=["Precision-Recall(B)"],
        curves_results=[
            [
                [0.0, 1.0],
                [
                    [1.0, 0.5],
                    [0.8, 0.2],
                ],
                "Recall",
                "Precision",
            ]
        ],
    )

    result = extract_ultralytics_pr_curves(metrics)

    assert result["welding_symbol"]["status"] == "measured"
    assert result["welding_symbol"]["recall"] == [0.0, 1.0]
    assert result["title_block"]["precision"] == [0.8, 0.2]
    assert result["section_marker"]["status"] == "not_measured"


def test_renders_ranked_failure_gallery_images(tmp_path):
    image_path = tmp_path / "drawing.png"
    Image.new("RGB", (100, 100), "white").save(image_path)
    samples = [
        {
            "imagePath": image_path,
            "groundTruth": [
                {"classId": 0, "xyxy": [10, 10, 20, 20]},
            ],
            "predictions": [
                {
                    "classId": 1,
                    "confidence": 0.9,
                    "xyxy": [50, 50, 60, 60],
                }
            ],
        }
    ]

    counts = render_failure_galleries(
        samples,
        tmp_path / "galleries",
        CLASS_NAMES,
        max_examples=1,
    )

    assert counts["false_positives"]["section_marker"] == 1
    assert counts["false_negatives"]["welding_symbol"] == 1
    assert len(
        list(
            (
                tmp_path
                / "galleries"
                / "false_positives"
                / "section_marker"
            ).glob("*.png")
        )
    ) == 1


def test_loads_normalized_yolo_labels_as_pixel_boxes(tmp_path):
    label_path = tmp_path / "drawing.txt"
    label_path.write_text("2 0.5 0.5 0.4 0.2\n", encoding="utf-8")

    result = load_yolo_ground_truth(label_path, width=200, height=100)

    assert result == [{"classId": 2, "xyxy": [60.0, 40.0, 140.0, 60.0]}]


def test_confidence_distribution_has_fixed_bins():
    result = confidence_distribution(
        [
            {"confidence": 0.0},
            {"confidence": 0.19},
            {"confidence": 0.2},
            {"confidence": 0.99},
            {"confidence": 1.0},
        ],
        bin_count=5,
    )

    assert result["edges"] == [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
    assert result["counts"] == [2, 1, 0, 0, 2]


def test_releases_selected_ultralytics_runtime_references():
    model = SimpleNamespace(
        validator=object(),
        predictor=object(),
        metrics=object(),
    )

    release_model_runtime(model, "validator", "predictor")

    assert model.validator is None
    assert model.predictor is None
    assert model.metrics is not None

    release_model_runtime(model, "metrics")

    assert model.metrics is None


def test_collects_predictions_from_streamed_directory(tmp_path):
    dataset_root = tmp_path / "dataset"
    image_directory = dataset_root / "images" / "test"
    label_directory = dataset_root / "labels" / "test"
    image_directory.mkdir(parents=True)
    label_directory.mkdir(parents=True)
    image_path = image_directory / "drawing.png"
    Image.new("RGB", (100, 80), "white").save(image_path)
    (label_directory / "drawing.txt").write_text(
        "2 0.5 0.5 0.4 0.2\n",
        encoding="utf-8",
    )

    class StreamingModel:
        def predict(self, **kwargs):
            self.arguments = kwargs
            return iter(
                [
                    SimpleNamespace(
                        path=str(image_path),
                        orig_shape=(80, 100),
                        boxes=None,
                    )
                ]
            )

    model = StreamingModel()
    samples = collect_prediction_samples(
        model,
        dataset_root,
        "test",
        confidence=0.25,
    )

    assert model.arguments["source"] == image_directory.as_posix()
    assert model.arguments["stream"] is True
    assert len(samples) == 1
    assert samples[0]["imagePath"] == image_path.resolve()


def test_domain_summary_keeps_missing_classes_and_curve_links():
    metrics = {
        "classes": {
            name: {
                "status": "not_measured",
                "precision": None,
                "recall": None,
                "mAP50": None,
                "mAP50_95": None,
            }
            for name in CLASS_NAMES.values()
        }
    }

    summary = domain_summary_markdown(
        domain_name="synthetic-test",
        metrics=metrics,
        gallery_counts={
            "false_positives": {name: 0 for name in CLASS_NAMES.values()},
            "false_negatives": {name: 0 for name in CLASS_NAMES.values()},
        },
        confidence_threshold=0.25,
    )

    assert "| revision_block | not_measured |" in summary
    assert "[welding_symbol](pr_curves/welding_symbol.png)" in summary
    assert "[Confusion matrix](confusion_matrix.png)" in summary
    assert "confidence threshold `0.25`" in summary


def test_renders_precision_recall_curve_without_plotting_dependency(tmp_path):
    destination = tmp_path / "curve.png"

    render_precision_recall_curve(
        destination,
        "welding_symbol",
        {
            "status": "measured",
            "recall": [0.0, 0.5, 1.0],
            "precision": [1.0, 0.8, 0.2],
        },
    )

    assert destination.is_file()
    with Image.open(destination) as image:
        assert image.size == (800, 600)
