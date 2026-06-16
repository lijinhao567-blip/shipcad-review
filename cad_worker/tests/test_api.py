import base64
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cad_worker.app import main as main_module
from cad_worker.app.dwg_adapter import DwgAdapterUnavailable
from cad_worker.app.main import app
from cad_worker.app.renderer import DxfRenderUnavailable


client = TestClient(app)
non_raising_client = TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize(
    ("endpoint", "filename"),
    [
        ("/parse", "../escape.dxf"),
        ("/render", r"folder\escape.dxf"),
    ],
)
def test_cad_endpoints_reject_filenames_with_path_components(endpoint: str, filename: str) -> None:
    response = non_raising_client.post(
        endpoint,
        files={"file": (filename, b"not-used", "application/dxf")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "CAD filename must not contain path components"


def test_parse_uses_server_generated_temporary_filename(monkeypatch: pytest.MonkeyPatch) -> None:
    captured_path: dict[str, Path] = {}

    def fake_parse(path: Path) -> dict:
        captured_path["value"] = path
        return {"entities": [], "summary": {"entityCount": 0}}

    monkeypatch.setattr(main_module, "parse_dxf", fake_parse)

    response = client.post(
        "/parse",
        files={"file": ("client-drawing.dxf", b"0\nEOF\n", "application/dxf")},
    )

    assert response.status_code == 200
    worker_path = captured_path["value"]
    assert worker_path.name != "client-drawing.dxf"
    assert re.fullmatch(r"[0-9a-f]{32}\.dxf", worker_path.name)


def test_render_uses_server_generated_temporary_filename(monkeypatch: pytest.MonkeyPatch) -> None:
    captured_path: dict[str, Path] = {}

    def fake_render(path: Path, output: Path, width: int, height: int) -> dict:
        captured_path["value"] = path
        output.write_bytes(b"png")
        return {
            "width": width,
            "height": height,
            "modelBounds": {"minX": 0, "minY": 0, "maxX": 1, "maxY": 1},
        }

    monkeypatch.setattr(main_module, "render_dxf_to_png", fake_render)

    response = client.post(
        "/render?width=800&height=600",
        files={"file": ("client-drawing.dxf", b"0\nEOF\n", "application/dxf")},
    )

    assert response.status_code == 200
    worker_path = captured_path["value"]
    assert worker_path.name != "client-drawing.dxf"
    assert re.fullmatch(r"[0-9a-f]{32}\.dxf", worker_path.name)


@pytest.mark.parametrize(
    ("endpoint", "expected_code", "expected_message", "expected_operation"),
    [
        ("/parse", "CAD_DXF_INVALID", "DXF 文件结构无效或已损坏", "parse"),
        ("/render", "CAD_DXF_RENDER_INVALID", "DXF 文件无法渲染，文件结构无效或已损坏", "render"),
    ],
)
def test_malformed_dxf_returns_safe_structured_error(
    endpoint: str,
    expected_code: str,
    expected_message: str,
    expected_operation: str,
) -> None:
    response = non_raising_client.post(
        endpoint,
        files={"file": ("broken.dxf", b"not a dxf at all", "application/dxf")},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == {
        "code": expected_code,
        "message": expected_message,
        "operation": expected_operation,
        "format": "dxf",
    }
    response_text = response.text
    assert "Temp" not in response_text
    assert "is not a DXF file" not in response_text
    assert not re.search(r"[0-9a-f]{32}\.dxf", response_text)
    assert not re.search(r"[A-Za-z]:\\\\", response_text)


def test_dwg_adapter_unavailable_returns_structured_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def unavailable(_path: Path) -> dict:
        raise DwgAdapterUnavailable("private converter detail at C:\\tools\\dwg2dxf.exe")

    monkeypatch.setattr(main_module, "parse_dwg", unavailable)

    response = non_raising_client.post(
        "/parse",
        files={"file": ("broken.dwg", b"not a dwg", "application/acad")},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == {
        "code": "CAD_DWG_ADAPTER_UNAVAILABLE",
        "message": "DWG 转换服务不可用，请检查 LibreDWG 配置",
        "operation": "parse",
        "format": "dwg",
    }
    assert "C:\\tools" not in response.text


def test_renderer_unavailable_returns_structured_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def unavailable(_path: Path, _output: Path, width: int, height: int) -> dict:
        raise DxfRenderUnavailable(f"private renderer detail for {width}x{height}")

    monkeypatch.setattr(main_module, "render_dxf_to_png", unavailable)

    response = non_raising_client.post(
        "/render",
        files={"file": ("drawing.dxf", b"0\nEOF\n", "application/dxf")},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == {
        "code": "CAD_RENDERER_UNAVAILABLE",
        "message": "CAD 渲染服务不可用，请检查渲染依赖",
        "operation": "render",
        "format": "dxf",
    }
    assert "private renderer detail" not in response.text


def test_render_returns_coordinate_metadata_header() -> None:
    sample = Path("samples/dxf/valid_ship_section.dxf")

    with sample.open("rb") as stream:
        response = client.post(
            "/render?width=800&height=600",
            files={"file": (sample.name, stream, "application/dxf")},
        )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/png")
    encoded = response.headers["x-shipcad-render-metadata"]
    metadata = json.loads(base64.urlsafe_b64decode(encoded).decode("utf-8"))
    assert metadata["width"] == 800
    assert metadata["height"] == 600
    assert metadata["modelBounds"]["minX"] < metadata["modelBounds"]["maxX"]
    assert metadata["modelBounds"]["minY"] < metadata["modelBounds"]["maxY"]
