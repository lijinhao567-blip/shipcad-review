from __future__ import annotations

import base64
import json
import logging
import tempfile
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, Response, UploadFile

from .dwg_adapter import DwgAdapterUnavailable, convert_dwg_to_dxf, parse_dwg
from .parser import parse_dxf
from .renderer import DxfRenderUnavailable, render_dxf_to_png


app = FastAPI(title="ShipCAD DXF Worker", version="0.1.0")
SUPPORTED_CAD_SUFFIXES = {".dxf", ".dwg"}
logger = logging.getLogger(__name__)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/capabilities")
def capabilities() -> dict:
    return {
        "formats": {
            "dxf": {"status": "enabled", "parser": "ezdxf"},
            "dwg": {"status": "optional", "parser": "LibreDWG dwg2dxf + ezdxf"},
        },
        "rendering": {"status": "enabled", "renderer": "ezdxf-matplotlib", "formats": ["dxf", "dwg"]},
        "limits": {"maxFileSizeMb": 20},
    }


@app.post("/parse")
async def parse(file: UploadFile = File(...)) -> dict:
    suffix = _validated_cad_suffix(file.filename)
    payload = await file.read()
    if len(payload) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File exceeds 20MB MVP limit")
    with tempfile.TemporaryDirectory() as temp_dir:
        path = _temporary_upload_path(Path(temp_dir), suffix)
        path.write_bytes(payload)
        try:
            if suffix == ".dwg":
                return parse_dwg(path)
            return parse_dxf(path)
        except DwgAdapterUnavailable as exc:
            logger.exception("DWG adapter unavailable during parse")
            raise HTTPException(
                status_code=503,
                detail=_unavailable_error_detail(suffix, "parse", "dwg-adapter"),
            ) from exc
        except Exception as exc:
            logger.exception("CAD %s parse failed", suffix.removeprefix("."))
            raise HTTPException(
                status_code=422,
                detail=_processing_error_detail(suffix, "parse"),
            ) from exc


@app.post("/render")
async def render(
    file: UploadFile = File(...),
    width: int = 1600,
    height: int = 1200,
) -> Response:
    suffix = _validated_cad_suffix(file.filename)
    payload = await file.read()
    if len(payload) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File exceeds 20MB MVP limit")
    with tempfile.TemporaryDirectory() as temp_dir:
        folder = Path(temp_dir)
        path = _temporary_upload_path(folder, suffix)
        path.write_bytes(payload)
        output = folder / "render.png"
        try:
            dxf_path = convert_dwg_to_dxf(path, folder / "converted") if suffix == ".dwg" else path
            metadata = render_dxf_to_png(dxf_path, output, width=width, height=height)
            encoded_metadata = base64.urlsafe_b64encode(
                json.dumps(metadata, separators=(",", ":")).encode("utf-8")
            ).decode("ascii")
            return Response(
                content=output.read_bytes(),
                media_type="image/png",
                headers={"X-ShipCAD-Render-Metadata": encoded_metadata},
            )
        except DwgAdapterUnavailable as exc:
            logger.exception("DWG adapter unavailable during render")
            raise HTTPException(
                status_code=503,
                detail=_unavailable_error_detail(suffix, "render", "dwg-adapter"),
            ) from exc
        except DxfRenderUnavailable as exc:
            logger.exception("CAD renderer unavailable")
            raise HTTPException(
                status_code=503,
                detail=_unavailable_error_detail(suffix, "render", "renderer"),
            ) from exc
        except Exception as exc:
            logger.exception("CAD %s render failed", suffix.removeprefix("."))
            raise HTTPException(
                status_code=422,
                detail=_processing_error_detail(suffix, "render"),
            ) from exc


def _validated_cad_suffix(filename: str | None) -> str:
    if not filename:
        raise HTTPException(status_code=400, detail="Only DXF and DWG files are supported")
    if "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="CAD filename must not contain path components")
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_CAD_SUFFIXES:
        raise HTTPException(status_code=400, detail="Only DXF and DWG files are supported")
    return suffix


def _temporary_upload_path(folder: Path, suffix: str) -> Path:
    return folder / f"{uuid4().hex}{suffix}"


def _processing_error_detail(suffix: str, operation: str) -> dict[str, str]:
    cad_format = suffix.removeprefix(".")
    prefix = cad_format.upper()
    if operation == "parse":
        message = (
            "DXF 文件结构无效或已损坏"
            if cad_format == "dxf"
            else "DWG 文件无法转换或结构无效"
        )
        code = f"CAD_{prefix}_INVALID"
    else:
        message = (
            "DXF 文件无法渲染，文件结构无效或已损坏"
            if cad_format == "dxf"
            else "DWG 文件无法转换或渲染"
        )
        code = f"CAD_{prefix}_RENDER_INVALID"
    return {
        "code": code,
        "message": message,
        "operation": operation,
        "format": cad_format,
    }


def _unavailable_error_detail(suffix: str, operation: str, dependency: str) -> dict[str, str]:
    cad_format = suffix.removeprefix(".")
    if dependency == "dwg-adapter":
        code = "CAD_DWG_ADAPTER_UNAVAILABLE"
        message = "DWG 转换服务不可用，请检查 LibreDWG 配置"
    else:
        code = "CAD_RENDERER_UNAVAILABLE"
        message = "CAD 渲染服务不可用，请检查渲染依赖"
    return {
        "code": code,
        "message": message,
        "operation": operation,
        "format": cad_format,
    }
