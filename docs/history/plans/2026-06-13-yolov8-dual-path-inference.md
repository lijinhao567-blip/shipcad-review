# YOLOv8 Dual-Path Inference Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade the Vision Worker to validated full-image plus overlapping-tile inference with original-image coordinates, class-aware NMS, stable metadata, and explicit failure handling.

**Architecture:** Keep FastAPI as the service boundary but split configuration, model validation, geometry, and inference out of `main.py`. The same four-class model runs once on the full image for large regions and on overlapping tiles for small symbols; accepted boxes are mapped to source pixels, validated, deduplicated by class, and returned as evidence candidates only.

**Tech Stack:** Python 3.11, FastAPI, Pillow, Ultralytics YOLOv8, pytest.

---

## File Map

- Create `vision_worker/app/config.py`: environment-backed limits and thresholds.
- Create `vision_worker/app/contracts.py`: typed model metadata, tile metadata, and detections.
- Create `vision_worker/app/geometry.py`: windows, clipping, IoU, NMS, and coordinate mapping.
- Create `vision_worker/app/model.py`: model loading, hash, and taxonomy validation.
- Create `vision_worker/app/inference.py`: full/tile execution and stable merge.
- Modify `vision_worker/app/main.py`: HTTP validation and serialization only.
- Create `vision_worker/tests/test_geometry.py`.
- Create `vision_worker/tests/test_inference.py`.
- Modify `vision_worker/tests/test_vision_main.py`.
- Modify `vision_worker/README.md`.

### Task 1: Define Runtime Configuration And Response Contracts

**Files:**
- Create: `vision_worker/app/config.py`
- Create: `vision_worker/app/contracts.py`
- Test: `vision_worker/tests/test_inference.py`

- [ ] **Step 1: Write configuration and serialization tests**

```python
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
```

- [ ] **Step 2: Confirm failure**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest vision_worker\tests\test_inference.py -q
```

Expected: import failure for the new modules.

- [ ] **Step 3: Implement immutable contracts**

```python
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class TileMetadata:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class Detection:
    class_id: int
    class_name: str
    confidence: float
    xyxy: tuple[float, float, float, float]
    inference_path: str
    tile: TileMetadata | None

    def to_api(self) -> dict:
        return {
            "classId": self.class_id,
            "className": self.class_name,
            "confidence": self.confidence,
            "xyxy": list(self.xyxy),
            "inferencePath": self.inference_path,
            "tile": asdict(self.tile) if self.tile else None,
        }


@dataclass(frozen=True)
class ModelMetadata:
    model_id: str
    sha256: str
    class_names: tuple[str, ...]

    def to_api(self) -> dict:
        return {
            "modelId": self.model_id,
            "sha256": self.sha256,
            "classNames": list(self.class_names),
        }
```

- [ ] **Step 4: Implement environment parsing**

```python
@dataclass(frozen=True)
class InferenceConfig:
    tile_width: int = 1024
    tile_height: int = 1024
    tile_overlap: float = 0.2
    nms_iou: float = 0.5
    max_image_bytes: int = 20 * 1024 * 1024
    max_image_pixels: int = 4096 * 4096
    large_class_ids: frozenset[int] = frozenset({2, 3})
    small_class_ids: frozenset[int] = frozenset({0, 1})

    @classmethod
    def from_environment(cls, values: Mapping[str, str] | None = None) -> "InferenceConfig":
        source = os.environ if values is None else values
        config = cls(
            tile_width=int(source.get("YOLO_TILE_WIDTH", "1024")),
            tile_height=int(source.get("YOLO_TILE_HEIGHT", "1024")),
            tile_overlap=float(source.get("YOLO_TILE_OVERLAP", "0.2")),
            nms_iou=float(source.get("YOLO_NMS_IOU", "0.5")),
        )
        if config.tile_width <= 0 or config.tile_height <= 0:
            raise ValueError("tile dimensions must be positive")
        if not 0 <= config.tile_overlap <= 0.5:
            raise ValueError("YOLO_TILE_OVERLAP must be between 0 and 0.5")
        if not 0 < config.nms_iou < 1:
            raise ValueError("YOLO_NMS_IOU must be between 0 and 1")
        return config
```

- [ ] **Step 5: Verify and commit**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest vision_worker\tests\test_inference.py -q
```

Expected: the two initial tests pass.

Commit:

```powershell
git add vision_worker/app/config.py vision_worker/app/contracts.py vision_worker/tests/test_inference.py
git commit -m "feat: define vision inference contracts"
```

### Task 2: Implement Geometry, Tile Mapping, And Class-Aware NMS

**Files:**
- Create: `vision_worker/app/geometry.py`
- Test: `vision_worker/tests/test_geometry.py`

- [ ] **Step 1: Write edge, mapping, IoU, and NMS tests**

```python
from vision_worker.app.contracts import Detection, TileMetadata
from vision_worker.app.geometry import class_aware_nms, map_tile_box, tile_windows


def detection(class_id, confidence, box):
    return Detection(class_id, str(class_id), confidence, box, "tile", None)


def test_tile_windows_cover_source_edges():
    windows = tile_windows(2500, 1800, 1024, 1024, 0.2)
    assert windows[0] == TileMetadata(0, 0, 1024, 1024)
    assert any(item.x + item.width == 2500 for item in windows)
    assert any(item.y + item.height == 1800 for item in windows)


def test_maps_tile_box_to_source_coordinates():
    tile = TileMetadata(800, 400, 1024, 1024)
    assert map_tile_box((10, 20, 110, 220), tile, 2500, 1800) == (810, 420, 910, 620)


def test_nms_removes_same_class_overlap_but_keeps_other_class():
    kept = class_aware_nms(
        [
            detection(0, 0.9, (0, 0, 100, 100)),
            detection(0, 0.8, (5, 5, 105, 105)),
            detection(1, 0.7, (5, 5, 105, 105)),
        ],
        iou_threshold=0.5,
    )
    assert [(item.class_id, item.confidence) for item in kept] == [(0, 0.9), (1, 0.7)]
```

- [ ] **Step 2: Confirm failure**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest vision_worker\tests\test_geometry.py -q
```

Expected: import failure for `vision_worker.app.geometry`.

- [ ] **Step 3: Implement coordinate validation**

```python
def tile_windows(
    image_width: int,
    image_height: int,
    tile_width: int,
    tile_height: int,
    overlap: float,
) -> list[TileMetadata]:
    step_x = max(1, round(tile_width * (1 - overlap)))
    step_y = max(1, round(tile_height * (1 - overlap)))
    window_width = min(tile_width, image_width)
    window_height = min(tile_height, image_height)
    xs = list(range(0, max(1, image_width - window_width + 1), step_x))
    ys = list(range(0, max(1, image_height - window_height + 1), step_y))
    xs.append(max(0, image_width - window_width))
    ys.append(max(0, image_height - window_height))
    return [
        TileMetadata(x, y, window_width, window_height)
        for y in sorted(set(ys))
        for x in sorted(set(xs))
    ]


def clip_box(
    xyxy: tuple[float, float, float, float],
    image_width: int,
    image_height: int,
) -> tuple[float, float, float, float]:
    if not all(math.isfinite(value) for value in xyxy):
        raise ValueError("detection bounds must be finite")
    x1, y1, x2, y2 = xyxy
    clipped = (
        max(0.0, x1),
        max(0.0, y1),
        min(float(image_width), x2),
        min(float(image_height), y2),
    )
    if clipped[2] <= clipped[0] or clipped[3] <= clipped[1]:
        raise ValueError("detection bounds must have positive area")
    return clipped


def map_tile_box(xyxy, tile: TileMetadata, image_width: int, image_height: int):
    return clip_box(
        (xyxy[0] + tile.x, xyxy[1] + tile.y, xyxy[2] + tile.x, xyxy[3] + tile.y),
        image_width,
        image_height,
    )
```

- [ ] **Step 4: Implement class-aware NMS with stable ordering**

Sort candidates by `(-confidence, class_id, x1, y1, x2, y2)`. Suppress a candidate only against an already-kept detection of the same class when IoU exceeds the configured threshold. Return final detections sorted by `(class_id, y1, x1, -confidence)`.

```python
def class_aware_nms(detections: list[Detection], iou_threshold: float) -> list[Detection]:
    candidates = sorted(
        detections,
        key=lambda item: (-item.confidence, item.class_id, *item.xyxy),
    )
    kept: list[Detection] = []
    for candidate in candidates:
        if any(
            existing.class_id == candidate.class_id
            and intersection_over_union(existing.xyxy, candidate.xyxy) > iou_threshold
            for existing in kept
        ):
            continue
        kept.append(candidate)
    return sorted(kept, key=lambda item: (item.class_id, item.xyxy[1], item.xyxy[0], -item.confidence))
```

- [ ] **Step 5: Verify and commit**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest vision_worker\tests\test_geometry.py -q
```

Expected: all geometry tests pass.

Commit:

```powershell
git add vision_worker/app/geometry.py vision_worker/tests/test_geometry.py
git commit -m "feat: add tiled coordinate mapping and NMS"
```

### Task 3: Validate Model Identity And Taxonomy

**Files:**
- Create: `vision_worker/app/model.py`
- Modify: `vision_worker/tests/test_vision_main.py`

- [ ] **Step 1: Add taxonomy and hash tests**

```python
import pytest

from vision_worker.app.model import PHASE_ONE_CLASSES, validate_model_classes


def test_accepts_exact_phase_one_taxonomy():
    validate_model_classes({0: "welding_symbol", 1: "section_marker", 2: "title_block", 3: "revision_block"})


@pytest.mark.parametrize(
    "names",
    [
        {0: "welding_symbol", 1: "section_marker"},
        {0: "section_marker", 1: "welding_symbol", 2: "title_block", 3: "revision_block"},
        {0: "welding_symbol", 1: "section_marker", 2: "title_block", 3: "revision_table"},
    ],
)
def test_rejects_taxonomy_mismatch(names):
    with pytest.raises(RuntimeError, match="taxonomy"):
        validate_model_classes(names)
```

- [ ] **Step 2: Implement strict loading**

```python
PHASE_ONE_CLASSES = (
    "welding_symbol",
    "section_marker",
    "title_block",
    "revision_block",
)


def validate_model_classes(names) -> None:
    normalized = tuple(names[index] for index in sorted(names)) if isinstance(names, dict) else tuple(names)
    if normalized != PHASE_ONE_CLASSES:
        raise RuntimeError(
            f"YOLO model taxonomy mismatch: expected {PHASE_ONE_CLASSES}, received {normalized}"
        )


@lru_cache(maxsize=1)
def load_model_bundle() -> tuple[object, ModelMetadata]:
    configured_path = os.getenv("YOLO_MODEL_PATH", "")
    if not configured_path:
        raise RuntimeError("YOLO_MODEL_PATH is not configured")
    model_path = Path(configured_path)
    if not model_path.is_file():
        raise RuntimeError(f"YOLO model file does not exist: {model_path}")
    from ultralytics import YOLO

    model = YOLO(model_path)
    validate_model_classes(model.names)
    metadata = ModelMetadata(
        model_id=os.environ.get("YOLO_MODEL_ID", "shipcad-yolov8n-phase1"),
        sha256=file_sha256(model_path),
        class_names=PHASE_ONE_CLASSES,
    )
    return model, metadata
```

Do not return an absolute model path through `/capabilities`; return model ID, hash, taxonomy, and configured state.

- [ ] **Step 3: Verify and commit**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest vision_worker\tests\test_vision_main.py -q
```

Expected: model configuration and taxonomy tests pass.

Commit:

```powershell
git add vision_worker/app/model.py vision_worker/tests/test_vision_main.py
git commit -m "feat: validate Phase 1 YOLO model identity"
```

### Task 4: Execute Full-Image And Tiled Inference

**Files:**
- Create: `vision_worker/app/inference.py`
- Extend: `vision_worker/tests/test_inference.py`

- [ ] **Step 1: Write fake-model inference tests**

```python
from PIL import Image

from vision_worker.app.config import InferenceConfig
from vision_worker.app.inference import run_dual_path_inference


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


def test_full_path_keeps_only_large_classes(fake_model):
    image = Image.new("RGB", (1600, 1200), "white")
    fake_model.queue_result([(2, 0.9, (100, 100, 500, 300)), (0, 0.8, (10, 10, 20, 20))])
    detections = run_dual_path_inference(image, fake_model, InferenceConfig(), confidence=0.25)
    assert any(item.class_name == "title_block" and item.inference_path == "full" for item in detections)
    assert not any(item.class_name == "welding_symbol" and item.inference_path == "full" for item in detections)


def test_tile_failure_aborts_whole_request(fake_model):
    image = Image.new("RGB", (1600, 1200), "white")
    fake_model.fail_on_call = 2
    with pytest.raises(RuntimeError, match="tile inference failed"):
        run_dual_path_inference(image, fake_model, InferenceConfig(), confidence=0.25)
```

The test fake must mimic the small Ultralytics surface used by production: `model.predict(...)`, result `.boxes`, box `.cls`, `.conf`, and `.xyxy`.

- [ ] **Step 2: Confirm failure**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest vision_worker\tests\test_inference.py -q
```

Expected: import failure for `run_dual_path_inference`.

- [ ] **Step 3: Implement one prediction adapter**

```python
def _predict(
    image: Image.Image,
    model,
    confidence: float,
    inference_path: str,
    accepted_class_ids: frozenset[int],
    source_size: tuple[int, int],
    tile: TileMetadata | None = None,
) -> list[Detection]:
    results = model.predict(image, conf=confidence, imgsz=640, verbose=False)
    detections: list[Detection] = []
    for result in results:
        for box in getattr(result, "boxes", ()) or ():
            class_id = int(box.cls[0].item())
            if class_id not in accepted_class_ids:
                continue
            score = float(box.conf[0].item())
            if not math.isfinite(score) or not 0 <= score <= 1:
                raise RuntimeError("model returned invalid confidence")
            local = tuple(float(value) for value in box.xyxy[0].tolist())
            mapped = (
                map_tile_box(local, tile, *source_size)
                if tile is not None
                else clip_box(local, *source_size)
            )
            detections.append(
                Detection(
                    class_id=class_id,
                    class_name=PHASE_ONE_CLASSES[class_id],
                    confidence=score,
                    xyxy=mapped,
                    inference_path=inference_path,
                    tile=tile,
                )
            )
    return detections
```

- [ ] **Step 4: Implement fail-closed dual-path orchestration**

```python
def run_dual_path_inference(
    image: Image.Image,
    model,
    config: InferenceConfig,
    confidence: float,
) -> list[Detection]:
    width, height = image.size
    candidates = _predict(
        image,
        model,
        confidence,
        "full",
        config.large_class_ids,
        (width, height),
    )
    for index, tile in enumerate(
        tile_windows(width, height, config.tile_width, config.tile_height, config.tile_overlap)
    ):
        crop = image.crop((tile.x, tile.y, tile.x + tile.width, tile.y + tile.height))
        try:
            candidates.extend(
                _predict(
                    crop,
                    model,
                    confidence,
                    "tile",
                    config.small_class_ids,
                    (width, height),
                    tile,
                )
            )
        except Exception as exc:
            raise RuntimeError(f"tile inference failed at index {index}") from exc
    return class_aware_nms(candidates, config.nms_iou)
```

- [ ] **Step 5: Verify and commit**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest vision_worker\tests\test_geometry.py vision_worker\tests\test_inference.py -q
```

Expected: all tests pass, including edge tiles and explicit tile failure.

Commit:

```powershell
git add vision_worker/app/inference.py vision_worker/tests/test_inference.py
git commit -m "feat: run full and tiled YOLO inference"
```

### Task 5: Replace The HTTP Endpoint Without Hiding Failures

**Files:**
- Modify: `vision_worker/app/main.py`
- Modify: `vision_worker/tests/test_vision_main.py`
- Modify: `vision_worker/README.md`

- [ ] **Step 1: Add endpoint tests**

Test:

```python
def test_detect_returns_model_and_inference_metadata(monkeypatch, tmp_path):
    monkeypatch.setattr(main_module, "load_model_bundle", lambda: (fake_model(), fake_metadata()))
    response = client.post(
        "/detect?confidence=0.25",
        files={"file": ("drawing.png", valid_png_bytes(), "image/png")},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["model"]["modelId"] == "shipcad-yolov8n-phase1"
    assert payload["detections"][0]["inferencePath"] in {"full", "tile"}


def test_detect_rejects_decompression_bomb_sized_image(monkeypatch):
    monkeypatch.setattr(main_module, "decode_image", lambda _: Image.new("RGB", (5000, 5000)))
    response = client.post(
        "/detect",
        files={"file": ("drawing.png", b"valid-placeholder", "image/png")},
    )
    assert response.status_code == 400
    assert "pixel limit" in response.json()["detail"]


def test_detect_reports_tile_failure_as_422(monkeypatch):
    monkeypatch.setattr(main_module, "run_dual_path_inference", raising_tile_failure)
    response = client.post(
        "/detect",
        files={"file": ("drawing.png", valid_png_bytes(), "image/png")},
    )
    assert response.status_code == 422
    assert response.json()["detail"] == "YOLOv8 detection failed: tile inference failed"
```

- [ ] **Step 2: Refactor `main.py`**

The endpoint must:

1. validate suffix and MIME family;
2. enforce byte limit before decoding;
3. decode with Pillow and call `image.verify()` before reopening as RGB;
4. enforce pixel limit;
5. require confidence in `[0.01, 1.0]`;
6. load the validated model bundle;
7. run dual-path inference;
8. return no absolute file paths;
9. map configuration/model failures to `503`;
10. map invalid image or inference output to `422`;
11. map client limit violations to `400`.

Return:

```python
return {
    "detections": [item.to_api() for item in detections],
    "imageWidth": width,
    "imageHeight": height,
    "engine": "ultralytics-yolov8",
    "model": metadata.to_api(),
    "inference": {
        "tileWidth": config.tile_width,
        "tileHeight": config.tile_height,
        "tileOverlap": config.tile_overlap,
        "nmsIou": config.nms_iou,
    },
}
```

- [ ] **Step 3: Update capabilities and documentation**

`/capabilities` must state:

- exact four-class taxonomy;
- `full` classes `title_block`, `revision_block`;
- `tile` classes `welding_symbol`, `section_marker`;
- tile and NMS configuration;
- model configured state, model ID, and hash when loadable;
- no absolute model path.

- [ ] **Step 4: Run service tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest vision_worker\tests -q
```

Expected: all Vision Worker tests pass.

- [ ] **Step 5: Commit**

```powershell
git add vision_worker/app vision_worker/tests vision_worker/README.md
git commit -m "feat: expose validated dual-path vision API"
```

### Task 6: Verify With The Real Phase 1 Weight

**Files:**
- No tracked source change unless a defect is found.

- [ ] **Step 1: Start the worker with the trained weight**

```powershell
$env:YOLO_MODEL_PATH=(Resolve-Path models\shipcad-yolov8n-phase1.pt).Path
$env:YOLO_MODEL_ID='shipcad-yolov8n-phase1'
.\.venv\Scripts\python.exe -m uvicorn vision_worker.app.main:app --host 127.0.0.1 --port 9100
```

- [ ] **Step 2: Check capabilities**

```powershell
Invoke-RestMethod http://127.0.0.1:9100/capabilities | ConvertTo-Json -Depth 8
```

Expected: configured model, exact taxonomy, full/tile class routes, and no local model path.

- [ ] **Step 3: Detect a reviewed synthetic test render**

```powershell
$image=(Get-ChildItem .run\vision-dataset\images\test -Filter *.png | Select-Object -First 1).FullName
curl.exe -sS -X POST "http://127.0.0.1:9100/detect?confidence=0.25" -F "file=@$image"
```

Expected: HTTP 200, original image dimensions, model metadata, and detections whose coordinates remain inside the source image.

- [ ] **Step 4: Record latency**

Run the same image ten times after one warm-up call. Record median and p95 full request latency in the training evaluation `latency.json`, including image dimensions and tile count.

## Acceptance Check

The plan is complete only when:

- model taxonomy mismatch prevents startup/inference;
- full pass returns only classes `2` and `3`;
- tile pass returns only classes `0` and `1`;
- edge tiles cover the complete source;
- mapped boxes are finite and inside the source image;
- class-aware NMS is deterministic;
- one tile failure fails the request;
- the API returns model and inference metadata without exposing local paths;
- the real Phase 1 weight completes a request.
