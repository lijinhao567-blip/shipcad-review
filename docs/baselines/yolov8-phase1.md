# YOLOv8 Phase 1 Baseline

Run date: 2026-06-13 UTC / 2026-06-14 Asia/Shanghai

This baseline records the first reproducible YOLOv8n symbol-detection run for the ShipCAD vision path. It is a measurement artifact, not a product accuracy claim. The synthetic split proves that the training/evaluation pipeline and generated labels are internally consistent. The public test split exposes the current domain gap.

## Inputs

| Item | Value |
|---|---|
| Baseline ID | `shipcad-yolov8n-phase1` |
| Base weights | `.tools/downloads/yolov8/yolov8n.pt` |
| Base weights SHA-256 | `f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36` |
| Training config SHA-256 | `0fab40452be154dd961b36c4c00e021caa73765fbb93d8c0fbbfb7ea50968c33` |
| Synthetic dataset version | `0.2.0` |
| Synthetic manifest SHA-256 | `a2a4ce43c3417f53f00d588f83a6b08dc079cc5e87672de3057b908d2c0372de` |
| Public test manifest SHA-256 | `387ddbcd3b5cb13196f81b29206867de1fb5bc08280d8b7b5a550deb27ba5988` |
| Selected checkpoint | `models/shipcad-yolov8n-phase1.pt` |
| Selected checkpoint SHA-256 | `c75db9d387286f23cc17f8e3d9c8ec5f5dba5cf5114e57bd8d981ad6e8ac4bba` |

The public test set contains 24 frozen, reviewed, manifest-only CAD samples from one public engineering repository. In the current set only `title_block` is annotated; `welding_symbol`, `section_marker`, and `revision_block` are intentionally reported as `not_measured`.

## Environment

| Item | Value |
|---|---|
| Python | `3.13.3` |
| Platform | `Windows-11-10.0.26200-SP0` |
| PyTorch | `2.11.0+cu128` |
| CUDA | `12.8` |
| Ultralytics | `8.4.61` |
| GPU | `NVIDIA GeForce RTX 4050 Laptop GPU` |
| GPU memory | `6140 MiB` |

The standard run used effective batch size `8` and stopped at epoch `77` after early stopping. The local workspace `.venv` was not usable during this run because the referenced Anaconda Python installation could not import `encodings`; the run used system Python 3.13.3 with the workspace site-packages path. Rebuild the local virtual environment before using this as a long-term reproducibility environment.

## Synthetic Validation Metrics

| Class | Status | Precision | Recall | mAP50 | mAP50-95 | FP | FN |
|---|---|---:|---:|---:|---:|---:|---:|
| `welding_symbol` | measured | 0.9936 | 0.9916 | 0.9950 | 0.9950 | 277 | 1 |
| `section_marker` | measured | 0.9995 | 1.0000 | 0.9950 | 0.9950 | 171 | 0 |
| `title_block` | measured | 1.0000 | 1.0000 | 0.9950 | 0.9950 | 0 | 0 |
| `revision_block` | measured | 1.0000 | 1.0000 | 0.9950 | 0.9950 | 0 | 0 |

## Synthetic Test Metrics

| Class | Status | Precision | Recall | mAP50 | mAP50-95 | FP | FN |
|---|---|---:|---:|---:|---:|---:|---:|
| `welding_symbol` | measured | 0.9911 | 1.0000 | 0.9949 | 0.9949 | 344 | 0 |
| `section_marker` | measured | 0.9995 | 1.0000 | 0.9950 | 0.9950 | 150 | 0 |
| `title_block` | measured | 1.0000 | 1.0000 | 0.9950 | 0.9950 | 0 | 0 |
| `revision_block` | measured | 1.0000 | 1.0000 | 0.9950 | 0.9950 | 0 | 0 |

## Public Test Metrics

| Class | Status | Precision | Recall | mAP50 | mAP50-95 | FP | FN |
|---|---|---:|---:|---:|---:|---:|---:|
| `welding_symbol` | not_measured | n/a | n/a | n/a | n/a | 0 | 0 |
| `section_marker` | not_measured | n/a | n/a | n/a | n/a | 0 | 0 |
| `title_block` | measured | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1 | 24 |
| `revision_block` | not_measured | n/a | n/a | n/a | n/a | 0 | 0 |

## Latency

Latency was measured through `vision_worker.app.inference.run_dual_path_inference`, so the evaluation uses the same dual-path full-image plus tiled inference implementation as the Vision Worker.

| Domain | Images | Full-image detections | Tiled detections | Median ms | p95 ms |
|---|---:|---:|---:|---:|---:|
| synthetic-val | 20 | 8 | 78 | 39.099 | 311.099 |
| synthetic-test | 20 | 8 | 87 | 36.797 | 298.900 |
| public-test | 20 | 1 | 0 | 99.421 | 119.559 |

## Artifacts

Generated artifacts are intentionally under `.run/` and are not committed.

| Domain | Confusion matrix | PR curves |
|---|---|---|
| synthetic-val | [matrix](../../.run/vision-training/phase1-evaluation/synthetic-val/confusion_matrix.png) | [welding](../../.run/vision-training/phase1-evaluation/synthetic-val/pr_curves/welding_symbol.png), [section](../../.run/vision-training/phase1-evaluation/synthetic-val/pr_curves/section_marker.png), [title](../../.run/vision-training/phase1-evaluation/synthetic-val/pr_curves/title_block.png), [revision](../../.run/vision-training/phase1-evaluation/synthetic-val/pr_curves/revision_block.png) |
| synthetic-test | [matrix](../../.run/vision-training/phase1-evaluation/synthetic-test/confusion_matrix.png) | [welding](../../.run/vision-training/phase1-evaluation/synthetic-test/pr_curves/welding_symbol.png), [section](../../.run/vision-training/phase1-evaluation/synthetic-test/pr_curves/section_marker.png), [title](../../.run/vision-training/phase1-evaluation/synthetic-test/pr_curves/title_block.png), [revision](../../.run/vision-training/phase1-evaluation/synthetic-test/pr_curves/revision_block.png) |
| public-test | [matrix](../../.run/vision-training/phase1-evaluation/public-test/confusion_matrix.png) | [welding](../../.run/vision-training/phase1-evaluation/public-test/pr_curves/welding_symbol.png), [section](../../.run/vision-training/phase1-evaluation/public-test/pr_curves/section_marker.png), [title](../../.run/vision-training/phase1-evaluation/public-test/pr_curves/title_block.png), [revision](../../.run/vision-training/phase1-evaluation/public-test/pr_curves/revision_block.png) |

Representative galleries:

- Synthetic false positives: [welding_symbol](../../.run/vision-training/phase1-evaluation/synthetic-test/false_positives/welding_symbol/), [section_marker](../../.run/vision-training/phase1-evaluation/synthetic-test/false_positives/section_marker/).
- Synthetic false negative: [welding_symbol](../../.run/vision-training/phase1-evaluation/synthetic-val/false_negatives/welding_symbol/).
- Public false positives and false negatives: [title_block FP](../../.run/vision-training/phase1-evaluation/public-test/false_positives/title_block/), [title_block FN](../../.run/vision-training/phase1-evaluation/public-test/false_negatives/title_block/).

## Domain Gap

The model fits the synthetic distribution extremely well, but it currently fails on the public frozen set. This means the Phase 1 detector is useful for verifying the vision architecture, data contracts, checkpoint provenance, evaluation reporting, and Worker integration, but it is not yet a reliable detector for unseen CAD drawings.

The gap is expected because the synthetic generator uses controlled symbol styles and rendering conventions, while the public test set comes from real CAD layouts with different scale, title-block geometry, and drafting conventions. The next improvement should focus on richer synthetic variation, more reviewed public samples, and targeted title-block augmentation before expanding to welding and section symbols from externally licensed data.

## Known Limitations

- The public set is small, single-source, and not shipyard-wide evidence.
- The public set is not a ship-classification compliance benchmark.
- Only `title_block` is measured on the public set; other classes remain `not_measured`.
- The current checkpoint should not be presented as a deliverable model accuracy claim.
- No acceptance threshold is invented from this run. Future thresholds require a broader reviewed evaluation set.
- The public-test score of zero is a valid baseline finding, not a hidden failure to omit.
