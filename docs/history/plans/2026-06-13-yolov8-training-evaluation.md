# YOLOv8 Training And Evaluation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Train, evaluate, and package a reproducible YOLOv8n Phase 1 baseline with per-class metrics, failure galleries, model metadata, and a separately reported frozen public test set.

**Architecture:** A small Python training package validates the generated dataset before invoking Ultralytics, records the exact environment and dataset identity, retries once with batch size 4 only for CUDA out-of-memory, and writes normalized evaluation artifacts under `.run/vision-training/`. Public-test collection is a provenance-gated data curation flow and never influences checkpoint selection.

**Tech Stack:** Python 3.11, Ultralytics YOLOv8, PyTorch/CUDA, Pillow, pytest, JSON, Markdown.

---

## Preconditions

- Complete `2026-06-13-yolov8-vision-dataset-factory.md`.
- Complete `2026-06-13-yolov8-dual-path-inference.md` before final latency evaluation.
- `.run/vision-dataset/` passes `tools/validate_vision_dataset.py`.
- NVIDIA RTX 4050 Laptop GPU is visible through `nvidia-smi`.
- Model and dataset artifacts remain ignored by Git.

## File Map

- Create `datasets/vision/training.json`: fixed training and evaluation settings.
- Create `datasets/vision/schemas/training.schema.json`: strict config schema.
- Create `datasets/vision/public_test_manifest.json`: frozen provenance and review status.
- Create `tools/vision_training/config.py`: config loading and command construction.
- Create `tools/vision_training/environment.py`: runtime and GPU inventory.
- Create `tools/vision_training/metadata.py`: dataset/model hashes and run record.
- Create `tools/vision_training/metrics.py`: normalized per-class metric extraction.
- Create `tools/vision_training/galleries.py`: false-positive/false-negative gallery generation.
- Create `tools/train_vision_baseline.py`: training orchestration and batch fallback.
- Create `tools/evaluate_vision_baseline.py`: synthetic/public evaluation and reports.
- Create `tools/validate_public_vision_test.py`: provenance and frozen-set validation.
- Create `tools/tests/test_vision_training_config.py`.
- Create `tools/tests/test_vision_training_metadata.py`.
- Create `tools/tests/test_vision_metrics.py`.
- Create `tools/tests/test_public_vision_test.py`.
- Modify `THIRD_PARTY_LICENSES.md`, `docs/datasets/specification.md`, and `docs/quality/verification.md`.

### Task 1: Define Training Configuration And Run Identity

**Files:**
- Create: `datasets/vision/training.json`
- Create: `datasets/vision/schemas/training.schema.json`
- Create: `tools/vision_training/__init__.py`
- Create: `tools/vision_training/config.py`
- Test: `tools/tests/test_vision_training_config.py`

- [ ] **Step 1: Write failing configuration tests**

```python
from pathlib import Path

from tools.vision_training.config import load_training_config, training_arguments


def test_standard_training_arguments():
    config = load_training_config(Path("datasets/vision/training.json"))
    arguments = training_arguments(config, Path(".run/vision-dataset/data.yaml"), Path(".run/run"))
    assert arguments["imgsz"] == 640
    assert arguments["batch"] == 8
    assert arguments["epochs"] == 100
    assert arguments["patience"] == 20
    assert arguments["seed"] == 20260613
    assert arguments["deterministic"] is True
    assert arguments["project"] == ".run/run"
```

- [ ] **Step 2: Verify failure**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_training_config.py -q
```

Expected: import failure for `tools.vision_training.config`.

- [ ] **Step 3: Add the standard configuration**

```json
{
  "schemaVersion": "1.0",
  "baselineId": "shipcad-yolov8n-phase1",
  "seed": 20260613,
  "baseModel": ".tools/downloads/yolov8/yolov8n.pt",
  "imageSize": 640,
  "batchSize": 8,
  "fallbackBatchSize": 4,
  "epochs": 100,
  "patience": 20,
  "workers": 4,
  "device": 0,
  "augmentation": {
    "degrees": 3.0,
    "translate": 0.08,
    "scale": 0.15,
    "fliplr": 0.0,
    "flipud": 0.0,
    "hsvH": 0.0,
    "hsvS": 0.0,
    "hsvV": 0.15
  }
}
```

The schema must reject unknown keys, negative values, unsupported base-model paths, and nonzero flips. The config loader must require the exact baseline ID and fixed seed.

- [ ] **Step 4: Implement argument construction**

```python
def training_arguments(config: dict, data_yaml: Path, run_root: Path) -> dict:
    augmentation = config["augmentation"]
    return {
        "data": str(data_yaml),
        "imgsz": config["imageSize"],
        "batch": config["batchSize"],
        "epochs": config["epochs"],
        "patience": config["patience"],
        "seed": config["seed"],
        "deterministic": True,
        "workers": config["workers"],
        "device": config["device"],
        "project": str(run_root),
        "name": config["baselineId"],
        "exist_ok": False,
        "degrees": augmentation["degrees"],
        "translate": augmentation["translate"],
        "scale": augmentation["scale"],
        "fliplr": augmentation["fliplr"],
        "flipud": augmentation["flipud"],
        "hsv_h": augmentation["hsvH"],
        "hsv_s": augmentation["hsvS"],
        "hsv_v": augmentation["hsvV"],
    }
```

- [ ] **Step 5: Verify and commit**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_training_config.py -q
```

Expected: all tests pass.

Commit:

```powershell
git add datasets/vision/training.json datasets/vision/schemas/training.schema.json tools/vision_training tools/tests/test_vision_training_config.py
git commit -m "feat: define YOLOv8 baseline training contract"
```

### Task 2: Prepare Official Base Weights And Record The Environment

**Files:**
- Create: `tools/vision_training/environment.py`
- Create: `tools/vision_training/metadata.py`
- Test: `tools/tests/test_vision_training_metadata.py`
- Modify: `THIRD_PARTY_LICENSES.md`

- [ ] **Step 1: Write metadata tests**

```python
from pathlib import Path

from tools.vision_training.metadata import build_run_metadata


def test_run_metadata_contains_reproducibility_fields(tmp_path):
    dataset_manifest = tmp_path / "manifest.json"
    dataset_manifest.write_text('{"datasetVersion":"0.2.0"}', encoding="utf-8")
    weights = tmp_path / "yolov8n.pt"
    weights.write_bytes(b"weights")
    result = build_run_metadata(
        baseline_id="shipcad-yolov8n-phase1",
        dataset_manifest=dataset_manifest,
        base_weights=weights,
        effective_batch_size=8,
        environment={"gpu": {"name": "test", "memoryMiB": 6144}},
    )
    assert len(result["datasetManifestSha256"]) == 64
    assert len(result["baseWeightsSha256"]) == 64
    assert result["effectiveBatchSize"] == 8
```

- [ ] **Step 2: Confirm failure**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_training_metadata.py -q
```

Expected: import failure for `tools.vision_training.metadata`.

- [ ] **Step 3: Implement environment collection**

Collect:

```python
def collect_environment() -> dict:
    import platform

    import torch
    import ultralytics

    gpu = {
        "available": torch.cuda.is_available(),
        "name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "",
        "memoryMiB": (
            round(torch.cuda.get_device_properties(0).total_memory / 1024 / 1024)
            if torch.cuda.is_available()
            else 0
        ),
        "cuda": torch.version.cuda or "",
    }
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "ultralytics": ultralytics.__version__,
        "torch": torch.__version__,
        "gpu": gpu,
    }
```

`build_run_metadata` must add UTC start/finish timestamps, config hash, dataset manifest hash, base-weight hash, selected-checkpoint hash, effective batch size, stopping epoch, and the exact serialized training arguments.

- [ ] **Step 4: Download only from the current official Ultralytics release**

Before downloading, verify the current official YOLOv8n asset URL through Ultralytics documentation or the official `ultralytics/assets` GitHub release. Save it only as:

```text
.tools/downloads/yolov8/yolov8n.pt
```

Record the verified URL, retrieval date, SHA-256, purpose, and AGPL/commercial licensing note in `THIRD_PARTY_LICENSES.md`. Do not use a mirror, model-sharing re-upload, or unverified weight.

Verify:

```powershell
Get-FileHash .tools\downloads\yolov8\yolov8n.pt -Algorithm SHA256
```

- [ ] **Step 5: Verify metadata tests and commit**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_training_metadata.py -q
```

Expected: all tests pass.

Commit only code and license documentation; do not add the weight:

```powershell
git add tools/vision_training/environment.py tools/vision_training/metadata.py tools/tests/test_vision_training_metadata.py THIRD_PARTY_LICENSES.md
git commit -m "feat: record YOLO training provenance"
```

### Task 3: Implement Safe Training With One OOM Fallback

**Files:**
- Create: `tools/train_vision_baseline.py`
- Extend: `tools/tests/test_vision_training_config.py`

- [ ] **Step 1: Write fallback tests with a fake trainer**

```python
import pytest

from tools.vision.train_vision_baseline import train_with_batch_fallback


class FakeModel:
    def __init__(self):
        self.batches = []

    def train(self, **arguments):
        self.batches.append(arguments["batch"])
        if arguments["batch"] == 8:
            raise RuntimeError("CUDA out of memory")
        return {"save_dir": ".run/fake"}


def test_retries_once_with_configured_fallback_batch():
    model = FakeModel()
    result, effective_batch = train_with_batch_fallback(model, {"batch": 8}, 4)
    assert result == {"save_dir": ".run/fake"}
    assert effective_batch == 4
    assert model.batches == [8, 4]


def test_does_not_hide_non_oom_failure():
    class BrokenModel:
        def train(self, **arguments):
            raise RuntimeError("dataset missing")

    with pytest.raises(RuntimeError, match="dataset missing"):
        train_with_batch_fallback(BrokenModel(), {"batch": 8}, 4)
```

- [ ] **Step 2: Confirm failure**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_training_config.py -q
```

Expected: import failure for `tools.vision.train_vision_baseline`.

- [ ] **Step 3: Implement fallback and CLI orchestration**

```python
def train_with_batch_fallback(model, arguments: dict, fallback_batch: int):
    try:
        return model.train(**arguments), arguments["batch"]
    except RuntimeError as exc:
        if "out of memory" not in str(exc).lower():
            raise
        retry = dict(arguments)
        retry["batch"] = fallback_batch
        return model.train(**retry), fallback_batch
```

The CLI must:

1. resolve all paths under the repository;
2. validate `.run/vision-dataset`;
3. require CUDA and at least 5,500 MiB reported device memory for the standard run;
4. create a UTC-named directory such as `.run/vision-training/20260613T120000Z/`;
5. import `ultralytics.YOLO` only after validation;
6. load `.tools/downloads/yolov8/yolov8n.pt`;
7. call `train_with_batch_fallback`;
8. copy the selected `best.pt` to `models/shipcad-yolov8n-phase1.pt`;
9. write `run-metadata.json`;
10. exit nonzero if `best.pt` is absent.

- [ ] **Step 4: Run a one-epoch smoke**

Run:

```powershell
.\.venv\Scripts\python.exe tools\train_vision_baseline.py `
  --config datasets\vision\training.json `
  --dataset .run\vision-dataset-smoke `
  --epochs 1 `
  --run-root .run\vision-training-smoke
```

Expected: one checkpoint is created, metadata contains the effective batch size and environment, and no generated artifact is staged by Git.

- [ ] **Step 5: Verify and commit**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_training_config.py tools\tests\test_vision_training_metadata.py -q
git status --short
```

Expected: tests pass; `.run`, `models`, and downloaded weights do not appear in Git status.

Commit:

```powershell
git add tools/train_vision_baseline.py tools/tests/test_vision_training_config.py
git commit -m "feat: train YOLO baseline with safe batch fallback"
```

### Task 4: Normalize Per-Class Metrics And Failure Galleries

**Files:**
- Create: `tools/vision_training/metrics.py`
- Create: `tools/vision_training/galleries.py`
- Create: `tools/evaluate_vision_baseline.py`
- Test: `tools/tests/test_vision_metrics.py`

- [ ] **Step 1: Write metric normalization tests**

```python
from tools.vision_training.metrics import normalize_detection_metrics


def test_normalizes_every_phase_one_class():
    result = normalize_detection_metrics(
        class_names={0: "welding_symbol", 1: "section_marker", 2: "title_block", 3: "revision_block"},
        precision=[0.1, 0.2, 0.3, 0.4],
        recall=[0.5, 0.6, 0.7, 0.8],
        map50=[0.2, 0.3, 0.4, 0.5],
        map5095=[0.1, 0.15, 0.2, 0.25],
    )
    assert list(result) == ["welding_symbol", "section_marker", "title_block", "revision_block"]
    assert result["title_block"]["mAP50"] == 0.4


def test_missing_class_metric_is_explicit():
    result = normalize_detection_metrics(
        class_names={0: "welding_symbol", 1: "section_marker", 2: "title_block", 3: "revision_block"},
        precision=[0.1],
        recall=[0.5],
        map50=[0.2],
        map5095=[0.1],
    )
    assert result["revision_block"]["status"] == "not_measured"
```

- [ ] **Step 2: Confirm failure**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_metrics.py -q
```

Expected: import failure.

- [ ] **Step 3: Implement normalized metrics**

Each class entry must contain:

```python
{
    "status": "measured",
    "precision": float(precision[index]),
    "recall": float(recall[index]),
    "mAP50": float(map50[index]),
    "mAP50_95": float(map5095[index]),
}
```

When an index is absent, use:

```python
{
    "status": "not_measured",
    "precision": None,
    "recall": None,
    "mAP50": None,
    "mAP50_95": None,
}
```

- [ ] **Step 4: Implement evaluation artifacts**

`tools/evaluate_vision_baseline.py` must evaluate `val`, synthetic `test`, and optionally public test as separate named domains. It writes:

```text
metrics.json
summary.md
confusion_matrix.png
pr_curves/
confidence_distribution.json
latency.json
```

Create one concrete directory per Phase 1 class under both gallery roots:

```text
false_positives/welding_symbol/
false_positives/section_marker/
false_positives/title_block/
false_positives/revision_block/
false_negatives/welding_symbol/
false_negatives/section_marker/
false_negatives/title_block/
false_negatives/revision_block/
```

The gallery code must match predictions to ground truth by class and IoU `0.5`, sort false positives by confidence descending, sort false negatives by target area ascending, and render up to 50 examples per class. A missing class must appear in `summary.md` as `not_measured`, never disappear from the report.

Validate the trained checkpoint taxonomy before evaluation:

```python
EXPECTED_CLASSES = {
    0: "welding_symbol",
    1: "section_marker",
    2: "title_block",
    3: "revision_block",
}


def validate_checkpoint_classes(names) -> None:
    normalized = dict(names) if isinstance(names, dict) else dict(enumerate(names))
    if normalized != EXPECTED_CLASSES:
        raise ValueError(f"checkpoint class map mismatch: {normalized}")
```

Add a unit test that rejects a checkpoint map with swapped IDs.

- [ ] **Step 5: Verify and commit**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_metrics.py -q
```

Expected: all tests pass.

Commit:

```powershell
git add tools/vision_training/metrics.py tools/vision_training/galleries.py tools/evaluate_vision_baseline.py tools/tests/test_vision_metrics.py
git commit -m "feat: report per-class YOLO evaluation"
```

### Task 5: Build And Freeze The Licensed Public Test Set

**Files:**
- Create: `datasets/vision/public_test_manifest.json`
- Create: `tools/validate_public_vision_test.py`
- Test: `tools/tests/test_public_vision_test.py`
- Modify: `docs/datasets/specification.md`
- Modify: `THIRD_PARTY_LICENSES.md`

- [ ] **Step 1: Write provenance-gate tests**

```python
from tools.datasets.validate_public_vision_test import validate_public_manifest


def test_rejects_mutable_or_unlicensed_source():
    errors = validate_public_manifest(
        {
            "frozen": True,
            "samples": [
                {
                    "id": "sample-1",
                    "sourceUrl": "https://example.invalid/latest.dxf",
                    "revision": "",
                    "sha256": "",
                    "license": "unknown",
                    "licenseUrl": "",
                    "annotationStatus": "reviewed",
                    "redistribution": "manifest-only",
                }
            ],
        }
    )
    assert errors


def test_accepts_complete_frozen_entry():
    errors = validate_public_manifest(
        {
            "frozen": True,
            "samples": [
                {
                    "id": "sample-1",
                    "sourceUrl": "https://example.invalid/commit/file.dxf",
                    "revision": "0123456789abcdef",
                    "sha256": "a" * 64,
                    "license": "MIT",
                    "licenseUrl": "https://example.invalid/LICENSE",
                    "annotationStatus": "reviewed",
                    "redistribution": "manifest-only",
                }
            ],
        }
    )
    assert errors == []
```

- [ ] **Step 2: Implement the manifest gate**

Require:

- `frozen: true`;
- 20-30 samples for the final set;
- immutable commit/release URL or explicit revision;
- 64-character SHA-256;
- explicit SPDX-style license;
- license URL;
- `reviewed` annotation status;
- redistribution mode `redistributable` or `manifest-only`;
- no source group present in synthetic data.

- [ ] **Step 3: Curate candidates**

Start with the already recorded immutable candidates in `datasets/external/manifest.json` and `datasets/external/dwg_manifest.json`. Search official project repositories, university/open-hardware repositories, and public research supplements for additional CAD or high-resolution engineering drawings. Reject:

- unclear ownership;
- terms that prohibit evaluation use;
- mutable download links without a fixed revision;
- files whose class labels cannot be reviewed;
- customer, shipyard, or leaked drawings.

Download accepted files only into `.run/public-vision-test/sources/`. Record every accepted source in `datasets/vision/public_test_manifest.json`.

- [ ] **Step 4: Annotate and request only ambiguity review**

Convert or render accepted CAD files through the existing CAD Worker. Create YOLO labels in `.run/public-vision-test/labels/`. Mark any uncertain target in the local review ledger as `ambiguous`; ask the user to review only those images. After review, set every accepted sample to `annotationStatus: reviewed`, freeze the manifest, and compute hashes.

- [ ] **Step 5: Validate and commit metadata**

Run:

```powershell
.\.venv\Scripts\python.exe tools\validate_public_vision_test.py `
  --manifest datasets\vision\public_test_manifest.json `
  --root .run\public-vision-test `
  --require-files
```

Expected: 20-30 frozen, licensed, reviewed samples and zero errors.

Commit only redistributable previews and metadata:

```powershell
git add datasets/vision/public_test_manifest.json tools/validate_public_vision_test.py tools/tests/test_public_vision_test.py docs/datasets/specification.md THIRD_PARTY_LICENSES.md
git commit -m "data: freeze licensed public vision test manifest"
```

### Task 6: Train And Evaluate The Standard Baseline

**Files:**
- Modify: `docs/quality/verification.md`
- Create: `docs/baselines/yolov8-phase1.md`

- [ ] **Step 1: Run standard training**

Run:

```powershell
.\.venv\Scripts\python.exe tools\train_vision_baseline.py `
  --config datasets\vision\training.json `
  --dataset .run\vision-dataset `
  --run-root .run\vision-training
```

Expected: training completes or early-stops; `models/shipcad-yolov8n-phase1.pt` exists; metadata identifies the selected validation checkpoint.

- [ ] **Step 2: Evaluate synthetic and public domains separately**

Run:

```powershell
.\.venv\Scripts\python.exe tools\evaluate_vision_baseline.py `
  --model models\shipcad-yolov8n-phase1.pt `
  --synthetic .run\vision-dataset `
  --public .run\public-vision-test `
  --output .run\vision-training\phase1-evaluation
```

Expected: separate synthetic-test and public-test sections, all four classes listed, failure galleries generated, and latency measured.

- [ ] **Step 3: Document results without an invented threshold**

`docs/baselines/yolov8-phase1.md` must record:

- dataset and model hashes;
- environment;
- effective batch and stopping epoch;
- per-class synthetic metrics;
- per-class public metrics;
- observed domain gaps;
- representative false positives and false negatives;
- known limitations;
- a clear statement that the public set is small and not shipyard-wide evidence.

The human-readable table headings must use `Precision`, `Recall`, `mAP50`, and `mAP50-95`. For latency, call `vision_worker.app.inference.run_dual_path_inference` and report full-image and tiled detection counts plus end-to-end median and p95. Do not maintain a second inference implementation in the evaluation package.

The Markdown summary must link the generated confusion matrix and every per-class precision-recall curve.

- [ ] **Step 4: Run regression and commit documentation**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests vision_worker\tests -q
```

Expected: all tests pass.

Commit:

```powershell
git add docs/baselines/yolov8-phase1.md docs/quality/verification.md
git commit -m "docs: record YOLOv8 phase 1 baseline"
```

## Acceptance Check

The plan is complete only when:

- the official base weight source and SHA-256 are recorded;
- a deterministic training run creates a hashed best checkpoint;
- batch fallback occurs only for CUDA out-of-memory;
- synthetic and public metrics are separate;
- all four classes appear in every report;
- false-positive and false-negative galleries exist;
- the 20-30 sample public manifest is frozen and license-complete;
- generated data, weights, and raw external files remain outside Git.
