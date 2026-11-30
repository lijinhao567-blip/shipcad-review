# YOLOv8 Vision Dataset Factory Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a deterministic CAD-to-YOLO data factory that produces the Phase 1 four-class synthetic dataset, grouped splits, labels, provenance, statistics, negatives, and reviewed previews.

**Architecture:** Extend the existing parameterized CAD factory without changing the parser golden dataset. A vision-specific package generates DXF sources and authoritative CAD bounds, reuses `cad_worker.app.renderer.render_dxf_to_png`, maps CAD bounds into raster space, emits full-image and tiled observations, and validates every artifact before publishing it under `.run/vision-dataset/`.

**Tech Stack:** Python 3.11, ezdxf, Pillow, Matplotlib/ezdxf renderer, jsonschema, pytest, YOLO text labels.

---

## Execution Boundary

This plan is the first of four and must be completed before training:

1. vision dataset factory;
2. dual-path Vision Worker inference;
3. training and evaluation;
4. product evidence-chain integration.

The generated dataset is not committed. Git stores configuration, scenarios, generators, tests, manifests, and a small reviewed preview subset.

## File Map

- Create `datasets/vision/generation.json`: versioned standard-baseline parameters.
- Create `datasets/vision/schemas/generation.schema.json`: strict generation-config schema.
- Create `tools/vision_dataset/types.py`: immutable target, bounds, observation, and statistics types.
- Create `tools/vision_dataset/config.py`: load and validate generation configuration.
- Create `tools/vision_dataset/sources.py`: deterministic source-family and target generation.
- Create `tools/vision_dataset/coordinates.py`: CAD-to-raster and raster-to-YOLO conversion.
- Create `tools/vision_dataset/tiles.py`: overlapping tile generation and retained-area rules.
- Create `tools/vision_dataset/manifest.py`: provenance, hashes, statistics, and stable JSON writing.
- Create `tools/vision_dataset/previews.py`: sampled box-overlay previews.
- Create `tools/generate_vision_dataset.py`: one-command orchestration.
- Modify `tools/validate_vision_dataset.py`: class counts, negative counts, source counts, and group isolation.
- Create `tools/tests/test_vision_dataset_config.py`.
- Create `tools/tests/test_vision_dataset_coordinates.py`.
- Create `tools/tests/test_vision_dataset_tiles.py`.
- Create `tools/tests/test_vision_dataset_generation.py`.
- Modify `tools/tests/test_validate_vision_dataset.py`.
- Modify `docs/datasets/specification.md`, `docs/quality/verification.md`, and `datasets/vision/README.md`.

### Task 1: Lock The Versioned Generation Contract

**Files:**
- Create: `datasets/vision/generation.json`
- Create: `datasets/vision/schemas/generation.schema.json`
- Create: `tools/vision_dataset/__init__.py`
- Create: `tools/vision_dataset/config.py`
- Test: `tools/tests/test_vision_dataset_config.py`

- [ ] **Step 1: Write failing configuration tests**

```python
from pathlib import Path

import pytest

from tools.vision_dataset.config import load_generation_config


def test_loads_standard_generation_config():
    config = load_generation_config(Path("datasets/vision/generation.json"))
    assert config["sourceCount"] == 200
    assert config["splitSourceCounts"] == {"train": 140, "val": 30, "test": 30}
    assert config["render"]["variantsPerSource"] == 4
    assert config["minimumObservationsPerClass"] == 800


def test_rejects_split_count_mismatch(tmp_path):
    path = tmp_path / "generation.json"
    path.write_text(
        '{"schemaVersion":"1.0","sourceCount":10,'
        '"splitSourceCounts":{"train":7,"val":2,"test":2}}',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="generation configuration"):
        load_generation_config(path)
```

- [ ] **Step 2: Run the tests and confirm the module is absent**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_dataset_config.py -q
```

Expected: collection fails because `tools.vision_dataset.config` does not exist.

- [ ] **Step 3: Add the standard configuration**

```json
{
  "schemaVersion": "1.0",
  "datasetVersion": "0.2.0",
  "seed": 20260613,
  "sourceCount": 200,
  "splitSourceCounts": {"train": 140, "val": 30, "test": 30},
  "templates": [
    "ship_section",
    "watertight_bulkhead",
    "deck_grid",
    "structural_detail",
    "title_revision_sheet"
  ],
  "render": {
    "width": 3200,
    "height": 2400,
    "variantsPerSource": 4
  },
  "tile": {
    "width": 1024,
    "height": 1024,
    "overlap": 0.2,
    "minimumRetainedFraction": 0.65,
    "negativeTileRatio": 0.2
  },
  "minimumObservationsPerClass": 800,
  "classNames": [
    "welding_symbol",
    "section_marker",
    "title_block",
    "revision_block"
  ]
}
```

The JSON schema must set `additionalProperties: false`, require every field above, require the split sum to be checked in Python, constrain overlap to `[0, 0.5]`, retained fraction to `(0, 1]`, and require the exact four class names in the exact order.

- [ ] **Step 4: Implement strict loading**

```python
from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator


SCHEMA_PATH = Path("datasets/vision/schemas/generation.schema.json")


def load_generation_config(path: Path) -> dict:
    document = json.loads(path.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    errors = sorted(Draft202012Validator(schema).iter_errors(document), key=lambda item: list(item.path))
    if errors:
        detail = "; ".join(error.message for error in errors)
        raise ValueError(f"invalid vision generation configuration: {detail}")
    if sum(document["splitSourceCounts"].values()) != document["sourceCount"]:
        raise ValueError("invalid vision generation configuration: split counts must equal sourceCount")
    return document
```

- [ ] **Step 5: Verify and commit**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_dataset_config.py -q
```

Expected: `2 passed`.

Commit:

```powershell
git add datasets/vision/generation.json datasets/vision/schemas/generation.schema.json tools/vision_dataset tools/tests/test_vision_dataset_config.py
git commit -m "feat: define vision dataset generation contract"
```

### Task 2: Define Authoritative Geometry Types And Coordinate Mapping

**Files:**
- Create: `tools/vision_dataset/types.py`
- Create: `tools/vision_dataset/coordinates.py`
- Test: `tools/tests/test_vision_dataset_coordinates.py`

- [ ] **Step 1: Write mapping and rejection tests**

```python
import math

import pytest

from tools.vision_dataset.coordinates import cad_to_raster_box, to_yolo_box
from tools.vision_dataset.types import Bounds


def test_maps_cad_bounds_with_y_axis_inversion():
    result = cad_to_raster_box(
        Bounds(25, 25, 75, 75),
        Bounds(0, 0, 100, 100),
        image_width=1000,
        image_height=500,
    )
    assert result == Bounds(250, 125, 750, 375)


def test_converts_raster_box_to_normalized_yolo():
    assert to_yolo_box(Bounds(250, 125, 750, 375), 1000, 500) == pytest.approx(
        (0.5, 0.5, 0.5, 0.5)
    )


@pytest.mark.parametrize(
    "bounds",
    [
        Bounds(1, 1, 1, 2),
        Bounds(math.nan, 1, 2, 2),
    ],
)
def test_rejects_invalid_bounds(bounds):
    with pytest.raises(ValueError, match="bounds"):
        to_yolo_box(bounds, 100, 100)
```

- [ ] **Step 2: Confirm failure**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_dataset_coordinates.py -q
```

Expected: import failure for the new modules.

- [ ] **Step 3: Add immutable contracts**

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Bounds:
    min_x: float
    min_y: float
    max_x: float
    max_y: float

    @property
    def area(self) -> float:
        return max(0.0, self.max_x - self.min_x) * max(0.0, self.max_y - self.min_y)


@dataclass(frozen=True)
class VisionTarget:
    target_id: str
    class_id: int
    class_name: str
    cad_bounds: Bounds
    source_ref: str


@dataclass(frozen=True)
class GeneratedSource:
    group_id: str
    scenario_id: str
    seed: int
    template: str
    dxf_path: str
    targets: tuple[VisionTarget, ...]
```

- [ ] **Step 4: Implement validated conversion**

```python
from __future__ import annotations

import math

from .types import Bounds


def _validate(bounds: Bounds) -> None:
    values = (bounds.min_x, bounds.min_y, bounds.max_x, bounds.max_y)
    if not all(math.isfinite(value) for value in values) or bounds.area <= 0:
        raise ValueError("bounds must be finite and have positive area")


def cad_to_raster_box(cad: Bounds, model: Bounds, image_width: int, image_height: int) -> Bounds:
    _validate(cad)
    _validate(model)
    scale_x = image_width / (model.max_x - model.min_x)
    scale_y = image_height / (model.max_y - model.min_y)
    return Bounds(
        (cad.min_x - model.min_x) * scale_x,
        (model.max_y - cad.max_y) * scale_y,
        (cad.max_x - model.min_x) * scale_x,
        (model.max_y - cad.min_y) * scale_y,
    )


def clip_box(bounds: Bounds, image_width: int, image_height: int) -> Bounds:
    clipped = Bounds(
        max(0.0, bounds.min_x),
        max(0.0, bounds.min_y),
        min(float(image_width), bounds.max_x),
        min(float(image_height), bounds.max_y),
    )
    _validate(clipped)
    return clipped


def to_yolo_box(bounds: Bounds, image_width: int, image_height: int) -> tuple[float, float, float, float]:
    _validate(bounds)
    width = bounds.max_x - bounds.min_x
    height = bounds.max_y - bounds.min_y
    return (
        ((bounds.min_x + bounds.max_x) / 2) / image_width,
        ((bounds.min_y + bounds.max_y) / 2) / image_height,
        width / image_width,
        height / image_height,
    )
```

- [ ] **Step 5: Verify and commit**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_dataset_coordinates.py -q
```

Expected: `4 passed`.

Commit:

```powershell
git add tools/vision_dataset/types.py tools/vision_dataset/coordinates.py tools/tests/test_vision_dataset_coordinates.py
git commit -m "feat: map CAD targets to YOLO coordinates"
```

### Task 3: Generate Deterministic Source Families And Targets

**Files:**
- Create: `tools/vision_dataset/sources.py`
- Test: `tools/tests/test_vision_dataset_generation.py`

- [ ] **Step 1: Write determinism, variation, taxonomy, and ownership tests**

```python
from tools.vision_dataset.sources import build_source


def test_same_seed_produces_same_source(tmp_path):
    first = build_source("ship_section", 17, "src-001", tmp_path / "a.dxf")
    second = build_source("ship_section", 17, "src-001", tmp_path / "b.dxf")
    assert first.targets == second.targets
    assert (tmp_path / "a.dxf").read_bytes() == (tmp_path / "b.dxf").read_bytes()


def test_different_seed_changes_targets(tmp_path):
    first = build_source("deck_grid", 17, "src-001", tmp_path / "a.dxf")
    second = build_source("deck_grid", 18, "src-002", tmp_path / "b.dxf")
    assert first.targets != second.targets


def test_every_target_has_supported_class_and_source_reference(tmp_path):
    source = build_source("watertight_bulkhead", 17, "src-001", tmp_path / "a.dxf")
    assert {target.class_id for target in source.targets} <= {0, 1, 2, 3}
    assert all(target.source_ref for target in source.targets)
```

- [ ] **Step 2: Confirm the tests fail**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_dataset_generation.py -q
```

Expected: import failure for `tools.vision_dataset.sources`.

- [ ] **Step 3: Implement the source builder around existing CAD helpers**

Use `random.Random(seed)` only; do not use module-global randomness. Reuse `base_doc`, `add_weld_symbol`, `add_section_mark`, `add_title`, `ensure_layer`, and `save_deterministic` from `tools/generate_complex_dxf_dataset.py`.

The public entry point is:

```python
TAXONOMY = {
    "welding_symbol": 0,
    "section_marker": 1,
    "title_block": 2,
    "revision_block": 3,
}


def build_source(template: str, seed: int, group_id: str, output_path: Path) -> GeneratedSource:
    rng = random.Random(seed)
    doc = _base_for_template(template)
    targets: list[VisionTarget] = []
    _add_structural_background(doc.modelspace(), template, rng)
    _add_small_symbols(doc.modelspace(), rng, targets)
    _add_large_regions(doc, rng, targets)
    _add_hard_negatives(doc.modelspace(), rng)
    save_deterministic(doc, output_path)
    return GeneratedSource(
        group_id=group_id,
        scenario_id=f"{template}-{seed}",
        seed=seed,
        template=template,
        dxf_path=output_path.as_posix(),
        targets=tuple(targets),
    )
```

Each target must be created through one helper that records the exact CAD bounds and owning block reference:

```python
def _target(
    target_id: str,
    class_name: str,
    bounds: tuple[float, float, float, float],
    source_ref: str,
) -> VisionTarget:
    return VisionTarget(
        target_id=target_id,
        class_id=TAXONOMY[class_name],
        class_name=class_name,
        cad_bounds=Bounds(*bounds),
        source_ref=source_ref,
    )
```

The five templates must vary structural density but use the same taxonomy. Every source must contain at least four welding symbols, four section markers, one title block, and one revision block. Hard negatives must include ordinary leaders, arrows, non-revision tables, borders, dimensions, and dense crossing lines. A source-family may produce multiple deterministic render observations, but the manifest must separately report unique CAD targets and rendered observations.

- [ ] **Step 4: Run generation tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_dataset_generation.py -q
```

Expected: `3 passed`.

- [ ] **Step 5: Commit**

```powershell
git add tools/vision_dataset/sources.py tools/tests/test_vision_dataset_generation.py
git commit -m "feat: generate deterministic vision CAD sources"
```

### Task 4: Produce Full Images, Tiles, And Labels

**Files:**
- Create: `tools/vision_dataset/tiles.py`
- Create: `tools/vision_dataset/previews.py`
- Extend: `tools/tests/test_vision_dataset_tiles.py`
- Extend: `tools/tests/test_vision_dataset_generation.py`

- [ ] **Step 1: Write tile geometry tests**

```python
from tools.vision_dataset.tiles import tile_windows, targets_for_tile
from tools.vision_dataset.types import Bounds


def test_tile_windows_cover_right_and_bottom_edges():
    windows = tile_windows(2500, 1800, 1024, 1024, 0.2)
    assert windows[0] == Bounds(0, 0, 1024, 1024)
    assert any(window.max_x == 2500 for window in windows)
    assert any(window.max_y == 1800 for window in windows)


def test_partly_cut_target_obeys_retained_fraction():
    target = Bounds(900, 100, 1100, 300)
    kept = targets_for_tile([("target-1", target)], Bounds(0, 0, 1000, 1000), 0.65)
    assert kept == []
```

- [ ] **Step 2: Confirm failure**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_dataset_tiles.py -q
```

Expected: import failure for `tools.vision_dataset.tiles`.

- [ ] **Step 3: Implement overlapping windows and retained-area filtering**

```python
def tile_windows(
    image_width: int,
    image_height: int,
    tile_width: int,
    tile_height: int,
    overlap: float,
) -> list[Bounds]:
    step_x = max(1, round(tile_width * (1 - overlap)))
    step_y = max(1, round(tile_height * (1 - overlap)))
    xs = list(range(0, max(1, image_width - tile_width + 1), step_x))
    ys = list(range(0, max(1, image_height - tile_height + 1), step_y))
    xs.append(max(0, image_width - tile_width))
    ys.append(max(0, image_height - tile_height))
    return [
        Bounds(x, y, min(x + tile_width, image_width), min(y + tile_height, image_height))
        for y in sorted(set(ys))
        for x in sorted(set(xs))
    ]


def intersection(first: Bounds, second: Bounds) -> Bounds | None:
    candidate = Bounds(
        max(first.min_x, second.min_x),
        max(first.min_y, second.min_y),
        min(first.max_x, second.max_x),
        min(first.max_y, second.max_y),
    )
    return candidate if candidate.area > 0 else None


def targets_for_tile(
    targets: list[tuple[str, Bounds]],
    tile: Bounds,
    minimum_retained_fraction: float,
) -> list[tuple[str, Bounds]]:
    kept = []
    for target_id, bounds in targets:
        clipped = intersection(bounds, tile)
        if clipped is not None and clipped.area / bounds.area >= minimum_retained_fraction:
            kept.append(
                (
                    target_id,
                    Bounds(
                        clipped.min_x - tile.min_x,
                        clipped.min_y - tile.min_y,
                        clipped.max_x - tile.min_x,
                        clipped.max_y - tile.min_y,
                    ),
                )
            )
    return kept
```

- [ ] **Step 4: Add rendering and observation generation**

The orchestration layer must call:

```python
metadata = render_dxf_to_png(source_path, full_image_path, width=3200, height=2400)
model_bounds = Bounds(
    metadata["modelBounds"]["minX"],
    metadata["modelBounds"]["minY"],
    metadata["modelBounds"]["maxX"],
    metadata["modelBounds"]["maxY"],
)
```

For each source, create four deterministic render observations using fixed line-weight/contrast/noise profiles derived from the source seed. Full-image labels retain classes `2` and `3`; tile labels retain classes `0` and `1`. Empty tile label files are valid negatives. Negative retention must use a seeded sample and the configured `negativeTileRatio`.

Preview generation must draw class-colored rectangles and labels over a sampled full image and sampled tiles, then save at most 20 reviewed candidates under `.run/vision-dataset/previews/`.

- [ ] **Step 5: Verify tile and generation tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_dataset_tiles.py tools\tests\test_vision_dataset_generation.py -q
```

Expected: all tests pass.

- [ ] **Step 6: Commit**

```powershell
git add tools/vision_dataset/tiles.py tools/vision_dataset/previews.py tools/tests/test_vision_dataset_tiles.py tools/tests/test_vision_dataset_generation.py
git commit -m "feat: emit dual-scale vision observations"
```

### Task 5: Add Stable Splits, Manifest, Statistics, And One-Command Generation

**Files:**
- Create: `tools/vision_dataset/manifest.py`
- Create: `tools/generate_vision_dataset.py`
- Modify: `tools/validate_vision_dataset.py`
- Modify: `tools/tests/test_validate_vision_dataset.py`
- Extend: `tools/tests/test_vision_dataset_generation.py`

- [ ] **Step 1: Add failing validation assertions**

Add tests proving:

```python
def test_rejects_class_below_configured_minimum(tmp_path):
    write_dataset(tmp_path)
    result = validate_dataset(
        tmp_path,
        require_samples=True,
        minimum_observations_per_class=2,
    )
    assert any("title_block has 1 observations; requires 2" in error for error in result.errors)


def test_reports_negative_images_and_unique_groups(tmp_path):
    write_dataset(tmp_path)
    result = validate_dataset(tmp_path, require_samples=True)
    assert result.groups == 1
    assert result.class_counts == {"title_block": 1}
    assert result.negative_images == 0
```

- [ ] **Step 2: Confirm the new assertions fail**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_validate_vision_dataset.py -q
```

Expected: failures because `ValidationResult` lacks the new fields and parameter.

- [ ] **Step 3: Extend validation without weakening existing provenance checks**

Change the result contract to:

```python
@dataclass
class ValidationResult:
    images: int
    labels: int
    boxes: int
    groups: int
    negative_images: int
    class_counts: dict[str, int]
    errors: list[str]
    warnings: list[str]
```

Count labels by class name, count zero-box label files as negatives, count unique `groupId` values, and enforce `minimum_observations_per_class` only when the argument is greater than zero. Keep group leakage, license, hash, annotation status, and public-release checks unchanged.

- [ ] **Step 4: Implement deterministic source splitting and manifests**

```python
def split_group_ids(group_ids: list[str], counts: dict[str, int], seed: int) -> dict[str, str]:
    ordered = sorted(group_ids)
    random.Random(seed).shuffle(ordered)
    train_end = counts["train"]
    val_end = train_end + counts["val"]
    return {
        group_id: (
            "train"
            if index < train_end
            else "val"
            if index < val_end
            else "test"
        )
        for index, group_id in enumerate(ordered)
    }
```

`manifest.json` must include:

```json
{
  "schemaVersion": 2,
  "datasetVersion": "0.2.0",
  "generatorVersion": "vision-factory-1",
  "configurationSha256": "64 lowercase hexadecimal characters computed from generation.json",
  "classesSha256": "64 lowercase hexadecimal characters computed from classes.json",
  "statistics": {
    "sourceGroups": {"train": 140, "val": 30, "test": 30},
    "uniqueCadTargetsByClass": {},
    "renderedObservationsByClass": {},
    "negativeImages": 0,
    "imagesByChannel": {"full": 0, "tile": 0}
  },
  "samples": []
}
```

Each sample must record `image`, `label`, `split`, `channel`, `groupId`, `scenarioId`, `seed`, `renderVariant`, `sourceType`, `source`, `license`, `publicReleaseApproved`, `annotationStatus`, `sha256`, `sourceDxfSha256`, and the target IDs represented in the label.

- [ ] **Step 5: Add the CLI**

The CLI contract is:

```powershell
.\.venv\Scripts\python.exe tools\generate_vision_dataset.py `
  --config datasets\vision\generation.json `
  --output .run\vision-dataset `
  --clean
```

`--clean` may delete only the resolved output directory after verifying it is inside the repository `.run` directory. The command must generate sources, renders, tiles, labels, previews, `classes.json`, `data.yaml`, `manifest.json`, and `statistics.json`; then call `validate_dataset(..., require_samples=True, minimum_observations_per_class=800)`. It exits nonzero on any validation error.

When `--source-limit 10` is used, derive the smoke split as `7/2/1` and do not compare it with the standard `140/30/30` counts. The standard run without `--source-limit` must use the configured counts exactly.

- [ ] **Step 6: Run a 10-source smoke profile**

Run:

```powershell
.\.venv\Scripts\python.exe tools\generate_vision_dataset.py `
  --config datasets\vision\generation.json `
  --output .run\vision-dataset-smoke `
  --source-limit 10 `
  --minimum-observations-per-class 0 `
  --clean
.\.venv\Scripts\python.exe tools\validate_vision_dataset.py `
  --root .run\vision-dataset-smoke `
  --require-samples
```

Expected: generation succeeds, validation reports nonzero full images, tiles, boxes, groups, and negatives.

- [ ] **Step 7: Verify tests and commit**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_dataset_config.py tools\tests\test_vision_dataset_coordinates.py tools\tests\test_vision_dataset_tiles.py tools\tests\test_vision_dataset_generation.py tools\tests\test_validate_vision_dataset.py -q
```

Expected: all selected tests pass.

Commit:

```powershell
git add tools/vision_dataset tools/generate_vision_dataset.py tools/validate_vision_dataset.py tools/tests datasets/vision
git commit -m "feat: generate validated YOLO vision dataset"
```

### Task 6: Run The Standard Baseline And Review Previews

**Files:**
- Modify: `datasets/vision/README.md`
- Modify: `docs/datasets/specification.md`
- Modify: `docs/quality/verification.md`
- Create: `datasets/vision/previews/README.md`
- Add: at most 12 reviewed preview PNG files under `datasets/vision/previews/`

- [ ] **Step 1: Generate the 200-source dataset**

Run:

```powershell
.\.venv\Scripts\python.exe tools\generate_vision_dataset.py `
  --config datasets\vision\generation.json `
  --output .run\vision-dataset `
  --clean
```

Expected:

- 200 source groups;
- 140/30/30 group split;
- at least 800 rendered observations for each class;
- nonzero target-free images;
- no cross-split group leakage;
- generation and validation exit code `0`.

- [ ] **Step 2: Review generated overlays**

Inspect every image in `.run/vision-dataset/previews/`. Reject the run if a box is visibly shifted, cropped below threshold, assigned to the wrong class, or attached to a distractor. Copy no more than 12 representative approved previews into `datasets/vision/previews/`.

- [ ] **Step 3: Prove reproducibility**

Generate a second run:

```powershell
.\.venv\Scripts\python.exe tools\generate_vision_dataset.py `
  --config datasets\vision\generation.json `
  --output .run\vision-dataset-repeat `
  --clean
Get-FileHash .run\vision-dataset\manifest.json -Algorithm SHA256
Get-FileHash .run\vision-dataset-repeat\manifest.json -Algorithm SHA256
```

Expected: both manifest hashes are identical.

- [ ] **Step 4: Document the honest counting boundary**

The docs must explicitly state:

- `uniqueCadTargetsByClass` counts distinct CAD-owned targets;
- `renderedObservationsByClass` counts training observations after deterministic render variants and tiling;
- the 800 minimum applies to rendered observations, not 800 independent real-world drawings;
- synthetic metrics cannot be presented as shipyard accuracy.

- [ ] **Step 5: Run the full Python regression**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest cad_worker\tests tools\tests -q
```

Expected: all tests pass.

- [ ] **Step 6: Commit**

```powershell
git add datasets/vision/previews datasets/vision/README.md docs/datasets/specification.md docs/quality/verification.md
git commit -m "docs: publish reviewed vision dataset baseline"
```

## Acceptance Check

Run:

```powershell
.\.venv\Scripts\python.exe tools\validate_vision_dataset.py `
  --root .run\vision-dataset `
  --require-samples `
  --minimum-observations-per-class 800
```

The plan is complete only when the validator reports 200 isolated source groups, four nonzero class counts at or above 800 observations, nonzero negatives, valid provenance, and no errors.
