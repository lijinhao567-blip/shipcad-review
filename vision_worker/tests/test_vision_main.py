import pytest

from vision_worker.app.main import capabilities, load_model
from vision_worker.app.model import (
    PHASE_ONE_CLASSES,
    file_sha256,
    validate_model_classes,
)


def test_capabilities_reports_unconfigured_model(monkeypatch):
    monkeypatch.delenv("YOLO_MODEL_PATH", raising=False)

    result = capabilities()

    assert result["engine"] == "ultralytics-yolov8"
    assert result["license"] == "AGPL-3.0"
    assert result["modelConfigured"] is False
    assert result["modelPath"] == ""


def test_load_model_requires_configured_path(monkeypatch):
    monkeypatch.delenv("YOLO_MODEL_PATH", raising=False)
    load_model.cache_clear()

    with pytest.raises(RuntimeError, match="YOLO_MODEL_PATH is not configured"):
        load_model()


def test_load_model_rejects_missing_weight_file(monkeypatch, tmp_path):
    monkeypatch.setenv("YOLO_MODEL_PATH", str(tmp_path / "missing.pt"))
    load_model.cache_clear()

    with pytest.raises(RuntimeError, match="does not exist"):
        load_model()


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
