# YOLOv8 Phase 1 Baseline Design

## Goal

Build the first reproducible four-class YOLOv8 baseline for ShipCAD Review and connect it to the existing evidence-aware review workflow.

The baseline must prove the complete engineering path:

```text
parametric CAD generation
  -> high-resolution rendering
  -> geometry-derived labels
  -> grouped train/validation/test split
  -> YOLOv8n training and evaluation
  -> dual-path inference
  -> YOLO_SYMBOL evidence
  -> deterministic rule or knowledge-clause consumption
  -> issue location and report output
```

The baseline is not a claim of shipyard-wide accuracy, classification-society compliance or production readiness.

## Confirmed Decisions

- Train one four-class `YOLOv8n` model.
- Classes remain fixed as:
  - `0 welding_symbol`
  - `1 section_marker`
  - `2 title_block`
  - `3 revision_block`
- Use a dual-scale dataset:
  - full-drawing images for large regions;
  - overlapping high-resolution tiles for small symbols.
- Generate the standard baseline from about 200 deterministic CAD source drawings.
- Require at least 800 usable instances per class plus target-free and confusing negative samples.
- Store generators, reviewed scenarios, seeds, manifests and a small preview subset in Git.
- Generate the full dataset under `.run/vision-dataset/`.
- Store training outputs under `.run/vision-training/`.
- Store model weights under `models/`; generated datasets and weights remain outside Git.
- Use synthetic data for training and validation.
- Build a separate frozen public test set from legally reusable drawings or engineering images.
- Optimize for a trustworthy, reproducible engineering baseline rather than a preselected metric.
- Use one model with full-image and tiled inference instead of maintaining two models.

## Architecture

### Dataset Factory

The existing parameterized CAD factory is extended with a vision-specific generation path. It produces deterministic DXF source drawings containing ship-oriented structural backgrounds and the four target classes.

The factory owns:

- reviewed scenario configuration;
- fixed random seeds;
- target placement and geometry;
- distractor and negative-sample placement;
- DXF generation;
- render requests;
- source-space target bounds;
- dataset grouping and provenance.

AI may suggest scenario variants, but it does not produce trusted labels or expected outcomes. Trusted annotations come from controlled CAD entities and deterministic coordinate conversion.

### Training Pipeline

The training pipeline owns:

- dataset validation;
- Ultralytics configuration;
- deterministic split files;
- training invocation;
- metric extraction;
- plots and confusion matrices;
- false-positive and false-negative galleries;
- model metadata and export.

It must not alter the frozen public test set or use it for checkpoint selection.

### Vision Worker

The Vision Worker remains an independent FastAPI service. It loads the configured Phase 1 model and performs:

- full-image inference for `title_block` and `revision_block`;
- overlapping tiled inference for `welding_symbol` and `section_marker`;
- tile-to-source coordinate mapping;
- class-aware deduplication;
- strict output validation.

The Worker returns detections only. It does not decide whether a drawing is compliant.

### Backend And Frontend

Spring Boot stores validated detections as `YOLO_SYMBOL` evidence using the existing `ReviewEvidence.location` coordinate contract. Rules and knowledge clauses decide whether evidence becomes a `ReviewIssue`.

The frontend displays:

- class name;
- confidence;
- original-image bounds;
- mapped CAD location when available;
- inference source;
- evidence-to-issue relationship.

## Synthetic Source Drawings

Generate approximately 200 source drawings using several ship-oriented background templates, such as:

- ship section;
- watertight bulkhead;
- deck grid;
- structural detail sheet;
- title and revision sheet variants.

Each source drawing varies within reviewed bounds:

- page and frame proportions;
- symbol count, scale and placement;
- line width and linetype;
- font and text density;
- structure density;
- title and revision table layouts;
- dimensions, leaders, ordinary arrows and notes;
- target-free regions and visually similar distractors.

Generation must remain reproducible from:

- scenario ID;
- scenario schema version;
- generator version;
- fixed random seed.

## Annotation Generation

Annotations are derived from known CAD geometry, not inferred from rendered pixels.

For every target:

1. record its CAD model-space bounds;
2. render the drawing with authoritative render metadata;
3. convert the CAD bounds into original raster coordinates;
4. clip and validate the raster box;
5. convert the box to normalized YOLO detection format;
6. retain source entity or block identifiers in the generation manifest.

Invalid labels fail generation. Invalid conditions include:

- unknown class ID;
- non-finite coordinate;
- zero-area box;
- box outside the image after clipping;
- missing source ownership;
- missing render transform.

The generator also produces sampled preview images with visible boxes for human review.

## Dual-Scale Dataset

### Full-Drawing Channel

Full-drawing images retain complete title and revision regions. They primarily supervise:

- `title_block`;
- `revision_block`.

Small-symbol labels may remain when still visually meaningful, but their presence is not relied on for Phase 1 recall.

### Tile Channel

High-resolution source renders are divided into overlapping tiles. Tiles primarily supervise:

- `welding_symbol`;
- `section_marker`.

Tile rules:

- all tiles inherit the source drawing `groupId`;
- tiles from one source may only appear in one split;
- a partly cut target is kept only when the retained fraction and class visibility pass fixed thresholds;
- duplicate appearances are allowed as training observations but remain linked to one source target;
- target-free tiles are deliberately retained as negatives.

The exact tile size, overlap and retained-area thresholds are versioned configuration, not hidden constants.

## Dataset Split

Synthetic source drawings are split by source `groupId`:

| Split | Source drawings | Approximate ratio |
| --- | ---: | ---: |
| train | 140 | 70% |
| val | 30 | 15% |
| synthetic-test | 30 | 15% |

All full images, tiles and deterministic variants from one source drawing stay in the same split.

The public test set is separate:

- target: 20-30 legally reusable source drawings or high-resolution engineering images;
- no public-test image participates in training or validation;
- licenses, source URLs, fixed revisions, hashes and redistribution constraints are recorded;
- uncertain licenses are rejected;
- ambiguous class labels are flagged for user review;
- the test set is frozen before final evaluation.

If redistribution is not permitted, the repository stores only the manifest and a reproducible local download process under `.run/`.

## Dataset Size And Balance

The standard baseline targets:

- approximately 200 synthetic source drawings;
- at least 800 usable instances for each of the four classes;
- explicit target-free images and tiles;
- hard negatives including ordinary leaders, arrows, tables, borders, dimension geometry and dense structural lines.

The generator reports:

- source count by split;
- image and tile count by split;
- target count by class and split;
- negative image count;
- box-size distribution;
- source-template distribution.

Generation fails if class minimums or group-isolation constraints are not met.

## Augmentation

Random augmentation is limited to the training split.

Allowed Phase 1 augmentation includes:

- modest scale and translation;
- small rotations appropriate for drawing orientation;
- contrast and brightness changes;
- line-thickness variation;
- light blur;
- compression artifacts;
- controlled scan-style noise.

Validation, synthetic test and public test remain fixed and deterministic.

Augmentation must not make symbol identity ambiguous or transform title and revision regions into unrealistic geometry.

## Training Configuration

Use Ultralytics YOLOv8 with:

- model: `YOLOv8n`;
- initialization: official pretrained weights;
- image size: `640`;
- initial batch size: `8`;
- fallback batch size: `4` if required by the 6 GB GPU;
- maximum epochs: `100`;
- early stopping patience: `20`;
- fixed random seed;
- best checkpoint selected only from validation results.

The training record includes:

- exact command and configuration;
- dataset manifest hash;
- Ultralytics, PyTorch and CUDA versions;
- GPU name and memory;
- start and finish time;
- selected checkpoint;
- effective batch size;
- stopping epoch.

## Evaluation

Synthetic and public results are reported separately.

Required per-class metrics:

- Precision;
- Recall;
- mAP50;
- mAP50-95.

Required artifacts:

- confusion matrix;
- precision-recall curves;
- per-class false-positive gallery;
- per-class false-negative gallery;
- confidence distribution;
- detection count and latency for full-image and tiled paths;
- machine-readable metrics JSON;
- human-readable Markdown summary.

There is no fabricated minimum accuracy target for the first baseline. The baseline succeeds when:

1. generation, training and evaluation are reproducible;
2. every class has valid labels and produces measurable detections;
3. one class cannot fail silently behind aggregate metrics;
4. the model loads in the Vision Worker;
5. the real product evidence path completes;
6. public-test domain gaps and failures are documented honestly.

Synthetic metrics must never be described as real-world ship-drawing accuracy.

## Dual-Path Inference

The Worker performs:

### Full-Image Pass

- resize the source image using the model's standard letterbox behavior;
- retain detections for large-region classes;
- map boxes back to original raster coordinates.

### Tiled Pass

- split the original render into overlapping tiles;
- run the same four-class model on each tile;
- retain small-symbol classes;
- map tile boxes back to original raster coordinates.

### Merge

- validate class IDs, confidence and finite bounds;
- clip boxes to original image dimensions;
- merge detections by class using configured IoU/NMS thresholds;
- preserve inference source metadata;
- return stable ordering for reproducible tests.

Using one model keeps deployment simple. Full-image and tile class filtering prevents large-region duplicate boxes and reduces small-symbol loss.

## Evidence And Rules

Every accepted detection is stored as `YOLO_SYMBOL` evidence with:

- model identity and model metadata hash;
- class ID and class name;
- confidence;
- original-image bounds;
- image dimensions;
- render source;
- raster-to-CAD transform when available;
- inference path (`full` or `tile`);
- tile metadata when applicable.

Rule boundary:

- `title_block` continues to support visual/CAD title-block conflict checks;
- `revision_block` may be combined with version changes, revision records and OCR evidence;
- `welding_symbol` and `section_marker` first remain locatable evidence;
- new compliance issues require explicit deterministic rules and knowledge clauses;
- model confidence alone never closes, rejects or approves a drawing.

## Failure Handling

The Vision Worker fails explicitly when:

- the model path is missing;
- the weight file is invalid;
- the model class map differs from the Phase 1 taxonomy;
- the source image is invalid or exceeds configured limits;
- a tile inference fails;
- output contains an unknown class, non-finite confidence or invalid bounds.

Partial tile results are not silently accepted. The review task records a failed Vision step and its safe error reason.

Rule-only review remains available when automatic Vision is disabled. A failed Vision step in an explicitly multimodal task must remain visible and must not be rewritten as an empty successful detection.

## Repository And Artifact Boundaries

Tracked in Git:

- generators;
- schemas;
- reviewed source scenarios;
- fixed seeds;
- class taxonomy;
- manifests and provenance templates;
- dataset validation code;
- training and evaluation scripts;
- tests;
- a small reviewed preview subset;
- summarized baseline documentation.

Ignored:

- `.run/vision-dataset/`;
- `.run/vision-training/`;
- downloaded public source files unless redistribution is explicitly approved;
- `models/*.pt`;
- exported ONNX or TensorRT artifacts;
- private or customer drawings.

After the baseline stabilizes, the reproducible dataset and weights may be released as separate versioned artifacts with their own license and checksums.

## Testing

### Dataset Tests

- deterministic generation from the same seed;
- different seeds create material variation;
- source ownership and class mapping;
- raster-box conversion;
- box clipping and invalid-box rejection;
- class minimums and negative samples;
- group isolation across splits;
- manifest and hash reproducibility;
- preview overlays render nonblank and aligned.

### Training Tests

- dataset validator requires samples;
- training configuration smoke on a tiny fixture;
- metric parser and report generation;
- model class-map validation;
- checkpoint metadata creation.

### Inference Tests

- full-image coordinate mapping;
- tile coordinate mapping;
- overlap and edge-target handling;
- class-aware NMS;
- stable output ordering;
- invalid model and invalid detection failures.

### Product Tests

- real Phase 1 weight loads in Vision Worker;
- version-rendered detection creates `YOLO_SYMBOL`;
- evidence preserves raster and CAD mapping;
- rule consumption produces traceable evidence references;
- report includes visual evidence;
- frontend can display and focus mapped visual evidence;
- existing full MVP acceptance remains green.

## Acceptance Criteria

- About 200 deterministic synthetic CAD source drawings can be generated.
- Each class has at least 800 usable instances.
- Train, validation and synthetic-test groups have no source leakage.
- A frozen licensed public-test manifest exists with reviewed usable samples.
- One command validates and generates the dataset.
- One command trains and evaluates the baseline.
- Metrics and failure galleries are written to `.run/vision-training/`.
- A Phase 1 model loads in the Vision Worker.
- Full-image and tiled inference return validated original-image coordinates.
- The backend stores detections as traceable `YOLO_SYMBOL` evidence.
- At least one explicit rule consumes real model evidence in a live product E2E.
- Existing deterministic rules and the complete MVP acceptance continue to pass.

## Explicit Limitations

- Synthetic data does not establish real shipyard accuracy.
- A small public test set measures only the collected sources and classes.
- Model detection is evidence, not a compliance decision.
- Welding and section symbol completeness still requires CAD, OCR, rule or knowledge evidence.
- Production latency for very large drawings requires later profiling and possibly adaptive tiling.
- Model weights and generated data need separate release and license review before public distribution.
