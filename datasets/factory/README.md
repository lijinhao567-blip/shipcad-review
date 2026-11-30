# Dataset Factory

`datasets/factory/scenarios/*.json` contains reviewed source inputs for the
AI-assisted parametric CAD sample factory. A scenario describes the controlled
geometry, versions, revision records, injected changes, and expected review
outcomes before any DXF is generated.

AI tools may propose candidate scenarios, layout ideas, naming variants, or
defect combinations, but AI output is not a trusted outcome source. Every
trusted `expectedOutcomes` entry must be derived from controlled defects by the
validation code, such as `derived_rule_codes`, and reviewed before entering the
repository.

The factory will generate DXF files deterministically from accepted scenarios.
Generated samples are AGPL-compatible project artifacts used to prove regression
behavior for parsing, preview, rule review, and version comparison. They do not
prove compliance with any ship classification society rule or replace real
authorized ship CAD drawings.

Current trusted flow:

```text
reviewed scenario JSON
  -> schema and semantic validation
  -> deterministic ezdxf generation
  -> manifest hash and parser expectations
  -> dxf-viewer parser compatibility
  -> live V1/V2 review E2E
```

Run:

```powershell
.\.venv\Scripts\python.exe tools\datasets\generate_dataset_factory.py
.\.venv\Scripts\python.exe tools\datasets\validate_dataset_factory.py
node tools\checks\check_dxf_viewer_dataset.mjs datasets\factory\manifest.json
.\deploy\run-dataset-factory-e2e.ps1
```

The first scenario, `bulkhead_revision_pair_001`, generates two versions of the
same drawing. V1 is expected to be clean. V2 introduces material CAD geometry
without a matching current-version revision record and is expected to produce
exactly `REVISION_RECORD_CHANGE_REQUIRED`. The system must derive that from CAD
entities, previous-version context, and deterministic rule execution; file names
are only test locators.

Intermediate AI responses, rejected candidates, exploratory prompts, temporary
downloads, and private experiments must stay outside Git under
`.run/dataset-factory/`.
