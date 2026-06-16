import pytest
from PIL import Image

from vision_worker.app.config import InferenceConfig
from vision_worker.app.contracts import Detection, ModelMetadata, TileMetadata
from vision_worker.app.inference import run_dual_path_inference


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


class FakeValue:
    def __init__(self, value):
        self.value = value

    def item(self):
        return self.value


class FakeList:
    def __init__(self, values):
        self.values = values

    def tolist(self):
        return self.values


class FakeBox:
    def __init__(self, class_id, confidence, xyxy):
        self.cls = [FakeValue(class_id)]
        self.conf = [FakeValue(confidence)]
        self.xyxy = [FakeList(xyxy)]


class FakeResult:
    def __init__(self, detections):
        self.boxes = [FakeBox(*detection) for detection in detections]


class FakeModel:
    def __init__(self):
        self.results = []
        self.calls = 0
        self.fail_on_call = None

    def queue_result(self, detections):
        self.results.append([FakeResult(detections)])

    def predict(self, image, **kwargs):
        self.calls += 1
        if self.fail_on_call == self.calls:
            raise RuntimeError("synthetic model failure")
        return self.results.pop(0) if self.results else [FakeResult([])]


@pytest.fixture
def fake_model():
    return FakeModel()


def test_full_path_keeps_only_large_classes(fake_model):
    image = Image.new("RGB", (1600, 1200), "white")
    fake_model.queue_result(
        [
            (2, 0.9, (100, 100, 500, 300)),
            (0, 0.8, (10, 10, 20, 20)),
        ]
    )

    detections = run_dual_path_inference(
        image,
        fake_model,
        InferenceConfig(),
        confidence=0.25,
    )

    assert any(
        item.class_name == "title_block" and item.inference_path == "full"
        for item in detections
    )
    assert not any(
        item.class_name == "welding_symbol" and item.inference_path == "full"
        for item in detections
    )


def test_tile_path_maps_small_class_to_source_coordinates(fake_model):
    image = Image.new("RGB", (1600, 1200), "white")
    fake_model.queue_result([])
    fake_model.queue_result([(0, 0.8, (10, 20, 110, 220))])

    detections = run_dual_path_inference(
        image,
        fake_model,
        InferenceConfig(),
        confidence=0.25,
    )

    assert len(detections) == 1
    assert detections[0].class_name == "welding_symbol"
    assert detections[0].inference_path == "tile"
    assert detections[0].xyxy == (10, 20, 110, 220)
    assert detections[0].tile == TileMetadata(0, 0, 1024, 1024)


def test_tile_failure_aborts_whole_request(fake_model):
    image = Image.new("RGB", (1600, 1200), "white")
    fake_model.fail_on_call = 2

    with pytest.raises(RuntimeError, match="tile inference failed at index 0"):
        run_dual_path_inference(
            image,
            fake_model,
            InferenceConfig(),
            confidence=0.25,
        )
