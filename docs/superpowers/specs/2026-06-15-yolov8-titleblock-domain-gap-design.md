# YOLOv8 Title Block Domain Gap Reduction Design

## Goal

Improve the Phase 1 `title_block` detector on unseen engineering drawings while preserving reproducibility, source isolation and honest evaluation.

This work also makes the local Python and CUDA environment reproducible so that training results do not depend on an accidentally broken or CPU-only workstation setup.

The result is an improved engineering baseline. It is not evidence of shipyard-wide accuracy, classification-society compliance or production readiness.

## Current Evidence

The Phase 1 synthetic dataset contains 800 title blocks with one fixed geometry:

- normalized center: approximately `(0.8282, 0.7927)`;
- normalized width and height: approximately `(0.2306, 0.1123)`;
- area: approximately `0.0259`;
- aspect ratio: approximately `2.05`.

The inspected Oxcart public drawings contain 24 title blocks with substantially broader geometry:

- center X range: `0.5010` to `0.8785`;
- center Y range: `0.7918` to `0.8857`;
- width range: `0.1370` to `0.5510`;
- height range: `0.0477` to `0.1918`;
- median area: approximately `0.0529`;
- median aspect ratio: approximately `2.87`.

The sampled public drawings also have roughly three to four times the line density of the synthetic drawings. Their title blocks use more varied internal grids and are frequently adjacent to parts lists or other tables.

The current public evaluation produced zero precision, recall and mAP for `title_block`, with one false positive and 24 false negatives. The false positive was a parts-list table. This indicates a data-domain and hard-negative problem rather than a filename lookup or inference wiring problem.

The local environment investigation also found:

- the previous virtual environment referenced a deleted Anaconda installation;
- the system drive had no free space for `ensurepip`;
- the default package mirror supplied CPU-only PyTorch;
- a repaired Python 3.13 environment with official CUDA 12.8 PyTorch wheels successfully detected the NVIDIA RTX 4050 Laptop GPU.

## Confirmed Decisions

- Keep the existing four-class taxonomy:
  - `0 welding_symbol`
  - `1 section_marker`
  - `2 title_block`
  - `3 revision_block`
- Improve the dataset before introducing a new model architecture.
- Train from the same official YOLOv8n base weights with the same seed and equivalent training settings where possible.
- Never add Oxcart images or labels to the training set.
- Reclassify Oxcart v0.1 as a public diagnostic/development set because its failures have already been inspected and will inform the next dataset revision.
- Build a new independent public holdout from different repositories and evaluate it only after the dataset, training configuration and checkpoint are frozen.
- Add deterministic title-block variation and table-shaped hard negatives to the synthetic factory.
- Keep generated datasets, downloaded source drawings and model weights outside Git.
- Do not invent a target metric. Report the measured result, uncertainty and known limitations.

## Environment Reproducibility

Add a PowerShell setup entry point under `deploy/` that can recreate the project virtual environment without hard-coding the current user's absolute path.

The setup must:

- use Python 3.13 by default to match the current CI workflow;
- create temporary and cache directories under the project drive, such as `.run/python-temp` and `.tools/pip-cache`;
- install the CAD Worker, Vision Worker and OCR requirement files;
- support an explicit NVIDIA CUDA profile using official PyTorch wheels;
- pin the validated local CUDA packages:
  - `torch==2.11.0+cu128`;
  - `torchvision==0.26.0+cu128`;
- use the official PyTorch CUDA 12.8 package index for those wheels;
- run `pip check`, dependency pin validation and import checks;
- print the Python, PyTorch, CUDA and GPU versions;
- fail clearly when CUDA was requested but is unavailable;
- avoid silently falling back from CUDA training to CPU.

The normal requirement files remain platform-neutral so CPU-based CI stays supported. CUDA package selection belongs to the explicit workstation setup profile, not the portable application dependency contract.

## Synthetic Dataset Revision 0.3

### Title Block Profiles

Replace the single fixed title-block geometry with deterministic layout profiles:

- compact;
- standard;
- wide;
- full-width.

Profiles vary:

- frame-relative width and height;
- right or lower-frame alignment;
- vertical placement;
- row and column count;
- merged cells;
- internal grid density;
- label and value placement;
- text size and line weight;
- optional small logo or approval-mark regions.

The variation must reflect generic engineering drawing conventions. It must not copy individual Oxcart title blocks or reproduce the future holdout drawings.

### Drawing Density

Increase background complexity with deterministic structural views, dimensions, leaders, section lines, annotations and secondary tables. The generator must preserve valid CAD geometry and labels rather than applying transformations that destroy their meaning.

Raster augmentation may include restrained:

- line contrast and line-width variation;
- brightness variation;
- downsampling and antialiasing differences;
- light blur, sharpening or noise.

Rotations, flips or aggressive crops that create implausible engineering sheets are excluded.

### Hard Negatives

Add non-target table structures that resemble title blocks:

- parts lists and bills of materials;
- generic schedules;
- material and quantity tables;
- nested bordered notes;
- approval tables outside the title-block region.

Only the actual title block receives class `2`. A non-target table must never be added to the title-block labels merely because it is rectangular or grid-shaped.

An actual revision history remains a class `3 revision_block` target under the existing taxonomy. Only tables that are neither title blocks nor revision blocks are hard negatives.

Each generated source records its title-block profile and hard-negative profile in the manifest.

## Dataset Validation

Tests must be written before generator changes and cover:

- identical output for identical seed and configuration;
- valid normalized label bounds;
- multiple title-block width, height, position and aspect-ratio bins;
- nonzero title-block geometry variance;
- presence of every required title-block profile;
- presence of table-shaped hard negatives;
- absence of target labels on hard-negative-only regions;
- source-group isolation across train, validation and synthetic test splits;
- expected profile and hard-negative metadata in the manifest.

The dataset validator must reject:

- missing profile identifiers;
- fixed or near-zero geometry variance;
- labels outside image bounds;
- insufficient hard-negative coverage;
- source overlap between splits;
- malformed or incomplete provenance.

Distribution gates should use broad engineering ranges. They must not encode exact Oxcart quantiles, which would turn the diagnostic set into an indirect training target.

## Public Dataset Governance

### Diagnostic Set

Oxcart v0.1 is renamed semantically to `public-diagnostic`. Its existing immutable source records remain intact. It can be used for failure analysis and iteration reporting, but not for:

- training;
- checkpoint selection;
- early stopping;
- hyperparameter selection;
- final claims of unseen-source generalization.

### Independent Holdout

Create a new public holdout from at least two repositories that are independent of Oxcart and the synthetic generator. The target is 20 to 30 reviewed drawings when legally and practically available. A smaller pilot is acceptable only if its limitation is stated explicitly.

Initial GPL-3.0 candidate repositories are:

- [cagelab/CageLab-Kiosk](https://github.com/cagelab/CageLab-Kiosk);
- [hgrobotics/pinto-robot](https://github.com/hgrobotics/pinto-robot);
- [svenpetersen1965/C64-PSU-Global](https://github.com/svenpetersen1965/C64-PSU-Global).

Candidate status is not final approval. Before inclusion, every source must record:

- repository and immutable commit URL;
- original file path;
- SHA-256 digest;
- SPDX license identifier and license URL at the pinned commit;
- download and conversion method;
- reviewed annotation provenance;
- source-group identifier.

Sources with ambiguous or incompatible licensing are rejected. The holdout must not be used to choose a checkpoint or revise the v0.3 training configuration.

After the frozen v0.3 model is evaluated and holdout errors are inspected, that holdout becomes diagnostic evidence for later revisions. A future release that tunes against those errors needs a newly isolated holdout.

## Training And Evaluation

Train the revised dataset from the same official YOLOv8n base checkpoint used by Phase 1. Preserve the existing seed and equivalent batch, image-size, patience and epoch settings unless a hardware constraint is documented.

Checkpoint selection uses synthetic validation data only.

Evaluate and report four domains separately:

1. synthetic validation;
2. synthetic test;
3. Oxcart public diagnostic;
4. new independent public holdout.

Reports must:

- show every class, including `not_measured` where a class is absent;
- include precision, recall, mAP50 and mAP50-95;
- include false-positive and false-negative galleries;
- record full-image and tiled inference latency;
- compare Phase 1 and the revised baseline with matching settings;
- identify source count, drawing count and annotation count per domain;
- avoid aggregating synthetic and public metrics into one flattering number.

The new model does not replace the current default solely because synthetic metrics improve. Promotion requires a recorded decision after independent-holdout evaluation. A zero public holdout result or a material synthetic regression blocks promotion until investigated.

## Data Flow

```text
reviewed generation configuration
  -> deterministic DXF source
  -> rendering and geometry-derived labels
  -> dataset validation and grouped split
  -> YOLOv8n training from official base weights
  -> synthetic-only checkpoint selection
  -> Oxcart diagnostic evaluation
  -> frozen independent holdout evaluation
  -> comparison report and promotion decision
```

No public diagnostic or holdout artifact flows back into the v0.3 training inputs.

## Error Handling

The pipeline must fail explicitly when:

- a requested CUDA device is unavailable;
- a generated sample lacks required profile metadata;
- a label is invalid or outside image bounds;
- a hard-negative region is accidentally labeled as a title block;
- train, validation or test source groups overlap;
- a public source lacks immutable provenance or a verified license;
- the holdout shares a source group with development data;
- a training or evaluation artifact is incomplete.

There is no silent CPU fallback for the standard GPU training command and no substitution of a diagnostic set for a missing independent holdout.

## Scope

Included:

- reproducible Python/CUDA workstation setup;
- deterministic title-block profile generation;
- drawing-density improvements;
- table-shaped hard negatives;
- manifest and validator changes;
- public diagnostic/holdout governance;
- retraining, evaluation and comparison documentation.

Excluded:

- changing the four-class taxonomy;
- replacing YOLOv8 with a new detector architecture;
- OCR, knowledge-graph or rule-engine feature work;
- training on Oxcart or holdout images;
- claims based on private shipyard data;
- production approval without domain-expert review.

## Acceptance Criteria

- A documented setup command recreates `.venv` and verifies the requested CUDA device.
- Dataset v0.3 generation is deterministic and records profile provenance.
- Title-block geometry passes diversity gates instead of remaining fixed.
- Required table-shaped hard negatives are generated and are not mislabeled.
- Oxcart is reported only as a public diagnostic set.
- An independent holdout is built from at least two verified repositories, or a smaller pilot is explicitly marked as insufficient for strong claims.
- Training starts from the same official YOLOv8n base weights and uses synthetic validation for checkpoint selection.
- Synthetic, diagnostic and holdout metrics are reported separately with failure galleries.
- Relevant unit, integration and dataset-validation tests pass.
- Generated datasets, downloaded public artifacts and model weights remain ignored by Git.
- Remaining data limitations and model risks are stated without overstating confidence.
