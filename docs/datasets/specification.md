# Dataset Specification

This document defines the dataset structure for parser regression, rule validation, and YOLOv8 symbol detection.

## Repository Policy

Allowed:

- Self-created DXF/DWG samples.
- Public samples with compatible licenses.
- Small synthetic images for documentation and tests.
- Label files without proprietary geometry if they are generated from synthetic data.

Not allowed:

- Real shipyard or customer CAD drawings.
- Confidential design data.
- Private model weights.
- Large training outputs.

## Parser And Rule Dataset

Use this structure:

```text
datasets/
  external/
    manifest.json
  factory/
    schemas/
      scenario.schema.json
    scenarios/
      bulkhead_revision_pair_001.json
    manifest.json
  parser/
    cases/
      valid_title_block.dxf
      missing_title_block.dxf
    manifest.json
  rules/
    cases/
      layer_name_invalid.dxf
      placeholder_text.dxf
    expected.json
```

`manifest.json` should describe parser expectations, provenance, checksum, and preview compatibility expectations:

```json
{
  "datasetVersion": "0.1.0",
  "samples": [
    {
      "id": "complex_ship_section",
      "file": "cases/complex_ship_section.dxf",
      "format": "dxf",
      "source": "Self-created synthetic CAD fixture generated inside this repository.",
      "license": "AGPL-3.0-only",
      "generatedBy": "tools/generate_complex_dxf_dataset.py",
      "sha256": "...",
      "parserExpectations": {
        "minEntityCount": 70,
        "requiredLayers": ["S-HULL", "S-FRAME", "DIM-MAIN"],
        "requiredBlocks": ["TITLE_BLOCK", "WELD_SYMBOL"],
        "requiredEntityTypes": ["INSERT", "ATTRIB", "DIMENSION", "HATCH"],
        "minTypeCounts": {"HATCH": 2},
        "bounds": {"minWidth": 280, "minHeight": 70}
      },
      "previewExpectations": {
        "dxfViewerParser": "required",
        "minDxfViewerEntities": 55,
        "minLayerCount": 10,
        "requiresWebglSmoke": true
      }
    }
  ]
}
```

`expected.json` should describe rule expectations:

```json
[
  {
    "id": "placeholder_text",
    "file": "placeholder_text.dxf",
    "versionNo": "V1",
    "expectedRuleCodes": ["TEXT_PLACEHOLDER"],
    "expectedIssueCount": 1,
    "allowUnexpectedRuleCodes": false,
    "expectedEvidence": {
      "TEXT_PLACEHOLDER": {
        "layerName": "TEXT-NOTE",
        "requireEntityRef": true
      }
    }
  }
]
```

The system should not identify samples by file name. File names only help tests locate input files. The actual result must come from CAD parsing, rule execution, or `dxf-viewer` parsing.

For `datasets/parser/manifest.json`, parser expectations use these machine-checkable keys:

- `minEntityCount`: minimum parsed model-space entity count after expanding supported nested evidence such as block attributes.
- `requiredLayers`: layer names that must appear in the parsed DXF layer table.
- `requiredBlocks`: block names that must appear in parsed block references or related attributes.
- `requiredEntityTypes`: entity types such as `INSERT`, `ATTRIB`, `DIMENSION`, `HATCH`, `LWPOLYLINE`, `MTEXT`, or `TEXT`.
- `minTypeCounts`: per-entity minimum counts for dense fixture coverage.
- `requiredTexts`: text snippets that must appear in parsed text evidence.
- `bounds`: minimum model width and height derived from structured CAD evidence.

Preview expectations use:

- `dxfViewerParser`: whether `dxf-viewer` parser compatibility is required.
- `minDxfViewerEntities`: minimum entity count returned by the `dxf-viewer` parser.
- `minLayerCount`: minimum layer count returned by the `dxf-viewer` parser.
- `requiresWebglSmoke`: marks samples that still need real browser WebGL smoke before release notes or demos claim visual quality.

Current parser dataset:

```text
datasets/parser/cases/*.dxf
datasets/parser/manifest.json
```

Current generated parser cases:

- `complex_ship_section.dxf`: hull contour, frames, stiffeners, hatches, dimensions, title attributes and weld symbols.
- `dense_deck_grid.dxf`: dense deck grid with repeated frames, longitudinal members, equipment openings, hatch panels and repeated symbols.
- `bulkhead_penetration_plan.dxf`: watertight bulkhead plan with pipe penetrations, reinforcement collars, pipe centerlines, section marks, dimensions and weld symbols.
- `bulkhead_multi_defect_review.dxf`: the same dense bulkhead domain with five controlled defects covering placeholder text, dimension layer, symbol layer, weld-code ownership and section-identifier ownership.

Generation and acceptance commands:

```powershell
.\.venv\Scripts\python.exe tools\datasets\generate_complex_dxf_dataset.py
.\.venv\Scripts\python.exe tools\checks\check_complex_dxf_dataset.py
node tools\checks\check_dxf_viewer_dataset.mjs
```

`tools/checks/check_complex_dxf_dataset.py` validates provenance, license, SHA-256, CAD Worker parser expectations, HATCH bounds, CAD Worker PNG rendering, render metadata, and nonblank output. `tools/checks/check_dxf_viewer_dataset.mjs` validates that the official `dxf-viewer` parser can parse the same DXF files and see the required layers, blocks, and entity types. Canvas diagnostic rendering is not used as a pass condition.

## AI-Assisted Parametric Dataset Factory

`datasets/factory/` contains reviewed source inputs and generated outputs for the parametric CAD sample factory. The current scenario is `bulkhead_revision_pair_001`, a deterministic watertight-bulkhead V1/V2 pair:

- `datasets/factory/schemas/scenario.schema.json`: JSON Schema contract for scenario inputs.
- `datasets/factory/scenarios/*.json`: reviewed geometry, versions, revision records, controlled changes, and expected outcomes.
- `datasets/factory/manifest.json`: generated DXF file paths, hashes, parser expectations, preview expectations, version expectations, and rule outcomes.
- `datasets/parser/cases/factory_bulkhead_revision_v1.dxf` and `factory_bulkhead_revision_v2.dxf`: deterministic generated DXF artifacts consumed by the normal parser and preview gates.

AI tools may propose candidate scenario JSON, naming variants, or defect combinations, but AI output is not trusted ground truth. A scenario becomes trusted only after schema validation, semantic validation, deterministic generation, hash validation, CAD parser validation, `dxf-viewer` parser validation, and live product-flow validation. The validator derives expected rule outcomes from controlled scenario facts; it must not accept hand-written labels that contradict the injected changes.

The current V1/V2 pair proves one traceability behavior: V1 has no material CAD change and should produce no issues; V2 adds penetration/reinforcement geometry but intentionally lacks a matching current-version `REVISION_BLOCK` record, so it should produce exactly `REVISION_RECORD_CHANGE_REQUIRED`. The E2E gate uploads both versions into one drawing, reviews them in order, verifies that the backend resolves V1 as `previousVersionId`, checks the exact issue set, and confirms version comparison reports two added circles.

Factory commands:

```powershell
.\.venv\Scripts\python.exe tools\datasets\generate_dataset_factory.py
.\.venv\Scripts\python.exe tools\datasets\validate_dataset_factory.py
node tools\checks\check_dxf_viewer_dataset.mjs datasets\factory\manifest.json
.\deploy\run-dataset-factory-e2e.ps1
```

Synthetic pass rates are regression confidence for the current MVP implementation, not real-world accuracy. These samples are self-created engineering fixtures; they do not measure shipyard drawing diversity, classification-society compliance, YOLO symbol recognition accuracy, OCR accuracy, or reviewer agreement. Legal, manually reviewed real drawings would be needed before making field-accuracy claims.

When `requiresWebglSmoke` is `true`, release and demo verification should also run the real browser path:

1. Start backend, CAD Worker, and frontend.
2. Upload or select the fixture through authenticated product state.
3. Confirm `DxfViewerPreview` loads the DXF Blob from `/api/versions/{versionId}/file`.
4. Confirm the layer list and bounds are visible and no official preview error is shown.
5. Capture the `.dxf-webgl-host` area and verify it is not blank.

Automated local smoke command:

```powershell
.\deploy\run-dxf-viewer-smoke.ps1
```

The command starts the development stack by default, uploads `datasets/parser/cases/dense_deck_grid.dxf`, selects the uploaded version in the Vue app, and writes a JSON report plus a WebGL canvas PNG screenshot under `.run/`.

This smoke proves the formal WebGL preview path is usable; it must not be replaced by automatically opening Canvas diagnostics.

Issue focus smoke command:

```powershell
.\deploy\run-dxf-issue-focus-smoke.ps1
```

This command uploads `datasets/rules/cases/invalid_layer_name.dxf`, creates a real review task, waits for the generated `LAYER_NAME_STANDARD` issue, clicks the issue card in the Vue "问题闭环" view, and verifies that the official `dxf-viewer` WebGL canvas gains a red selected-issue highlight. It proves that rule evidence can drive preview positioning; it is not a model-accuracy benchmark.

## External CAD Candidate Registry

`datasets/external/manifest.json` records real open-source DXF candidates without vendoring the third-party files. `datasets/external/dwg_manifest.json` records pinned official LibreDWG DWG regression files without vendoring DWG binaries. Every entry must include:

- immutable source URL pinned to a 40-character Git commit
- source repository, source path, and human-readable source page
- SPDX-style license identifier, license URL, and attribution
- `repositoryInclusion: remote-cache-only`
- SHA-256 and exact file size
- CAD Worker parser/render expectations
- `dxf-viewer` parser expectations

Commands:

```powershell
# No network access; suitable for CI and release-preflight metadata checks.
.\.venv\Scripts\python.exe tools\checks\check_external_dxf_candidates.py --manifest-only

# Download pinned copies into .run, then validate CAD parsing and PNG rendering.
.\.venv\Scripts\python.exe tools\checks\check_external_dxf_candidates.py

# Validate the cached copies with the official dxf-viewer parser.
node tools\checks\check_external_dxf_viewer_candidates.mjs

# Validate pinned official DWG candidates through LibreDWG dwg2dxf and CAD structured parsing.
.\.venv\Scripts\python.exe tools\checks\check_external_dwg_candidates.py --manifest-only
.\.venv\Scripts\python.exe tools\checks\check_external_dwg_candidates.py
```

The external candidates are compatibility inputs, not rule ground truth. A drawing from an open repository cannot be labeled compliant or non-compliant without a separate reviewed rule annotation. Files under CC BY-SA or GPL must preserve their license obligations if they are ever redistributed; the default project policy therefore keeps them as pinned remote cache entries. The official LibreDWG DWG samples validate decode, conversion and structured parsing; they do not guarantee visible default-layer rendering because some source layers are intentionally disabled.

For `datasets/rules/expected.json`, parser expectations use these machine-checkable keys:

- `minEntityCount`: minimum parsed entity count after expanding supported nested evidence such as block attributes.
- `requiredLayers`: layer names that must appear in the parsed DXF layer table.
- `requiredBlocks`: block names that must appear in parsed block references or related attributes.
- `requiredEntityTypes`: entity types such as `DIMENSION` or `ATTRIB` that must appear in the parsed summary.

Current rule golden dataset:

```text
datasets/rules/cases/*.dxf
datasets/rules/expected.json
```

Generation and acceptance commands:

```powershell
.\.venv\Scripts\python.exe tools\datasets\generate_golden_dataset.py
.\.venv\Scripts\python.exe tools\checks\check_rule_golden_coverage.py
.\.venv\Scripts\python.exe tools\e2e\run_golden_e2e.py --keep-going
.\.venv\Scripts\python.exe tools\e2e\run_multimodal_evidence_e2e.py
```

The coverage checker parses the backend's default seeded rules and verifies that every enabled rule has at least one positive golden case and one negative golden case. It also rejects unknown rule codes and malformed `expectedIssueCount` values. The isolated rule golden file currently contains 20 cases; coverage validation also merges validated factory version outcomes, so the current checked baseline is 22 cases covering 19 enabled rules.

The E2E script uploads each DXF, creates a review task, polls until it finishes, verifies the ordered task steps for parse/render/vision/OCR/rules, checks the generated `ReviewIssue.ruleCode` set and exact `expectedIssueCount`, validates parser summary expectations, verifies issue evidence fields such as `layerName`, `entityRef`, required evidence types, and expected evidence coordinate spaces, creates an evidence-aware report, checks that report content cites the expected rules/evidence, checks report object-storage metadata and attachment download, and checks the authenticated version file endpoint used by the official preview path. With `--evict-upload-cache`, it deletes local version/report caches before download or review steps so S3-compatible object storage must restore the files.

`expectedEvidence` may also use `missingOwnedAttributeTag` to assert that the issue entity's CAD handle has no populated attribute with a matching `geometry.parentHandle`. Setting `requireMatchedSibling` additionally proves that another block reference with the same block name does own that attribute, preventing a version-level check from masquerading as per-instance validation. `geometryCenter` asserts the exact CAD center of the entity referenced by an issue, with a numeric tolerance of `1e-6`; the partial-reinforcement fixture uses it to prove that the rule reports the unreinforced opening rather than the nearby compliant opening.

Cases may include optional `reviewTask`, `mockVision`, and `mockOcr` sections. When any case enables `autoVision` or `autoOcr`, `tools/e2e/run_golden_e2e.py` starts deterministic mock Vision/OCR workers on `127.0.0.1:9100` and `127.0.0.1:9200` by default, unless different ports are passed with `--mock-vision-port` and `--mock-ocr-port`. The Spring Boot backend must be configured with matching `SHIPCAD_VISION_URL` and `SHIPCAD_OCR_URL`. These mocks validate orchestration and rule consumption; they do not measure real YOLO or OCR model accuracy.

`tools/e2e/run_multimodal_evidence_e2e.py` remains the broader deterministic live API regression for OCR/YOLO evidence. It uses the missing-title-block DXF fixture plus mock Vision/OCR workers to verify review-task automatic CAD rendering, task-scoped `YOLO_SYMBOL`/`OCR_TEXT` evidence, version evidence endpoints, rule consumption, issue-level `sourceEvidenceId`, AI explanations, and report output.

Current deterministic rule coverage:

- `LAYER_NAME_STANDARD`: nonstandard layer names.
- `EMPTY_LAYER_CHECK`: declared custom layers without entities.
- `TITLE_BLOCK_REQUIRED`: missing title block evidence.
- `VERSION_FORMAT`: non-traceable uploaded version numbers.
- `TEXT_PLACEHOLDER`: unfinished placeholder text such as `TBD`.
- `ENTITY_DENSITY`: abnormally sparse drawings.
- `TITLE_ATTRIBUTE_REQUIRED`: missing title block attributes such as `DRAWING_NO` or `REVISION`.
- `TITLE_DRAWING_NO_FORMAT`: title block `DRAWING_NO` does not use a traceable uppercase alphanumeric plus hyphen segmented format.
- `VERSION_TITLE_CONSISTENCY`: title block revision inconsistent with uploaded version number.
- `DIMENSION_REQUIRED`: structured drawings without parsed `DIMENSION` entities.
- `DIMENSION_LAYER_STANDARD`: dimensions placed outside `DIM-*` layers.
- `TEXT_LAYER_STANDARD`: `TEXT` or `MTEXT` annotations placed outside `TEXT-*`, `TITLE`, `DIM-*`, or `A-*` layers.
- `SYMBOL_LAYER_STANDARD`: welding, section, revision, or other identifiable symbol block references placed outside `SYM-*` layers.
- `WELD_SYMBOL_CODE_REQUIRED`: a `WELD_SYMBOL` block reference has no populated `WELD_CODE` attribute whose `geometry.parentHandle` matches the symbol's CAD handle.
- `SECTION_MARK_ID_REQUIRED`: a `SECTION_MARK` block reference has no populated section identifier attached to its CAD handle. Accepted normalized tags are `SEC_ID`, `SECTION_ID`, `SEC_NO`, and `SECTION_NO`.
- `PENETRATION_REINFORCEMENT_REQUIRED`: each geometrically reliable pipe or bulkhead penetration is matched against spatially associated `REINF-*` or doubler evidence. Concentric circles require a larger reinforcement radius and a bounded center tolerance; non-circular reinforcement requires bounds that enclose and extend beyond the opening bounds. A reinforcement elsewhere on the drawing cannot satisfy the opening. If reinforcement candidates exist but their geometry is unavailable, the rule conservatively avoids a definitive missing-reinforcement claim.
- `REVISION_RECORD_CHANGE_REQUIRED`: when a drawing version has a previous successfully parsed version, the rule compares material CAD entity signatures while excluding title/revision-table-only changes. If material CAD changed and the current version has no matching `REVISION_BLOCK` record, it raises a traceability issue.
- `OCR_PLACEHOLDER_TEXT`: OCR text evidence contains unfinished placeholders such as `TBD`, `TODO`, `XXX`, `待定`, or `未定`.
- `YOLO_TITLE_BLOCK_CAD_MISSING`: YOLO detects a visual title block while CAD structured parsing does not extract a title block.

The parsed entity contract records the owning model-space `INSERT` handle in `ATTRIB.geometry.parentHandle`. This allows per-symbol completeness checks without coordinate inference. Attribute tags are normalized to uppercase alphanumeric characters before controlled-alias matching. Legacy parsed records without parent handles retain conservative version-level behavior: a populated accepted attribute suppresses per-instance claims rather than being assigned by guesswork.

`penetration_partial_reinforcement.dxf` contains two openings on `PIPE-PENETRATION`. Only the opening centered at `(45, 42)` has a concentric `REINF-DOUBLER` circle; the expected issue entity is fixed to the unreinforced opening centered at `(95, 42)`. This validates CAD evidence association only. It does not calculate required reinforcement area, thickness, material, weld strength, or classification-society compliance.

## YOLOv8 Dataset

Use YOLO detection format:

```text
datasets/
  vision/
    classes.json
    manifest.json
    images/
      train/
      val/
      test/
    labels/
      train/
      val/
      test/
    data.yaml
```

Label format per image:

```text
class_id x_center y_center width height
```

Coordinates are normalized to image width and height.

Recommended first symbol classes are defined in `docs/datasets/symbol-taxonomy.md`.

The versioned factory configuration is `datasets/vision/generation.json`. Generate the standard synthetic baseline with:

```powershell
.\.venv\Scripts\python.exe tools\datasets\generate_vision_dataset.py `
  --config datasets\vision\generation.json `
  --output .run\vision-dataset `
  --clean
```

The standard baseline contains 200 isolated CAD source groups split `140/30/30`, 800 full-image renders, 8,376 tiles, 1,600 target-free negative images, and 12,552 labeled boxes. Generated DXF sources, images and labels remain under the ignored `.run/vision-dataset/` directory. Git stores the versioned configuration, generator, tests, manifest schema, documentation and a small reviewed preview subset.

Counting has two explicit levels:

- `uniqueCadTargetsByClass` counts distinct targets owned by deterministic CAD geometry: 1,200 welding symbols, 1,200 section markers, 200 title blocks and 200 revision blocks.
- `renderedObservationsByClass` counts YOLO training observations after deterministic render variants and tiling: 6,152 welding symbols, 4,800 section markers, 800 title blocks and 800 revision blocks.

The 800 minimum applies to rendered observations, not 800 independent real-world drawings. Synthetic validation proves the data-generation, annotation, grouping and training-input contracts; it must not be presented as shipyard accuracy or real-world model confidence.

Run `tools/datasets/validate_vision_dataset.py` before training or publishing data:

```powershell
.\.venv\Scripts\python.exe tools\datasets\validate_vision_dataset.py `
  --root .run\vision-dataset `
  --require-samples `
  --minimum-observations-per-class 800
```

The validator checks class ID stability, split directories, image/label pairing, normalized boxes, manifest provenance, explicit license, public-release approval, image and source DXF hashes, class counts, negative counts and source-group isolation. Full-image observations carry title/revision regions; tile observations carry small welding/section symbols. Empty tile label files are intentional negatives.

### Positive Boost Dataset

`datasets/vision/positive_boost_generation.json` defines a smaller reproducible synthetic boost set for Phase 1 YOLO iteration. It reuses the same reviewed generator and taxonomy as the standard baseline, but reduces the source count to 30 groups and raises near-term emphasis on `welding_symbol` and `section_marker` so quick retraining smoke tests can exercise positive symbol learning without regenerating the full baseline.

Generate and validate it with:

```powershell
.\deploy\run-vision-positive-boost-smoke.ps1
```

The current smoke output under `.run/vision-positive-boost/` contains 30 source groups split `22/4/4`, 1,372 images, 1,880 labeled boxes and 240 target-free negative images. The current rendered observations are:

- `welding_symbol`: 920
- `section_marker`: 720
- `title_block`: 120
- `revision_block`: 120

This dataset is a synthetic positive-sample accelerator for small retraining and regression checks. It proves the generation, annotation, split-isolation and validation contracts for additional positive examples; it does not prove real shipyard drawing accuracy, public-domain generalization, or final model quality.

### Frozen Public Vision Test

`datasets/vision/public_test_manifest.json` freezes an independent public engineering-drawing test set without vendoring third-party CAD files. Version `0.1.0` contains 24 reviewed Oxcart DXF drawings pinned to commit `8b985484d738cbd412e027a4a9271681ee155cae`. Each manifest entry records the immutable download URL, source page, source path, SHA-256, file size, GPL-3.0-only license, annotation method and generated runtime paths.

The source DXF files use an explicit `ISO_TITLEBLOCK` block. `tools/datasets/build_public_vision_test.py` downloads each pinned file into the ignored `.run/public-vision-test/` directory, verifies its SHA-256, renders it through the CAD Worker renderer, maps the reviewed CAD block extent into raster coordinates and writes one YOLO `title_block` label. The checked-in manifest uses `redistribution: manifest-only`; source DXF files, rendered images and generated labels are not committed.

Build and validate the frozen set with:

```powershell
.\.venv\Scripts\python.exe tools\datasets\validate_public_vision_test.py
.\.venv\Scripts\python.exe tools\datasets\build_public_vision_test.py
.\.venv\Scripts\python.exe tools\datasets\validate_public_vision_test.py --require-files
.\.venv\Scripts\python.exe tools\datasets\validate_vision_dataset.py `
  --root .run\public-vision-test `
  --require-samples
```

The validator enforces a final size of 20-30 samples, immutable revisions, unique hashes, reviewed annotations, explicit licenses, repository-safe paths and no source-group overlap with the synthetic dataset. The current frozen result is 24 images, 24 labels, 24 title-block boxes and 24 independent source groups.

This public test is independent of the synthetic generator, but it is not yet a ship-domain benchmark:

- all 24 drawings come from one open engineering repository;
- only `title_block` has reviewed ground truth;
- `welding_symbol`, `section_marker` and `revision_block` must be reported as `not_measured`;
- no result from this set may be described as shipyard, classification-society or general CAD accuracy.

Run domain-separated evaluation with:

```powershell
.\.venv\Scripts\python.exe tools\vision\evaluate_vision_baseline.py `
  --model .run\vision-training\<run>\shipcad-yolov8n-phase1\weights\best.pt `
  --synthetic .run\vision-dataset `
  --public .run\public-vision-test `
  --output .run\vision-evaluation
```

The evaluator writes separate synthetic validation, synthetic test and public test metrics. It preserves absent classes as `not_measured`, creates per-class precision-recall plots, confusion matrices, fixed-threshold failure galleries and dual-path latency reports. Passing synthetic metrics must never be merged with the public test into one headline score.

The current backend can ingest model outputs as `YOLO_SYMBOL` evidence through `POST /api/versions/{versionId}/vision-detect` for manual diagnostic images, `POST /api/versions/{versionId}/vision-detect-rendered` for direct rendered-image detection, and `POST /api/review-tasks` with `autoVision=true` for task-orchestrated detection. `YOLO_TITLE_BLOCK_CAD_MISSING` can consume this evidence when it is already stored. The deterministic multimodal E2E script covers the task-orchestrated rendered-image API and rule chain with mock detections; real model accuracy still requires a separate labeled vision dataset. Do not store private ship drawings, private labels, or model weights in the repository.

## Complex Review Scenario Dataset

`datasets/scenarios/expected.json` references four self-created parser fixtures and promotes them into full live review regressions. Three clean scenarios guard against false positives. The multi-defect bulkhead scenario requires exactly five independently located findings. Each scenario uses exact rule-code and issue-count matching; `allowUnexpectedRuleCodes` remains `false`.

Run against an existing backend and CAD Worker:

```powershell
.\deploy\run-complex-review-e2e.ps1
```

The scenario layer is separate from the isolated rule golden dataset:

- rule golden cases prove one deterministic rule at a time and maintain positive/negative coverage;
- complex scenarios detect interaction defects and false positives on denser ship-oriented drawings;
- external DXF/DWG candidates remain compatibility inputs without compliance labels.

The complex fixture generator creates only layers used by each scenario. Business layers must use the current controlled prefixes; DXF system layers `0` and `Defpoints` are the only permitted empty layers in the clean scenario baseline.

## OCR Dataset

OCR evidence currently uses rendered PNG/JPG images and stores recognized text as `OCR_TEXT` evidence through `POST /api/versions/{versionId}/ocr-recognize` for manual diagnostic images, `POST /api/versions/{versionId}/ocr-recognize-rendered` for direct rendered-image OCR, and `POST /api/review-tasks` with `autoOcr=true` for task-orchestrated OCR. `OCR_PLACEHOLDER_TEXT` can consume this evidence when it is already stored. The deterministic multimodal E2E script covers the task-orchestrated rendered-image API and rule chain with mock OCR regions; real OCR accuracy still requires a separate OCR regression dataset.

Recommended future structure:

```text
datasets/
  ocr/
    images/
    expected.json
```

`expected.json` should describe image file, expected text snippets, optional bounding boxes, language, and confidence floor. Do not store private ship drawings or private labels in the repository.
