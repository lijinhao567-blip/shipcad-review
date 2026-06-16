# YOLOv8 Vision Worker

This FastAPI service is the Ultralytics YOLOv8 inference boundary for drawing-symbol evidence. It returns evidence candidates only; review rules and issue decisions remain in the Spring Boot backend.

## Phase 1 Taxonomy

The configured model must expose exactly these class IDs:

| ID | Class | Inference path |
|---:|---|---|
| 0 | `welding_symbol` | overlapping tiles |
| 1 | `section_marker` | overlapping tiles |
| 2 | `title_block` | full image |
| 3 | `revision_block` | full image |

Models with missing, reordered, renamed, or additional classes are rejected. Generic COCO weights are not compatible.

## Inference Flow

1. Validate the upload suffix, MIME family, byte size and decoded pixel count.
2. Verify and reopen the image with Pillow.
3. Run the full image and keep only title/revision classes.
4. Run overlapping tiles and keep only welding/section classes.
5. Map tile boxes back into original-image pixels.
6. Apply deterministic class-aware NMS.
7. Return detections with inference path, tile origin and validated model metadata.

One failed tile fails the whole request. The service does not return a partial result that could be mistaken for a complete review.

## Run

```powershell
pip install -r vision_worker/requirements.txt
$env:YOLO_MODEL_PATH=(Resolve-Path models\shipcad-yolov8n-phase1.pt).Path
$env:YOLO_MODEL_ID='shipcad-yolov8n-phase1'
python -m uvicorn vision_worker.app.main:app --host 127.0.0.1 --port 9100
```

The model file is not included in the repository. It must be produced by the project training/evaluation pipeline and match the exact Phase 1 taxonomy.

Optional settings:

| Environment variable | Default |
|---|---:|
| `YOLO_TILE_WIDTH` | `1024` |
| `YOLO_TILE_HEIGHT` | `1024` |
| `YOLO_TILE_OVERLAP` | `0.2` |
| `YOLO_NMS_IOU` | `0.5` |
| `YOLO_MAX_IMAGE_BYTES` | `20971520` |
| `YOLO_MAX_IMAGE_PIXELS` | `16777216` |

## Interfaces

- `GET /health`: process liveness.
- `GET /capabilities`: exact taxonomy, full/tile routes, runtime settings, quality boundary, and loadable model ID/hash. It never returns the local model path.
- `POST /detect?confidence=0.25`: multipart PNG/JPG input. Confidence must be in `[0.01, 1.0]`.

Successful detection responses include:

- original `imageWidth` and `imageHeight`;
- model ID, SHA-256 and taxonomy;
- tile/NMS settings;
- detections with class, confidence, source-image `xyxy`, `inferencePath`, and optional tile metadata.

Client limit violations return `400`, invalid image or inference output returns `422`, and unavailable/invalid runtime configuration or model returns `503`. Model paths are not exposed in API responses.

The Spring Boot backend stores detections as `YOLO_SYMBOL` evidence through manual image, rendered-version, or review-task orchestration APIs.

## Quality Boundary

The worker is an evidence producer, not a review decision engine. `/capabilities.quality` explicitly marks the current role as `visual-evidence` and the accuracy claim as `not-validated-for-production`. A missing detection means no YOLO evidence was produced; it must not be presented as proof that a symbol is absent. Frontend and reports should display class name, confidence, pixel box, input source and engine, then let deterministic rules and human review decide whether the evidence matters.
