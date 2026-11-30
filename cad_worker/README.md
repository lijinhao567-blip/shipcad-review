# CAD Worker

CAD Worker parses CAD files, renders drawing versions to PNG, and returns normalized drawing entities for the backend.

## DXF

DXF is parsed directly with `ezdxf`.

Current normalized evidence includes layers, text entities, block references, block attributes, dimensions, basic geometry, entity counts, layer counts, empty layers, title-block names, drawing bounds, CAD handles, per-entity geometry bounds, and the owning block-reference handle in `ATTRIB.geometry.parentHandle`.

## Rendering

`POST /render` accepts DXF/DWG files and returns a PNG rendered with `ezdxf.addons.drawing` and `matplotlib`.

The response includes an `X-ShipCAD-Render-Metadata` base64url JSON header. Its `modelBounds` value is the exact matplotlib axes viewport represented by the PNG, including aspect-ratio padding. The backend stores the PNG and a `render.metadata.json` sidecar, then reuses both for YOLO/OCR evidence generation and pixel-to-CAD coordinate mapping. Missing or invalid coordinate metadata is a render failure, not a silent fallback.

Rendering is an explicit CAD Worker capability, not a replacement for the official `dxf-viewer` preview path.

## Error Contract

CAD processing failures use a structured FastAPI `detail` object:

```json
{
  "detail": {
    "code": "CAD_DXF_INVALID",
    "message": "DXF 文件结构无效或已损坏",
    "operation": "parse",
    "format": "dxf"
  }
}
```

Malformed files return HTTP 422. Missing LibreDWG or rendering dependencies return HTTP 503 with stable codes such as `CAD_DWG_ADAPTER_UNAVAILABLE` or `CAD_RENDERER_UNAVAILABLE`. Low-level exception messages, temporary paths, converter output, and stack traces remain in server logs and are not returned to clients.

## DWG

DWG parsing and rendering use GNU LibreDWG command-line tools:

```text
DWG -> dwg2dxf -> temporary DXF -> ezdxf parser -> normalized entities
```

Runtime requirements:

- Install LibreDWG tools on the host or container image.
- Make sure `dwg2dxf` is available in PATH.
- Or set `LIBREDWG_DWG2DXF_BIN` to the executable path.

If LibreDWG is missing or conversion fails, the backend review task enters `FAILED` and records a stable CAD Worker error code without exposing converter paths or raw command output.
