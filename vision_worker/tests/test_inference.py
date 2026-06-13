from vision_worker.app.config import InferenceConfig
from vision_worker.app.contracts import Detection, ModelMetadata, TileMetadata


def test_default_inference_configuration():
    config = InferenceConfig.from_environment({})

    assert config.tile_width == 1024
    assert config.tile_height == 1024
    assert config.tile_overlap == 0.2
    assert config.nms_iou == 0.5
    assert config.large_class_ids == frozenset({2, 3})
    assert config.small_class_ids == frozenset({0, 1})


def test_detection_serializes_inference_source():
    detection = Detection(
        class_id=0,
        class_name="welding_symbol",
        confidence=0.8,
        xyxy=(10.0, 20.0, 30.0, 40.0),
        inference_path="tile",
        tile=TileMetadata(x=0, y=0, width=1024, height=1024),
    )

    assert detection.to_api()["inferencePath"] == "tile"
    assert detection.to_api()["tile"]["width"] == 1024


def test_model_metadata_does_not_serialize_local_path():
    metadata = ModelMetadata(
        model_id="shipcad-yolov8n-phase1",
        sha256="a" * 64,
        class_names=(
            "welding_symbol",
            "section_marker",
            "title_block",
            "revision_block",
        ),
    )

    assert metadata.to_api() == {
        "modelId": "shipcad-yolov8n-phase1",
        "sha256": "a" * 64,
        "classNames": [
            "welding_symbol",
            "section_marker",
            "title_block",
            "revision_block",
        ],
    }
