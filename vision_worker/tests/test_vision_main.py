from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from vision_worker.app import main as main_module
from vision_worker.app.contracts import Detection, ModelMetadata
from vision_worker.app.inference import InferenceError
from vision_worker.app.main import app, capabilities
from vision_worker.app.model import (
    PHASE_ONE_CLASSES,
    file_sha256,
    load_model_bundle,
    validate_model_classes,
)


client = TestClient(app)


def valid_png_bytes() -> bytes:
    output = BytesIO()
    Image.new("RGB", (64, 48), "white").save(output, format="PNG")
    return output.getvalue()


def fake_metadata() -> ModelMetadata:
    return ModelMetadata(
        model_id="shipcad-yolov8n-phase1",
        sha256="a" * 64,
        class_names=PHASE_ONE_CLASSES,
    )


def test_capabilities_reports_unconfigured_model_without_local_path(monkeypatch):
    monkeypatch.delenv("YOLO_MODEL_PATH", raising=False)

    result = capabilities()

    assert result["engine"] == "ultralytics-yolov8"
    assert result["license"] == "AGPL-3.0"
    assert result["modelConfigured"] is False
    assert result["classNames"] == list(PHASE_ONE_CLASSES)
    assert result["inferencePaths"]["full"] == ["title_block", "revision_block"]
    assert result["inferencePaths"]["tile"] == ["welding_symbol", "section_marker"]
    assert result["quality"]["role"] == "visual-evidence"
    assert result["quality"]["accuracyClaim"] == "not-validated-for-production"
    assert "does not make review decisions" in result["quality"]["limitations"][0]
    assert "modelPath" not in result


def test_load_model_requires_configured_path(monkeypatch):
    monkeypatch.delenv("YOLO_MODEL_PATH", raising=False)
    load_model_bundle.cache_clear()

    with pytest.raises(RuntimeError, match="YOLO_MODEL_PATH is not configured"):
        load_model_bundle()


def test_load_model_rejects_missing_weight_file(monkeypatch, tmp_path):
    monkeypatch.setenv("YOLO_MODEL_PATH", str(tmp_path / "missing.pt"))
    load_model_bundle.cache_clear()

    with pytest.raises(RuntimeError, match="does not exist"):
        load_model_bundle()


def test_detect_returns_model_and_inference_metadata(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "load_model_bundle",
        lambda: (object(), fake_metadata()),
    )
    monkeypatch.setattr(
        main_module,
        "run_dual_path_inference",
        lambda image, model, config, confidence: [
            Detection(
                class_id=2,
                class_name="title_block",
                confidence=0.9,
                xyxy=(5.0, 6.0, 40.0, 30.0),
                inference_path="full",
                tile=None,
            )
        ],
    )

    response = client.post(
        "/detect?confidence=0.25",
        files={"file": ("drawing.png", valid_png_bytes(), "image/png")},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["model"]["modelId"] == "shipcad-yolov8n-phase1"
    assert payload["detections"][0]["inferencePath"] == "full"
    assert payload["inference"] == {
        "tileWidth": 1024,
        "tileHeight": 1024,
        "tileOverlap": 0.2,
        "nmsIou": 0.5,
    }


def test_detect_rejects_decompression_bomb_sized_image(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "decode_image",
        lambda _: Image.new("RGB", (5000, 5000)),
    )

    response = client.post(
        "/detect",
        files={"file": ("drawing.png", b"valid-placeholder", "image/png")},
    )

    assert response.status_code == 400
    assert "pixel limit" in response.json()["detail"]


def test_detect_reports_tile_failure_as_422(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "load_model_bundle",
        lambda: (object(), fake_metadata()),
    )

    def raising_tile_failure(*args, **kwargs):
        raise InferenceError("tile inference failed")

    monkeypatch.setattr(
        main_module,
        "run_dual_path_inference",
        raising_tile_failure,
    )

    response = client.post(
        "/detect",
        files={"file": ("drawing.png", valid_png_bytes(), "image/png")},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "YOLOv8 detection failed: tile inference failed"


def test_detect_does_not_expose_internal_inference_error(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "load_model_bundle",
        lambda: (object(), fake_metadata()),
    )

    def raising_internal_failure(*args, **kwargs):
        raise RuntimeError(r"CUDA cache failure at D:\private\models\phase-one.pt")

    monkeypatch.setattr(
        main_module,
        "run_dual_path_inference",
        raising_internal_failure,
    )

    response = client.post(
        "/detect",
        files={"file": ("drawing.png", valid_png_bytes(), "image/png")},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "YOLOv8 detection failed."
    assert "D:\\" not in response.text


def test_detect_does_not_expose_model_path_on_load_failure(monkeypatch):
    def raising_model_failure():
        raise RuntimeError(r"YOLO model file does not exist: D:\private\models\phase-one.pt")

    monkeypatch.setattr(
        main_module,
        "load_model_bundle",
        raising_model_failure,
    )

    response = client.post(
        "/detect",
        files={"file": ("drawing.png", valid_png_bytes(), "image/png")},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "YOLO model is unavailable or invalid."
    assert "D:\\" not in response.text


def test_detect_rejects_non_image_mime_type():
    response = client.post(
        "/detect",
        files={"file": ("drawing.png", valid_png_bytes(), "text/plain")},
    )

    assert response.status_code == 400
    assert "content type" in response.json()["detail"]


def test_accepts_exact_phase_one_taxonomy():
    validate_model_classes(
        {
            0: "welding_symbol",
            1: "section_marker",
            2: "title_block",
            3: "revision_block",
        }
    )

    assert PHASE_ONE_CLASSES == (
        "welding_symbol",
        "section_marker",
        "title_block",
        "revision_block",
    )


@pytest.mark.parametrize(
    "names",
    [
        {0: "welding_symbol", 1: "section_marker"},
        {
            0: "section_marker",
            1: "welding_symbol",
            2: "title_block",
            3: "revision_block",
        },
        {
            0: "welding_symbol",
            1: "section_marker",
            2: "title_block",
            3: "revision_table",
        },
        {
            1: "welding_symbol",
            2: "section_marker",
            3: "title_block",
            4: "revision_block",
        },
    ],
)
def test_rejects_taxonomy_mismatch(names):
    with pytest.raises(RuntimeError, match="taxonomy"):
        validate_model_classes(names)


def test_hashes_model_file_contents(tmp_path):
    model_path = tmp_path / "phase-one.pt"
    model_path.write_bytes(b"phase-one-model")

    assert (
        file_sha256(model_path)
        == "03e7cb88a1eaac48142715cd76d7c6db2ea56bd6384081edf7377c46f8bf18be"
    )
