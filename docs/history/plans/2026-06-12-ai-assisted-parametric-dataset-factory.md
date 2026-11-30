# AI-Assisted Parametric CAD Dataset Factory Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a reproducible dataset factory that generates a watertight-bulkhead V1/V2 DXF pair from a validated scenario specification and proves that a material CAD change without a matching revision record is detected through the live review workflow.

**Architecture:** A JSON Schema and semantic validator define trusted scenario inputs. A deterministic `ezdxf` generator produces DXF files and machine-readable manifests; AI may later propose candidate JSON, but cannot create trusted labels. The backend resolves the previous successfully parsed version of the same drawing, passes an explicit previous-version context into the rule engine, and evaluates a new revision-record rule without relying on file names.

**Tech Stack:** Python 3.13, `jsonschema` 4.26.0, `ezdxf` 1.4.4, pytest, Spring Boot 3, Java 17, Easy Rules, H2/DM8-compatible JPA, Vue-compatible REST APIs, PowerShell acceptance scripts.

---

## File Structure

Create:

- `datasets/factory/schemas/scenario.schema.json`: JSON Schema Draft 2020-12 contract for generated scenarios.
- `datasets/factory/scenarios/bulkhead_revision_pair_001.json`: first reproducible V1/V2 scenario.
- `datasets/factory/manifest.json`: generated-file hashes, parser expectations, version expectations, and expected rule outcomes.
- `datasets/factory/README.md`: trust boundaries, generation commands, and metric interpretation.
- `tools/dataset_factory/__init__.py`: package marker.
- `tools/dataset_factory/validation.py`: schema and semantic validation.
- `tools/dataset_factory/bulkhead.py`: deterministic bulkhead DXF generation.
- `tools/dataset_factory/manifest.py`: provenance, hash, and expectation assembly.
- `tools/generate_dataset_factory.py`: generation CLI.
- `tools/validate_dataset_factory.py`: static parser/render/hash validation CLI.
- `tools/run_dataset_factory_e2e.py`: live two-version product-flow validation.
- `tools/tests/test_dataset_factory_validation.py`: schema and semantic validation tests.
- `tools/tests/test_dataset_factory_generation.py`: deterministic generation and defect tests.
- `tools/tests/test_run_dataset_factory_e2e.py`: E2E helper contract tests.
- `backend-spring/src/main/java/com/shipcad/review/service/PreviousVersionReviewContext.java`: internal previous-version data contract.
- `backend-spring/src/main/java/com/shipcad/review/service/PreviousVersionReviewContextService.java`: previous successful version resolver.
- `backend-spring/src/test/java/com/shipcad/review/service/PreviousVersionReviewContextServiceTest.java`: resolver unit tests.
- `deploy/run-dataset-factory-e2e.ps1`: health check and two-version E2E wrapper.

Modify:

- `cad_worker/requirements.txt`: pin `jsonschema==4.26.0`.
- `THIRD_PARTY_LICENSES.md`: record `jsonschema` and MIT licensing.
- `tools/generate_complex_dxf_dataset.py`: preserve factory-owned parser manifest entries when regenerating legacy cases.
- `tools/check_complex_dxf_dataset.py`: accept both legacy and factory generator provenance.
- `tools/check_rule_golden_coverage.py`: combine isolated golden cases with factory version outcomes.
- `tools/tests/test_check_rule_golden_coverage.py`: version-outcome coverage tests.
- `backend-spring/src/main/java/com/shipcad/review/config/DataInitializer.java`: seed revision-record rule and knowledge clause.
- `backend-spring/src/main/java/com/shipcad/review/service/ReviewPlatformService.java`: resolve and pass previous-version context.
- `backend-spring/src/main/java/com/shipcad/review/service/RuleEngine.java`: evaluate revision-record completeness.
- `backend-spring/src/test/java/com/shipcad/review/service/ReviewPlatformServiceTest.java`: constructor and context forwarding.
- `backend-spring/src/test/java/com/shipcad/review/service/RuleEngineTest.java`: new rule behavior.
- `.github/workflows/ci.yml`: static factory validation and live E2E.
- `deploy/run-mvp-acceptance.ps1`: include factory two-version E2E.
- `docs/datasets/specification.md`: describe factory structure and trust levels.
- `docs/quality/verification.md`: add factory and revision-pair acceptance requirements.
- `docs/architecture/overview.md`: document previous-version rule context.

Generated:

- `datasets/parser/cases/factory_bulkhead_revision_v1.dxf`
- `datasets/parser/cases/factory_bulkhead_revision_v2.dxf`

## Task 1: Add JSON Schema Validation Foundation

**Files:**

- Modify: `cad_worker/requirements.txt`
- Modify: `THIRD_PARTY_LICENSES.md`
- Create: `datasets/factory/schemas/scenario.schema.json`
- Create: `tools/dataset_factory/__init__.py`
- Create: `tools/dataset_factory/validation.py`
- Create: `tools/tests/test_dataset_factory_validation.py`

- [ ] **Step 1: Write failing schema validation tests**

Create tests that prove a valid two-version scenario is accepted and malformed input is rejected with a stable field path:

```python
from pathlib import Path

import pytest

from tools.dataset_factory.validation import ScenarioValidationError, load_and_validate_scenario


def test_accepts_minimal_revision_pair(tmp_path: Path) -> None:
    scenario = tmp_path / "scenario.json"
    scenario.write_text(
        """
        {
          "schemaVersion": "1.0",
          "scenarioId": "bulkhead_revision_pair_test",
          "seed": 20260612,
          "domainTemplate": "bulkhead_penetration_plan",
          "license": "AGPL-3.0-only",
          "generationMode": "deterministic",
          "drawing": {"drawingNo": "BH-REV-TEST", "units": "mm"},
          "geometry": {"width": 360, "height": 180, "frameSpacing": 30},
          "versions": [
            {"versionNo": "V1", "revisionRecords": [{"revision": "V1", "description": "Initial issue"}], "changes": []},
            {"versionNo": "V2", "revisionRecords": [{"revision": "V1", "description": "Initial issue"}],
             "changes": [{"type": "add_penetration", "center": [260, 95], "radius": 8, "reinforcementRadius": 12}]}
          ],
          "expectedOutcomes": [
            {"versionNo": "V1", "expectedRuleCodes": [], "expectedIssueCount": 0},
            {"versionNo": "V2", "expectedRuleCodes": ["REVISION_RECORD_CHANGE_REQUIRED"], "expectedIssueCount": 1}
          ]
        }
        """,
        encoding="utf-8",
    )

    result = load_and_validate_scenario(scenario)

    assert result["scenarioId"] == "bulkhead_revision_pair_test"


def test_rejects_scenario_without_two_versions(tmp_path: Path) -> None:
    scenario = tmp_path / "invalid.json"
    scenario.write_text('{"schemaVersion":"1.0","versions":[]}', encoding="utf-8")

    with pytest.raises(ScenarioValidationError, match=r"versions"):
        load_and_validate_scenario(scenario)
```

- [ ] **Step 2: Run the focused tests and confirm failure**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_dataset_factory_validation.py -q
```

Expected: collection fails because `tools.dataset_factory.validation` does not exist.

- [ ] **Step 3: Add the pinned validator dependency and license record**

Append to `cad_worker/requirements.txt`:

```text
jsonschema==4.26.0
```

Add to `THIRD_PARTY_LICENSES.md`:

```markdown
| jsonschema | 4.26.0 | MIT | JSON Schema Draft 2020-12 validation for dataset-factory scenario inputs | https://pypi.org/project/jsonschema/4.26.0/ |
```

Install the pinned dependency:

```powershell
.\.venv\Scripts\python.exe -m pip install jsonschema==4.26.0
```

- [ ] **Step 4: Add the Draft 2020-12 schema**

Create `datasets/factory/schemas/scenario.schema.json` with:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://shipcad.local/schemas/dataset-factory-scenario-1.0.json",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "scenarioId",
    "seed",
    "domainTemplate",
    "license",
    "generationMode",
    "drawing",
    "geometry",
    "versions",
    "expectedOutcomes"
  ],
  "properties": {
    "schemaVersion": {"const": "1.0"},
    "scenarioId": {"type": "string", "pattern": "^[a-z0-9_]+$"},
    "seed": {"type": "integer", "minimum": 0},
    "domainTemplate": {"const": "bulkhead_penetration_plan"},
    "license": {"const": "AGPL-3.0-only"},
    "generationMode": {"enum": ["deterministic", "ai-assisted-candidate"]},
    "drawing": {
      "type": "object",
      "additionalProperties": false,
      "required": ["drawingNo", "units"],
      "properties": {
        "drawingNo": {"type": "string", "pattern": "^[A-Z0-9]+(?:-[A-Z0-9]+)+$"},
        "units": {"const": "mm"}
      }
    },
    "geometry": {
      "type": "object",
      "additionalProperties": false,
      "required": ["width", "height", "frameSpacing"],
      "properties": {
        "width": {"type": "number", "minimum": 240, "maximum": 1200},
        "height": {"type": "number", "minimum": 120, "maximum": 600},
        "frameSpacing": {"type": "number", "minimum": 15, "maximum": 100}
      }
    },
    "versions": {
      "type": "array",
      "minItems": 2,
      "maxItems": 3,
      "items": {"$ref": "#/$defs/version"}
    },
    "expectedOutcomes": {
      "type": "array",
      "minItems": 2,
      "items": {"$ref": "#/$defs/outcome"}
    }
  },
  "$defs": {
    "revisionRecord": {
      "type": "object",
      "additionalProperties": false,
      "required": ["revision", "description"],
      "properties": {
        "revision": {"type": "string", "pattern": "^(V[0-9]+|R[0-9]+|[A-Z])$"},
        "description": {"type": "string", "minLength": 3, "maxLength": 120}
      }
    },
    "change": {
      "type": "object",
      "additionalProperties": false,
      "required": ["type", "center", "radius", "reinforcementRadius"],
      "properties": {
        "type": {"const": "add_penetration"},
        "center": {
          "type": "array",
          "prefixItems": [{"type": "number"}, {"type": "number"}],
          "minItems": 2,
          "maxItems": 2
        },
        "radius": {"type": "number", "exclusiveMinimum": 0},
        "reinforcementRadius": {"type": "number", "exclusiveMinimum": 0}
      }
    },
    "version": {
      "type": "object",
      "additionalProperties": false,
      "required": ["versionNo", "revisionRecords", "changes"],
      "properties": {
        "versionNo": {"type": "string", "pattern": "^(V[0-9]+|R[0-9]+|[A-Z])$"},
        "revisionRecords": {"type": "array", "items": {"$ref": "#/$defs/revisionRecord"}},
        "changes": {"type": "array", "items": {"$ref": "#/$defs/change"}}
      }
    },
    "outcome": {
      "type": "object",
      "additionalProperties": false,
      "required": ["versionNo", "expectedRuleCodes", "expectedIssueCount"],
      "properties": {
        "versionNo": {"type": "string"},
        "expectedRuleCodes": {"type": "array", "uniqueItems": true, "items": {"type": "string"}},
        "expectedIssueCount": {"type": "integer", "minimum": 0}
      }
    }
  }
}
```

- [ ] **Step 5: Implement stable schema errors**

Create `tools/dataset_factory/validation.py`:

```python
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA = ROOT / "datasets" / "factory" / "schemas" / "scenario.schema.json"


class ScenarioValidationError(ValueError):
    pass


def load_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ScenarioValidationError(f"{path}: root must be an object")
    return payload


def load_and_validate_scenario(path: Path, schema_path: Path = DEFAULT_SCHEMA) -> dict[str, Any]:
    payload = load_json(path)
    schema = load_json(schema_path)
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(payload), key=lambda item: list(item.absolute_path))
    if errors:
        error = errors[0]
        field = ".".join(str(part) for part in error.absolute_path) or "<root>"
        raise ScenarioValidationError(f"{path}: {field}: {error.message}")
    return payload
```

- [ ] **Step 6: Run tests and dependency pin checks**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_dataset_factory_validation.py -q
.\.venv\Scripts\python.exe tools\check_python_requirements.py
```

Expected: both commands pass.

- [ ] **Step 7: Commit**

```powershell
git add cad_worker/requirements.txt THIRD_PARTY_LICENSES.md datasets/factory/schemas/scenario.schema.json tools/dataset_factory tools/tests/test_dataset_factory_validation.py
git commit -m "feat: validate dataset factory scenarios"
```

## Task 2: Add Semantic Constraints and the First Scenario

**Files:**

- Modify: `tools/dataset_factory/validation.py`
- Modify: `tools/tests/test_dataset_factory_validation.py`
- Create: `datasets/factory/scenarios/bulkhead_revision_pair_001.json`
- Create: `datasets/factory/README.md`

- [ ] **Step 1: Write failing semantic validation tests**

Add tests for version ordering, expected-outcome alignment, geometry containment, and trusted-label derivation:

```python
import json


def valid_payload() -> dict:
    return {
        "schemaVersion": "1.0",
        "scenarioId": "bulkhead_revision_pair_test",
        "seed": 20260612,
        "domainTemplate": "bulkhead_penetration_plan",
        "license": "AGPL-3.0-only",
        "generationMode": "deterministic",
        "drawing": {"drawingNo": "BH-REV-TEST", "units": "mm"},
        "geometry": {"width": 360, "height": 180, "frameSpacing": 30},
        "versions": [
            {
                "versionNo": "V1",
                "revisionRecords": [{"revision": "V1", "description": "Initial issue"}],
                "changes": [],
            },
            {
                "versionNo": "V2",
                "revisionRecords": [{"revision": "V1", "description": "Initial issue"}],
                "changes": [
                    {
                        "type": "add_penetration",
                        "center": [260, 95],
                        "radius": 8,
                        "reinforcementRadius": 12,
                    }
                ],
            },
        ],
        "expectedOutcomes": [
            {"versionNo": "V1", "expectedRuleCodes": [], "expectedIssueCount": 0},
            {
                "versionNo": "V2",
                "expectedRuleCodes": ["REVISION_RECORD_CHANGE_REQUIRED"],
                "expectedIssueCount": 1,
            },
        ],
    }


def write_valid_scenario(tmp_path: Path) -> Path:
    scenario = tmp_path / "scenario.json"
    scenario.write_text(json.dumps(valid_payload()), encoding="utf-8")
    return scenario


def test_rejects_outcome_version_not_present(tmp_path: Path) -> None:
    scenario = write_valid_scenario(tmp_path)
    payload = json.loads(scenario.read_text(encoding="utf-8"))
    payload["expectedOutcomes"][1]["versionNo"] = "V9"
    scenario.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ScenarioValidationError, match="expectedOutcomes"):
        load_and_validate_scenario(scenario)


def test_rejects_ai_authored_expected_rule(tmp_path: Path) -> None:
    scenario = write_valid_scenario(tmp_path)
    payload = json.loads(scenario.read_text(encoding="utf-8"))
    payload["versions"][1]["revisionRecords"].append(
        {"revision": "V2", "description": "Added penetration P-05"}
    )
    scenario.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ScenarioValidationError, match="derived expectedRuleCodes"):
        load_and_validate_scenario(scenario)
```

- [ ] **Step 2: Run tests and confirm semantic failures are not detected**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_dataset_factory_validation.py -q
```

Expected: the new tests fail because only JSON Schema validation exists.

- [ ] **Step 3: Implement deterministic outcome derivation**

Add to `validation.py`:

```python
REVISION_RULE = "REVISION_RECORD_CHANGE_REQUIRED"


def derived_rule_codes(version: dict[str, Any]) -> list[str]:
    changes = version.get("changes") or []
    revisions = {
        str(record.get("revision") or "").strip().upper()
        for record in version.get("revisionRecords") or []
    }
    version_no = str(version.get("versionNo") or "").strip().upper()
    return [REVISION_RULE] if changes and version_no not in revisions else []


def validate_semantics(payload: dict[str, Any]) -> None:
    versions = payload["versions"]
    version_numbers = [version["versionNo"] for version in versions]
    if len(version_numbers) != len(set(version_numbers)):
        raise ScenarioValidationError("versions: versionNo values must be unique")

    outcomes = {item["versionNo"]: item for item in payload["expectedOutcomes"]}
    if set(outcomes) != set(version_numbers):
        raise ScenarioValidationError("expectedOutcomes: versionNo set must match versions")

    width = float(payload["geometry"]["width"])
    height = float(payload["geometry"]["height"])
    for version in versions:
        for change in version["changes"]:
            x, y = (float(value) for value in change["center"])
            reinforcement = float(change["reinforcementRadius"])
            if reinforcement <= float(change["radius"]):
                raise ScenarioValidationError(
                    f"versions.{version['versionNo']}: reinforcementRadius must exceed radius"
                )
            if not (reinforcement < x < width - reinforcement and reinforcement < y < height - reinforcement):
                raise ScenarioValidationError(
                    f"versions.{version['versionNo']}: change geometry must stay inside bulkhead bounds"
                )

        derived = derived_rule_codes(version)
        declared = sorted(str(code) for code in outcomes[version["versionNo"]]["expectedRuleCodes"])
        if declared != sorted(derived):
            raise ScenarioValidationError(
                f"expectedOutcomes.{version['versionNo']}: expectedRuleCodes must equal derived expectedRuleCodes {derived}"
            )
        if outcomes[version["versionNo"]]["expectedIssueCount"] != len(derived):
            raise ScenarioValidationError(
                f"expectedOutcomes.{version['versionNo']}: expectedIssueCount must equal {len(derived)}"
            )
```

Call `validate_semantics(payload)` after schema validation.

- [ ] **Step 4: Add the accepted scenario**

Create `datasets/factory/scenarios/bulkhead_revision_pair_001.json`:

```json
{
  "schemaVersion": "1.0",
  "scenarioId": "bulkhead_revision_pair_001",
  "seed": 20260612,
  "domainTemplate": "bulkhead_penetration_plan",
  "license": "AGPL-3.0-only",
  "generationMode": "deterministic",
  "drawing": {
    "drawingNo": "SYN-BH-REV-001",
    "units": "mm"
  },
  "geometry": {
    "width": 360,
    "height": 180,
    "frameSpacing": 30
  },
  "versions": [
    {
      "versionNo": "V1",
      "revisionRecords": [
        {"revision": "V1", "description": "Initial issue"}
      ],
      "changes": []
    },
    {
      "versionNo": "V2",
      "revisionRecords": [
        {"revision": "V1", "description": "Initial issue"}
      ],
      "changes": [
        {
          "type": "add_penetration",
          "center": [260, 95],
          "radius": 8,
          "reinforcementRadius": 12
        }
      ]
    }
  ],
  "expectedOutcomes": [
    {"versionNo": "V1", "expectedRuleCodes": [], "expectedIssueCount": 0},
    {
      "versionNo": "V2",
      "expectedRuleCodes": ["REVISION_RECORD_CHANGE_REQUIRED"],
      "expectedIssueCount": 1
    }
  ]
}
```

- [ ] **Step 5: Document trust boundaries**

Create `datasets/factory/README.md` covering:

```markdown
# Dataset Factory

- Scenario JSON is the reviewed source input.
- AI may propose scenario JSON but cannot author trusted outcomes.
- `derived_rule_codes()` derives expected rules from controlled defects.
- DXF output is deterministic and AGPL-3.0-only.
- Generated samples prove regression behavior, not classification-society compliance.
- Intermediate AI responses and rejected candidates belong under `.run/dataset-factory/`.
```

- [ ] **Step 6: Run focused tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_dataset_factory_validation.py -q
```

Expected: all semantic tests pass.

- [ ] **Step 7: Commit**

```powershell
git add datasets/factory tools/dataset_factory/validation.py tools/tests/test_dataset_factory_validation.py
git commit -m "feat: define revision pair scenario"
```

## Task 3: Generate Deterministic V1/V2 DXF Files

**Files:**

- Create: `tools/dataset_factory/bulkhead.py`
- Create: `tools/dataset_factory/manifest.py`
- Create: `tools/generate_dataset_factory.py`
- Create: `tools/tests/test_dataset_factory_generation.py`
- Modify: `tools/generate_complex_dxf_dataset.py`
- Generated: `datasets/parser/cases/factory_bulkhead_revision_v1.dxf`
- Generated: `datasets/parser/cases/factory_bulkhead_revision_v2.dxf`
- Generated: `datasets/factory/manifest.json`

- [ ] **Step 1: Write failing deterministic generation tests**

```python
import hashlib
from pathlib import Path

from cad_worker.app.parser import parse_dxf
from tools.dataset_factory.bulkhead import generate_revision_pair
from tools.dataset_factory.validation import load_and_validate_scenario


SCENARIO = Path("datasets/factory/scenarios/bulkhead_revision_pair_001.json")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_generates_reproducible_revision_pair(tmp_path: Path) -> None:
    scenario = load_and_validate_scenario(SCENARIO)
    first = generate_revision_pair(scenario, tmp_path / "first")
    second = generate_revision_pair(scenario, tmp_path / "second")

    assert [digest(path) for path in first] == [digest(path) for path in second]


def test_v2_adds_material_geometry_but_not_v2_revision_record(tmp_path: Path) -> None:
    scenario = load_and_validate_scenario(SCENARIO)
    v1_path, v2_path = generate_revision_pair(scenario, tmp_path)
    v1 = parse_dxf(v1_path)
    v2 = parse_dxf(v2_path)

    assert v2["summary"]["entityCount"] > v1["summary"]["entityCount"]
    assert "REV V1 Initial issue" in "\n".join(v2["summary"]["texts"])
    assert "REV V2" not in "\n".join(v2["summary"]["texts"])
    assert v2["summary"]["typeCounts"]["CIRCLE"] == v1["summary"]["typeCounts"]["CIRCLE"] + 2
```

- [ ] **Step 2: Run tests and confirm generator is missing**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_dataset_factory_generation.py -q
```

Expected: import fails because `bulkhead.py` does not exist.

- [ ] **Step 3: Implement revision block and deterministic geometry**

Create `tools/dataset_factory/bulkhead.py`. Reuse `base_doc`, `add_dimension`, `add_frame_mark`, `add_hatch`, `add_penetration_tag`, `add_section_mark`, `add_title`, `add_weld_symbol`, `ensure_layer`, and `save_deterministic` from `tools.datasets.generate_complex_dxf_dataset`.

Core implementation:

```python
from __future__ import annotations

from pathlib import Path
from typing import Any

from tools.datasets.generate_complex_dxf_dataset import (
    add_dimension,
    add_frame_mark,
    add_hatch,
    add_penetration_tag_block,
    add_penetration_tag,
    add_section_mark_block,
    add_section_mark,
    add_title,
    add_weld_symbol,
    base_doc,
    ensure_layer,
    save_deterministic,
)


def add_revision_block(doc) -> None:
    block = doc.blocks.new("REVISION_BLOCK")
    block.add_lwpolyline(
        [(0, 0), (110, 0), (110, 12), (0, 12), (0, 0)],
        dxfattribs={"layer": "SYM-REVISION"},
    )
    block.add_attdef("REVISION", (3, 4), dxfattribs={"layer": "SYM-REVISION", "height": 2.2})
    block.add_attdef("DESCRIPTION", (22, 4), dxfattribs={"layer": "SYM-REVISION", "height": 2.2})


def add_revision_record(msp, revision: str, description: str, row: int) -> None:
    y = -62 - row * 14
    ref = msp.add_blockref("REVISION_BLOCK", (230, y), dxfattribs={"layer": "SYM-REVISION"})
    ref.add_attrib("REVISION", revision, insert=(233, y + 4), dxfattribs={"layer": "SYM-REVISION", "height": 2.2})
    ref.add_attrib("DESCRIPTION", description, insert=(252, y + 4), dxfattribs={"layer": "SYM-REVISION", "height": 2.2})
    msp.add_text(
        f"REV {revision} {description}",
        dxfattribs={"layer": "TEXT-REVISION", "height": 1.8},
    ).set_placement((230, y - 3))


def build_version(scenario: dict[str, Any], version: dict[str, Any], path: Path) -> None:
    width = float(scenario["geometry"]["width"])
    height = float(scenario["geometry"]["height"])
    spacing = float(scenario["geometry"]["frameSpacing"])
    doc = base_doc(
        {
            "S-BULKHEAD": 5,
            "S-CENTER": 6,
            "PIPE-PENETRATION": 30,
            "PIPE-CL": 6,
            "REINF-DOUBLER": 4,
            "SYM-SECTION": 2,
            "SYM-REVISION": 1,
            "TEXT-REVISION": 7,
        }
    )
    add_penetration_tag_block(doc)
    add_section_mark_block(doc)
    add_revision_block(doc)
    msp = doc.modelspace()
    msp.add_lwpolyline(
        [(0, 0), (width, 0), (width, height), (0, height), (0, 0)],
        dxfattribs={"layer": "S-BULKHEAD"},
    )
    x = spacing
    frame_index = 1
    while x < width:
        msp.add_line((x, 0), (x, height), dxfattribs={"layer": "S-FRAME"})
        add_frame_mark(msp, (x, height + 10), f"B{frame_index:02d}")
        frame_index += 1
        x += spacing
    msp.add_line((0, height / 2), (width, height / 2), dxfattribs={"layer": "S-CENTER"})
    msp.add_line((20, 35), (width - 20, 35), dxfattribs={"layer": "S-STIFFENER"})
    msp.add_text(
        "Synthetic watertight bulkhead revision fixture",
        dxfattribs={"layer": "TEXT-NOTE", "height": 2.2},
    ).set_placement((20, height + 36))

    base_penetrations = [(75.0, 70.0, 7.0, 11.0), (160.0, 110.0, 9.0, 14.0)]
    changes = [
        (
            float(change["center"][0]),
            float(change["center"][1]),
            float(change["radius"]),
            float(change["reinforcementRadius"]),
        )
        for change in version["changes"]
    ]
    for index, (px, py, radius, reinforcement) in enumerate(base_penetrations + changes, start=1):
        msp.add_circle((px, py), radius, dxfattribs={"layer": "PIPE-PENETRATION"})
        msp.add_circle((px, py), reinforcement, dxfattribs={"layer": "REINF-DOUBLER"})
        add_penetration_tag(msp, (px, py), f"P-{index:02d}")

    add_hatch(msp, [(10, 10), (width - 10, 10), (width - 10, 24), (10, 24)])
    add_section_mark(msp, (20, height + 24), "A-A")
    add_weld_symbol(msp, (width / 2, height - 18), "FW")
    add_dimension(msp, (0, -18), (0, 0), (width, 0))
    add_dimension(msp, (-18, 0), (0, 0), (0, height), angle=90)
    add_title(msp, scenario["drawing"]["drawingNo"], revision=version["versionNo"], scale="1:75")
    for row, record in enumerate(version["revisionRecords"]):
        add_revision_record(msp, record["revision"], record["description"], row)
    save_deterministic(doc, path)


def generate_revision_pair(scenario: dict[str, Any], output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for version in scenario["versions"]:
        path = output_dir / f"factory_bulkhead_revision_{version['versionNo'].lower()}.dxf"
        build_version(scenario, version, path)
        paths.append(path)
    return paths
```

- [ ] **Step 4: Implement manifest assembly**

Create `tools/dataset_factory/manifest.py`:

```python
from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_manifest(scenario: dict[str, Any], files: list[Path], manifest_dir: Path) -> dict[str, Any]:
    outcomes = {item["versionNo"]: item for item in scenario["expectedOutcomes"]}
    samples = []
    for version, path in zip(scenario["versions"], files, strict=True):
        samples.append(
            {
                "id": f"{scenario['scenarioId']}_{version['versionNo'].lower()}",
                "versionNo": version["versionNo"],
                "file": Path(os.path.relpath(path, manifest_dir)).as_posix(),
                "format": "dxf",
                "source": "Self-created synthetic CAD fixture generated from a reviewed dataset-factory scenario.",
                "license": "AGPL-3.0-only",
                "generatedBy": "tools/generate_dataset_factory.py",
                "scenarioId": scenario["scenarioId"],
                "seed": scenario["seed"],
                "sha256": sha256(path),
                "expectedRuleCodes": outcomes[version["versionNo"]]["expectedRuleCodes"],
                "expectedIssueCount": outcomes[version["versionNo"]]["expectedIssueCount"],
                "parserExpectations": {
                    "minEntityCount": 70,
                    "requiredLayers": [
                        "TITLE", "S-BULKHEAD", "S-FRAME", "DIM-MAIN", "H-SECTION",
                        "SYM-WELD", "SYM-SECTION", "SYM-REVISION", "TEXT-REVISION",
                        "PIPE-PENETRATION", "REINF-DOUBLER"
                    ],
                    "requiredBlocks": [
                        "TITLE_BLOCK", "FRAME_MARK", "WELD_SYMBOL",
                        "SECTION_MARK", "PENETRATION_TAG", "REVISION_BLOCK"
                    ],
                    "requiredEntityTypes": [
                        "LINE", "LWPOLYLINE", "CIRCLE", "HATCH",
                        "INSERT", "ATTRIB", "DIMENSION", "TEXT"
                    ]
                },
                "previewExpectations": {
                    "dxfViewerParser": "required",
                    "minDxfViewerEntities": 60,
                    "minLayerCount": 12,
                    "requiresWebglSmoke": false
                }
            }
        )
    return {
        "datasetVersion": "1.0.0",
        "scenario": f"scenarios/{scenario['scenarioId']}.json",
        "samples": samples
    }
```

- [ ] **Step 5: Add the generation CLI**

Create `tools/generate_dataset_factory.py`:

```python
from __future__ import annotations

import argparse
import json
from pathlib import Path

from tools.dataset_factory.bulkhead import generate_revision_pair
from tools.dataset_factory.manifest import build_manifest
from tools.dataset_factory.validation import load_and_validate_scenario


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENARIO = ROOT / "datasets" / "factory" / "scenarios" / "bulkhead_revision_pair_001.json"
OUTPUT_DIR = ROOT / "datasets" / "parser" / "cases"
MANIFEST = ROOT / "datasets" / "factory" / "manifest.json"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", type=Path, default=DEFAULT_SCENARIO)
    args = parser.parse_args()
    scenario = load_and_validate_scenario(args.scenario.resolve())
    files = generate_revision_pair(scenario, OUTPUT_DIR)
    payload = build_manifest(scenario, files, MANIFEST.parent)
    MANIFEST.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Generated {len(files)} dataset-factory DXF files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 6: Preserve parser manifest entries across legacy regeneration**

Change `tools/generate_complex_dxf_dataset.py` so `build_manifest()` reads the existing parser manifest, retains samples whose `generatedBy` is not `tools/generate_complex_dxf_dataset.py`, and appends the freshly generated legacy samples. Add a test proving a factory-owned entry survives regeneration.

The merge must use:

```python
preserved = [
    sample
    for sample in existing.get("samples", [])
    if sample.get("generatedBy") != "tools/generate_complex_dxf_dataset.py"
]
return {
    "datasetVersion": "0.3.0",
    "generatedBy": "multiple deterministic generators",
    "samples": samples + preserved,
}
```

The factory CLI must also merge its samples into `datasets/parser/manifest.json` by replacing only entries whose `generatedBy` is `tools/generate_dataset_factory.py`. For example, rewrite the factory-manifest path `../parser/cases/factory_bulkhead_revision_v1.dxf` to `cases/factory_bulkhead_revision_v1.dxf` when copying that entry into the parser manifest; the two manifests use different directory bases.

- [ ] **Step 7: Generate files and run focused tests**

Run:

```powershell
.\.venv\Scripts\python.exe tools\generate_dataset_factory.py
.\.venv\Scripts\python.exe -m pytest tools\tests\test_dataset_factory_generation.py tools\tests\test_generate_complex_dxf_dataset.py -q
```

Expected: tests pass and the two DXF hashes remain stable across a second generation run.

- [ ] **Step 8: Commit**

```powershell
git add tools/dataset_factory tools/generate_dataset_factory.py tools/generate_complex_dxf_dataset.py tools/tests/test_dataset_factory_generation.py tools/tests/test_generate_complex_dxf_dataset.py datasets/factory/manifest.json datasets/parser/manifest.json datasets/parser/cases/factory_bulkhead_revision_v1.dxf datasets/parser/cases/factory_bulkhead_revision_v2.dxf
git commit -m "feat: generate deterministic revision pair"
```

## Task 4: Validate Factory Files Through CAD and Preview Parsers

**Files:**

- Create: `tools/validate_dataset_factory.py`
- Modify: `tools/check_complex_dxf_dataset.py`
- Modify: `.github/workflows/ci.yml`
- Modify: `tools/tests/test_dataset_factory_generation.py`

- [ ] **Step 1: Write failing manifest validation tests**

Add a test that mutates a hash and asserts a stable provenance failure:

```python
import json
import shutil

from tools.datasets.validate_dataset_factory import validate_manifest


def copy_generated_factory(tmp_path: Path) -> Path:
    target = tmp_path / "datasets"
    shutil.copytree(Path("datasets/factory"), target / "factory")
    (target / "parser").mkdir(parents=True)
    shutil.copytree(Path("datasets/parser/cases"), target / "parser" / "cases")
    return target / "factory" / "manifest.json"


def test_factory_manifest_rejects_hash_mismatch(tmp_path: Path) -> None:
    manifest_path = copy_generated_factory(tmp_path)
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    payload["samples"][0]["sha256"] = "0" * 64
    manifest_path.write_text(json.dumps(payload), encoding="utf-8")

    errors = validate_manifest(manifest_path, render=False)

    assert any("sha256 mismatch" in error for error in errors)
```

- [ ] **Step 2: Run tests and confirm validator is missing**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_dataset_factory_generation.py -q
```

Expected: import fails because `tools.datasets.validate_dataset_factory` does not exist.

- [ ] **Step 3: Implement static factory validation**

Create `tools/validate_dataset_factory.py` by reusing:

- `load_and_validate_scenario()` for scenario trust.
- `validate_parser_expectations()` and `validate_render()` from `tools.checks.check_complex_dxf_dataset`.
- `sha256()` from `tools.dataset_factory.manifest`.

The public function must be:

```python
def validate_manifest(manifest_path: Path, render: bool = True) -> list[str]:
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    root = manifest_path.parent
    scenario_path = manifest_path.parent / payload["scenario"]
    load_and_validate_scenario(scenario_path)
    errors: list[str] = []
    for sample in payload["samples"]:
        path = (root / sample["file"]).resolve()
        if sample["license"] != "AGPL-3.0-only":
            errors.append(f"{sample['id']}: license must be AGPL-3.0-only")
        if sample["generatedBy"] != "tools/generate_dataset_factory.py":
            errors.append(f"{sample['id']}: unexpected generator")
        if sha256(path) != sample["sha256"]:
            errors.append(f"{sample['id']}: sha256 mismatch")
        parsed = parse_dxf(path)
        errors.extend(
            validate_parser_expectations(
                sample["id"],
                parsed["summary"],
                parsed["entities"],
                sample["parserExpectations"],
            )
        )
        if render:
            errors.extend(validate_render(sample["id"], path, sample["previewExpectations"]))
    return errors
```

CLI behavior:

```powershell
.\.venv\Scripts\python.exe tools\validate_dataset_factory.py
```

Exit `0` on success and nonzero with one error per line on failure.

- [ ] **Step 4: Generalize legacy parser provenance checks**

Update `tools/check_complex_dxf_dataset.py`:

```python
ALLOWED_GENERATORS = {
    "tools/generate_complex_dxf_dataset.py",
    "tools/generate_dataset_factory.py",
}
ALLOWED_SOURCES = {
    "Self-created synthetic CAD fixture generated inside this repository.",
    "Self-created synthetic CAD fixture generated from a reviewed dataset-factory scenario.",
}
```

Reject values outside these explicit sets.

- [ ] **Step 5: Validate with CAD Worker and dxf-viewer parsers**

Run:

```powershell
.\.venv\Scripts\python.exe tools\validate_dataset_factory.py
.\.venv\Scripts\python.exe tools\check_complex_dxf_dataset.py
node tools\check_dxf_viewer_dataset.mjs datasets\factory\manifest.json
```

Expected:

- two factory samples validate;
- all parser manifest samples validate;
- `dxf-viewer` parses both factory files and sees `REVISION_BLOCK`.

- [ ] **Step 6: Add static CI gates**

In `.github/workflows/ci.yml`, after complex DXF validation add:

```yaml
      - name: Validate AI-assisted dataset factory
        run: python tools/validate_dataset_factory.py
```

In the frontend job, after the existing viewer parser command add:

```yaml
      - name: Check dataset-factory dxf-viewer compatibility
        run: node tools/check_dxf_viewer_dataset.mjs datasets/factory/manifest.json
```

- [ ] **Step 7: Commit**

```powershell
git add tools/validate_dataset_factory.py tools/check_complex_dxf_dataset.py tools/tests/test_dataset_factory_generation.py .github/workflows/ci.yml
git commit -m "test: validate generated revision fixtures"
```

## Task 5: Resolve the Previous Successfully Parsed Version

**Files:**

- Create: `backend-spring/src/main/java/com/shipcad/review/service/PreviousVersionReviewContext.java`
- Create: `backend-spring/src/main/java/com/shipcad/review/service/PreviousVersionReviewContextService.java`
- Create: `backend-spring/src/test/java/com/shipcad/review/service/PreviousVersionReviewContextServiceTest.java`
- Modify: `backend-spring/src/main/java/com/shipcad/review/service/ReviewPlatformService.java`
- Modify: `backend-spring/src/test/java/com/shipcad/review/service/ReviewPlatformServiceTest.java`

- [ ] **Step 1: Write failing resolver tests**

Test that the service selects only an older successful version of the same drawing and returns no context for the first version:

```java
private final DrawingVersionRepository versions = mock(DrawingVersionRepository.class);
private final ParsedEntityRepository entities = mock(ParsedEntityRepository.class);
private final PreviousVersionReviewContextService service =
        new PreviousVersionReviewContextService(versions, entities, new ObjectMapper());


@Test
void selectsLatestOlderSuccessfulVersion() {
    DrawingVersion current = version("current", "drawing_1", "V3", instant("2026-06-12T03:00:00Z"), "SUCCESS");
    DrawingVersion failed = version("failed", "drawing_1", "V2", instant("2026-06-12T02:00:00Z"), "FAILED");
    DrawingVersion previous = version("previous", "drawing_1", "V1", instant("2026-06-12T01:00:00Z"), "SUCCESS");
    when(versions.findByDrawingId("drawing_1")).thenReturn(List.of(current, failed, previous));
    when(entities.findByVersionId("previous")).thenReturn(List.of(entity("old_line")));

    PreviousVersionReviewContext result = service.resolve(current).orElseThrow();

    assertThat(result.version().id).isEqualTo("previous");
    assertThat(result.entities()).extracting(entity -> entity.id).containsExactly("old_line");
}


@Test
void returnsEmptyForFirstSuccessfulVersion() {
    DrawingVersion current = version("current", "drawing_1", "V1", instant("2026-06-12T01:00:00Z"), "SUCCESS");
    when(versions.findByDrawingId("drawing_1")).thenReturn(List.of(current));

    assertThat(service.resolve(current)).isEmpty();
}


private Instant instant(String value) {
    return Instant.parse(value);
}


private DrawingVersion version(
        String id,
        String drawingId,
        String versionNo,
        Instant uploadedAt,
        String parseStatus
) {
    DrawingVersion version = new DrawingVersion();
    version.id = id;
    version.drawingId = drawingId;
    version.versionNo = versionNo;
    version.uploadedAt = uploadedAt;
    version.parseStatus = parseStatus;
    version.parseSummaryJson = """
            {"entityCount":1,"typeCounts":{"LINE":1},"layerCounts":{"S-HULL":1},
             "layers":["S-HULL"],"emptyLayers":[],"texts":[],"blocks":[],"bounds":{},
             "parser":"ezdxf","ezdxfVersion":"1.4.4"}
            """;
    return version;
}


private ParsedEntity entity(String id) {
    ParsedEntity entity = new ParsedEntity();
    entity.id = id;
    entity.entityType = "LINE";
    entity.layerName = "S-HULL";
    entity.rawJson = "{\"geometry\":{\"start\":[0,0],\"end\":[10,0]}}";
    return entity;
}
```

- [ ] **Step 2: Run focused backend tests and confirm failure**

Run:

```powershell
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml -Dtest=PreviousVersionReviewContextServiceTest test -q
```

Expected: compilation fails because the context service does not exist.

- [ ] **Step 3: Add the internal context record**

Create:

```java
package com.shipcad.review.service;

import com.shipcad.review.domain.DrawingVersion;
import com.shipcad.review.domain.ParsedEntity;
import com.shipcad.review.dto.ApiDtos.WorkerSummary;
import java.util.List;

public record PreviousVersionReviewContext(
        DrawingVersion version,
        WorkerSummary summary,
        List<ParsedEntity> entities
) {
}
```

- [ ] **Step 4: Implement deterministic previous-version resolution**

Create `PreviousVersionReviewContextService`:

```java
@Service
public class PreviousVersionReviewContextService {
    private final DrawingVersionRepository versions;
    private final ParsedEntityRepository entities;
    private final ObjectMapper objectMapper;

    public PreviousVersionReviewContextService(
            DrawingVersionRepository versions,
            ParsedEntityRepository entities,
            ObjectMapper objectMapper
    ) {
        this.versions = versions;
        this.entities = entities;
        this.objectMapper = objectMapper;
    }

    public Optional<PreviousVersionReviewContext> resolve(DrawingVersion current) {
        if (current == null || current.drawingId == null || current.uploadedAt == null) {
            return Optional.empty();
        }
        return versions.findByDrawingId(current.drawingId).stream()
                .filter(candidate -> !current.id.equals(candidate.id))
                .filter(candidate -> "SUCCESS".equalsIgnoreCase(candidate.parseStatus))
                .filter(candidate -> candidate.uploadedAt != null && candidate.uploadedAt.isBefore(current.uploadedAt))
                .max(Comparator.comparing(candidate -> candidate.uploadedAt))
                .map(candidate -> new PreviousVersionReviewContext(
                        candidate,
                        summary(candidate),
                        entities.findByVersionId(candidate.id)
                ));
    }

    private WorkerSummary summary(DrawingVersion version) {
        try {
            return objectMapper.readValue(version.parseSummaryJson, WorkerSummary.class);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException("前序版本解析摘要无效: " + version.id, exception);
        }
    }
}
```

- [ ] **Step 5: Pass the context into the rule engine**

Inject `PreviousVersionReviewContextService` into `ReviewPlatformService`. In `runQueuedReviewTask()` resolve it after current parsing:

```java
PreviousVersionReviewContext previousContext = previousVersionReviewContextService
        .resolve(version)
        .orElse(null);

generated = ruleEngine.run(
        task.id,
        version,
        summary,
        parsedEntities,
        enabledRules,
        knowledgeClauses.findAll(),
        versionEvidences,
        previousContext
);
```

Include `previousVersionId` in the RULES task-step detail:

```java
"previousVersionId", previousContext == null ? "" : previousContext.version().id
```

Update constructor mocks in `ReviewPlatformServiceTest`.

- [ ] **Step 6: Run resolver and platform tests**

Run:

```powershell
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml -Dtest=PreviousVersionReviewContextServiceTest,ReviewPlatformServiceTest test -q
```

Expected: both test classes pass.

- [ ] **Step 7: Commit**

```powershell
git add backend-spring/src/main/java/com/shipcad/review/service/PreviousVersionReviewContext.java backend-spring/src/main/java/com/shipcad/review/service/PreviousVersionReviewContextService.java backend-spring/src/main/java/com/shipcad/review/service/ReviewPlatformService.java backend-spring/src/test/java/com/shipcad/review/service/PreviousVersionReviewContextServiceTest.java backend-spring/src/test/java/com/shipcad/review/service/ReviewPlatformServiceTest.java
git commit -m "feat: resolve previous review version"
```

## Task 6: Add Material-Change Revision Record Rule

**Files:**

- Modify: `backend-spring/src/main/java/com/shipcad/review/service/RuleEngine.java`
- Modify: `backend-spring/src/main/java/com/shipcad/review/config/DataInitializer.java`
- Modify: `backend-spring/src/test/java/com/shipcad/review/service/RuleEngineTest.java`
- Modify: `tools/check_rule_golden_coverage.py`
- Modify: `tools/tests/test_check_rule_golden_coverage.py`

- [ ] **Step 1: Write four failing rule tests**

Add tests proving:

1. no previous context produces no issue;
2. material CAD change with no current revision record produces one issue;
3. title/revision-only changes do not produce an issue;
4. a matching current revision record suppresses the issue.

Core positive test:

```java
@Test
void detectsMaterialChangeWithoutMatchingRevisionRecord() {
    DrawingVersion previousVersion = version("version_v1", "V1");
    DrawingVersion currentVersion = version("version_v2", "V2");
    WorkerSummary previousSummary = summary(3, Map.of("LINE", 2, "ATTRIB", 1), List.of("S-BULKHEAD", "TITLE"), List.of("TITLE_BLOCK"));
    WorkerSummary currentSummary = summary(5, Map.of("LINE", 2, "CIRCLE", 2, "ATTRIB", 1), List.of("S-BULKHEAD", "PIPE-PENETRATION", "TITLE"), List.of("TITLE_BLOCK", "REVISION_BLOCK"));
    PreviousVersionReviewContext previous = new PreviousVersionReviewContext(
            previousVersion,
            previousSummary,
            List.of(entity(
                    "old_line",
                    "LINE",
                    "S-BULKHEAD",
                    "",
                    "",
                    "{\"geometry\":{\"start\":[0,0],\"end\":[10,0]}}"
            ))
    );
    ParsedEntity revisionBlock = blockReference("revision_block", "REVISION_BLOCK", "SYM-REVISION", "A1");
    List<ParsedEntity> currentEntities = List.of(
            entity(
                    "old_line_new",
                    "LINE",
                    "S-BULKHEAD",
                    "",
                    "",
                    "{\"geometry\":{\"start\":[0,0],\"end\":[10,0]}}"
            ),
            circle("new_opening", "PIPE-PENETRATION", 260, 95, 8),
            revisionBlock,
            ownedAttribute("revision_v1", "REVISION_BLOCK", "REVISION", "V1", "A1")
    );

    List<ReviewIssue> issues = new RuleEngine().run(
            "task_v2",
            currentVersion,
            currentSummary,
            currentEntities,
            List.of(rule("REVISION_RECORD_CHANGE_REQUIRED", Severity.MEDIUM)),
            List.of(),
            List.of(),
            previous
    );

    assertThat(issues).singleElement().satisfies(issue -> {
        assertThat(issue.ruleCode).isEqualTo("REVISION_RECORD_CHANGE_REQUIRED");
        assertThat(issue.description).contains("V1", "V2");
        assertThat(issue.evidences).extracting(evidence -> evidence.evidenceType)
                .contains(EvidenceType.RULE_RESULT, EvidenceType.CAD_SUMMARY);
    });
}


private ParsedEntity blockReference(String id, String block, String layer, String handle) {
    ParsedEntity entity = entity(id, "INSERT", layer, "", block, "{\"geometry\":{\"insert\":[0,0]}}");
    entity.cadHandle = handle;
    return entity;
}


private ParsedEntity ownedAttribute(
        String id,
        String block,
        String tag,
        String text,
        String parentHandle
) {
    return entity(
            id,
            "ATTRIB",
            block.contains("REVISION") ? "SYM-REVISION" : "TITLE",
            text,
            block,
            "{\"geometry\":{\"tag\":\"" + tag + "\",\"parentHandle\":\"" + parentHandle + "\"}}"
    );
}
```

- [ ] **Step 2: Run focused rule tests and confirm failure**

Run:

```powershell
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml -Dtest=RuleEngineTest test -q
```

Expected: compilation fails because the eight-argument `run()` overload and rule do not exist.

- [ ] **Step 3: Extend the rule context without breaking existing callers**

Add:

```java
public List<ReviewIssue> run(
        String taskId,
        DrawingVersion version,
        WorkerSummary summary,
        List<ParsedEntity> entities,
        List<ReviewRule> rules,
        List<KnowledgeClause> clauses,
        List<ReviewEvidence> versionEvidences
) {
    return run(taskId, version, summary, entities, rules, clauses, versionEvidences, null);
}


public List<ReviewIssue> run(
        String taskId,
        DrawingVersion version,
        WorkerSummary summary,
        List<ParsedEntity> entities,
        List<ReviewRule> rules,
        List<KnowledgeClause> clauses,
        List<ReviewEvidence> versionEvidences,
        PreviousVersionReviewContext previousVersion
) {
    ReviewContext context = new ReviewContext(
            taskId,
            version,
            summary,
            entities,
            versionEvidences == null ? List.of() : versionEvidences,
            previousVersion,
            rules.stream()
                    .filter(rule -> rule.enabled)
                    .collect(Collectors.toMap(rule -> rule.code, rule -> rule)),
            clauses.stream()
                    .filter(clause -> clause.code != null && !clause.code.isBlank())
                    .collect(Collectors.toMap(clause -> clause.code, clause -> clause, (left, right) -> left)),
            new ArrayList<>()
    );
    Facts facts = new Facts();
    facts.put("context", context);
    Rules easyRules = configuredRules();
    new DefaultRulesEngine().fire(easyRules, facts);
    return context.issues();
}
```

Keep existing overloads and delegate with `null`.

Extend `ReviewContext`:

```java
PreviousVersionReviewContext previousVersion
```

Extract the existing Easy Rules registration block into:

```java
private Rules configuredRules() {
    Rules easyRules = new Rules();
    easyRules.register(new LayerNameRule());
    easyRules.register(new EmptyLayerRule());
    easyRules.register(new TitleBlockRule());
    easyRules.register(new VersionFormatRule());
    easyRules.register(new PlaceholderTextRule());
    easyRules.register(new EntityDensityRule());
    easyRules.register(new TitleAttributeRule());
    easyRules.register(new TitleDrawingNoFormatRule());
    easyRules.register(new VersionTitleConsistencyRule());
    easyRules.register(new RevisionRecordChangeRule());
    easyRules.register(new DimensionRequiredRule());
    easyRules.register(new DimensionLayerRule());
    easyRules.register(new TextLayerRule());
    easyRules.register(new SymbolLayerRule());
    easyRules.register(new WeldSymbolCodeRule());
    easyRules.register(new SectionMarkIdentityRule());
    easyRules.register(new OcrPlaceholderTextRule());
    easyRules.register(new YoloTitleBlockCrossCheckRule());
    easyRules.register(new PenetrationReinforcementRule());
    return easyRules;
}
```

- [ ] **Step 4: Implement stable material signatures**

In `BaseReviewRule`, add:

```java
protected boolean materialCadChanged(Facts facts) {
    PreviousVersionReviewContext previous = context(facts).previousVersion();
    if (previous == null) {
        return false;
    }
    return !materialSignatures(previous.entities()).equals(materialSignatures(context(facts).entities()));
}


private List<String> materialSignatures(List<ParsedEntity> entities) {
    return entities.stream()
            .filter(this::isMaterialEntity)
            .map(this::materialSignature)
            .sorted()
            .toList();
}


private boolean isMaterialEntity(ParsedEntity entity) {
    String layer = entity.layerName == null ? "" : entity.layerName.toUpperCase(Locale.ROOT);
    String block = entity.blockName == null ? "" : entity.blockName.toUpperCase(Locale.ROOT);
    return !layer.startsWith("TITLE")
            && !layer.startsWith("TEXT-REVISION")
            && !layer.startsWith("SYM-REVISION")
            && !block.contains("TITLE_BLOCK")
            && !block.contains("REVISION_BLOCK");
}


private String materialSignature(ParsedEntity entity) {
    return String.join(
            "|",
            value(entity.entityType).toUpperCase(Locale.ROOT),
            value(entity.layerName).toUpperCase(Locale.ROOT),
            value(entity.blockName).toUpperCase(Locale.ROOT),
            value(entity.textValue).trim(),
            entity.x == null ? "" : String.format(Locale.ROOT, "%.6f", entity.x),
            entity.y == null ? "" : String.format(Locale.ROOT, "%.6f", entity.y),
            normalizedGeometry(entity.rawJson)
    );
}


private String normalizedGeometry(String rawJson) {
    if (rawJson == null || rawJson.isBlank()) {
        return "";
    }
    try {
        Map<String, Object> raw = MAPPER.readValue(rawJson, Map.class);
        return MAPPER.writeValueAsString(normalizeGeometryValue(raw.get("geometry")));
    } catch (JsonProcessingException ignored) {
        return "";
    }
}


private Object normalizeGeometryValue(Object value) {
    if (value instanceof Map<?, ?> map) {
        Map<String, Object> normalized = new java.util.TreeMap<>();
        map.forEach((key, item) -> {
            String name = String.valueOf(key);
            if (!"parentHandle".equalsIgnoreCase(name) && !"cadHandle".equalsIgnoreCase(name)) {
                normalized.put(name, normalizeGeometryValue(item));
            }
        });
        return normalized;
    }
    if (value instanceof List<?> list) {
        return list.stream().map(this::normalizeGeometryValue).toList();
    }
    return value;
}
```

- [ ] **Step 5: Implement owned revision-record matching**

Add controlled tags:

```java
private static final Set<String> REVISION_ID_TAGS = Set.of("REVISION", "REV", "REVID", "REVNO");
```

Add:

```java
protected boolean hasCurrentRevisionRecord(Facts facts) {
    String current = normalizeVersion(context(facts).version().versionNo);
    Set<String> revisionBlockHandles = context(facts).entities().stream()
            .filter(entity -> isType(entity, "INSERT"))
            .filter(entity -> containsIgnoreCase(entity.blockName, "REVISION_BLOCK"))
            .map(entity -> normalizeVersion(entity.cadHandle))
            .collect(Collectors.toSet());
    List<ParsedEntity> matchingAttributes = context(facts).entities().stream()
            .filter(entity -> isType(entity, "ATTRIB"))
            .filter(entity -> containsIgnoreCase(entity.blockName, "REVISION_BLOCK"))
            .filter(entity -> REVISION_ID_TAGS.contains(normalizeAttributeTag(attributeTag(entity))))
            .filter(entity -> current.equals(normalizeVersion(entity.textValue)))
            .toList();
    if (matchingAttributes.stream().anyMatch(entity -> attributeParentHandle(entity).isBlank())) {
        return true;
    }
    return matchingAttributes.stream()
            .anyMatch(entity -> revisionBlockHandles.contains(attributeParentHandle(entity)));
}
```

- [ ] **Step 6: Register and implement the rule**

Register after `VersionTitleConsistencyRule`:

```java
easyRules.register(new RevisionRecordChangeRule());
```

Implement:

```java
@Rule(name = "版本变更修订记录完整性检查", priority = 10)
public static class RevisionRecordChangeRule extends BaseReviewRule {
    @Condition
    public boolean when(Facts facts) {
        return enabled(facts, "REVISION_RECORD_CHANGE_REQUIRED")
                && context(facts).previousVersion() != null
                && materialCadChanged(facts)
                && !hasCurrentRevisionRecord(facts);
    }

    @Action
    public void then(Facts facts) {
        PreviousVersionReviewContext previous = context(facts).previousVersion();
        add(
                facts,
                "REVISION_RECORD_CHANGE_REQUIRED",
                "图纸发生结构变化但缺少当前版次修订记录",
                "从 " + previous.version().versionNo + " 到 " + context(facts).version().versionNo
                        + " 检测到非标题栏 CAD 实体变化，但 REVISION_BLOCK 中没有匹配当前版次的修订记录。",
                "",
                "",
                "请在修订栏中补充当前版次、变更内容和可追溯说明，并由审图人员核对变更范围。"
        );
    }
}
```

Increment later rule priorities by one.

- [ ] **Step 7: Seed the rule and knowledge clause**

Add to `DataInitializer`:

```java
addClauseIfMissing(
        "BASIS_REVISION_CHANGE_TRACEABILITY",
        "版本变更与修订记录追溯依据",
        "项目内部审查依据：同一图纸的新版本发生非标题栏CAD实体变化时，应存在与当前版次匹配的修订记录，说明变更范围并支持审查追溯。",
        "MVP_INTERNAL_RULE_BASIS",
        "revision,version,change,traceability",
        "补充当前版次修订记录，并核对记录内容与版本差异摘要。"
);
addRuleIfMissing(
        "REVISION_RECORD_CHANGE_REQUIRED",
        "版本变更修订记录完整性检查",
        "检查同一图纸发生结构变化时是否具有匹配当前版次的修订记录。",
        Severity.MEDIUM,
        "BASIS_REVISION_CHANGE_TRACEABILITY"
);
```

- [ ] **Step 8: Extend coverage validation for version outcomes**

Change `check_rule_golden_coverage.py` to load:

- `datasets/rules/expected.json`
- every `expectedOutcomes` entry from validated factory scenarios

Normalize factory outcomes into:

```python
{
    "id": f"{scenario_id}:{version_no}",
    "expectedRuleCodes": outcome["expectedRuleCodes"],
    "expectedIssueCount": outcome["expectedIssueCount"],
}
```

Add a test proving V1 supplies the negative case and V2 supplies the positive case for `REVISION_RECORD_CHANGE_REQUIRED`.

- [ ] **Step 9: Run rule and coverage tests**

Run:

```powershell
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml -Dtest=RuleEngineTest test -q
.\.venv\Scripts\python.exe -m pytest tools\tests\test_check_rule_golden_coverage.py -q
.\.venv\Scripts\python.exe tools\check_rule_golden_coverage.py
```

Expected:

- new rule tests pass;
- coverage reports 19 rules with both positive and negative coverage.

- [ ] **Step 10: Commit**

```powershell
git add backend-spring/src/main/java/com/shipcad/review/service/RuleEngine.java backend-spring/src/main/java/com/shipcad/review/config/DataInitializer.java backend-spring/src/test/java/com/shipcad/review/service/RuleEngineTest.java tools/check_rule_golden_coverage.py tools/tests/test_check_rule_golden_coverage.py
git commit -m "feat: review revision records against prior version"
```

## Task 7: Add Live Two-Version E2E and Acceptance Gates

**Files:**

- Create: `tools/run_dataset_factory_e2e.py`
- Create: `tools/tests/test_run_dataset_factory_e2e.py`
- Create: `deploy/run-dataset-factory-e2e.ps1`
- Modify: `.github/workflows/ci.yml`
- Modify: `deploy/run-mvp-acceptance.ps1`

- [ ] **Step 1: Write failing E2E helper tests**

Test pure assertion helpers without starting services:

```python
from tools.e2e.run_dataset_factory_e2e import validate_version_outcome


def test_accepts_expected_revision_rule() -> None:
    errors = validate_version_outcome(
        {"versionNo": "V2", "expectedRuleCodes": ["REVISION_RECORD_CHANGE_REQUIRED"], "expectedIssueCount": 1},
        [{"ruleCode": "REVISION_RECORD_CHANGE_REQUIRED", "evidences": [{"evidenceType": "RULE_RESULT"}]}],
    )
    assert errors == []


def test_rejects_unexpected_rule() -> None:
    errors = validate_version_outcome(
        {"versionNo": "V1", "expectedRuleCodes": [], "expectedIssueCount": 0},
        [{"ruleCode": "REVISION_RECORD_CHANGE_REQUIRED"}],
    )
    assert "V1: unexpected rule codes" in errors[0]
```

- [ ] **Step 2: Run tests and confirm E2E module is missing**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_run_dataset_factory_e2e.py -q
```

Expected: import fails.

- [ ] **Step 3: Implement the live flow**

`run_dataset_factory_e2e.py` must:

1. validate `datasets/factory/manifest.json`;
2. log in;
3. create one project and one drawing;
4. upload V1, run review, require zero issues;
5. upload V2, run review, require exactly `REVISION_RECORD_CHANGE_REQUIRED`;
6. require RULES step detail to contain V1 as `previousVersionId`;
7. call `/api/versions/compare`;
8. require positive entity delta and `CIRCLE` type delta `+2`;
9. require authenticated file downloads for both versions;
10. write `.run/dataset-factory-e2e/dataset-factory-e2e-20260612-153000.json` and the corresponding `.md` using the actual run timestamp.

The assertion helper must compare exact rule-code multisets:

```python
def validate_version_outcome(outcome: dict[str, Any], issues: list[dict[str, Any]]) -> list[str]:
    expected = sorted(outcome["expectedRuleCodes"])
    actual = sorted(str(issue.get("ruleCode") or "") for issue in issues)
    errors: list[str] = []
    if actual != expected:
        errors.append(f"{outcome['versionNo']}: unexpected rule codes expected={expected} actual={actual}")
    if len(issues) != outcome["expectedIssueCount"]:
        errors.append(
            f"{outcome['versionNo']}: issue count expected={outcome['expectedIssueCount']} actual={len(issues)}"
        )
    for issue in issues:
        evidence_types = {item.get("evidenceType") for item in issue.get("evidences") or []}
        if "RULE_RESULT" not in evidence_types:
            errors.append(f"{outcome['versionNo']}: issue {issue.get('id')} lacks RULE_RESULT evidence")
    return errors
```

Reuse the authenticated request methods from `tools.e2e.run_demo_walkthrough.DemoWalkthrough` and implement the core flow as:

```python
def run_factory_e2e(
    base_url: str,
    username: str,
    password: str,
    poll_seconds: int,
    manifest_path: Path,
) -> dict[str, Any]:
    validation_errors = validate_manifest(manifest_path, render=False)
    if validation_errors:
        raise AssertionError("\n".join(validation_errors))

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    samples = sorted(manifest["samples"], key=lambda sample: sample["versionNo"])
    runner = DemoWalkthrough(base_url, username, password, poll_seconds)
    try:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        runner.login()
        project = runner.create_project(stamp)
        drawing = runner.create_drawing(project["id"], stamp)
        versions: list[dict[str, Any]] = []
        tasks: list[dict[str, Any]] = []
        issues_by_version: dict[str, list[dict[str, Any]]] = {}
        steps_by_version: dict[str, list[dict[str, Any]]] = {}
        errors: list[str] = []

        for sample in samples:
            file_path = (manifest_path.parent / sample["file"]).resolve()
            version = runner.upload_version(drawing["id"], sample["versionNo"], file_path)
            if runner.file_size(version["id"]) <= 0:
                errors.append(f"{sample['versionNo']}: file endpoint returned no content")
            task = runner.create_review_task(version["id"])
            finished = runner.wait_for_task(task["id"])
            if finished.get("status") != "FINISHED":
                errors.append(f"{sample['versionNo']}: review task status={finished.get('status')}")
            issues = runner.issues(task["id"])
            steps = runner.task_steps(task["id"])
            errors.extend(validate_version_outcome(sample, issues))
            versions.append(version)
            tasks.append(finished)
            issues_by_version[sample["versionNo"]] = issues
            steps_by_version[sample["versionNo"]] = steps

        v2_rule_step = next(
            step for step in steps_by_version["V2"] if step.get("stepCode") == "RULES"
        )
        v2_detail = parse_json(v2_rule_step.get("detailJson"))
        if v2_detail.get("previousVersionId") != versions[0]["id"]:
            errors.append(
                "V2: RULES step did not reference the uploaded V1 as previousVersionId"
            )

        comparison = runner.compare_versions(versions[0]["id"], versions[1]["id"])
        circle_delta = next(
            (
                item.get("delta")
                for item in comparison.get("typeDeltas") or []
                if item.get("name") == "CIRCLE"
            ),
            None,
        )
        if circle_delta != 2:
            errors.append(f"version compare: expected CIRCLE delta=2 actual={circle_delta}")
        if int(comparison.get("entityCountDelta") or 0) <= 0:
            errors.append("version compare: expected a positive entityCountDelta")
        if errors:
            raise AssertionError("\n".join(errors))

        return {
            "project": project,
            "drawing": drawing,
            "versions": versions,
            "tasks": tasks,
            "issuesByVersion": issues_by_version,
            "stepsByVersion": steps_by_version,
            "comparison": comparison,
        }
    finally:
        runner.close()
```

`main()` must parse CLI arguments, call `run_factory_e2e()`, serialize the returned result to JSON, and write a Markdown table containing version IDs, task IDs, exact rule codes, previous-version ID, entity delta, and CIRCLE delta.

- [ ] **Step 4: Add the PowerShell wrapper**

Create:

```powershell
param(
    [string]$BackendUrl = "http://127.0.0.1:8080",
    [string]$CadUrl = "http://127.0.0.1:9000",
    [string]$Username = "admin",
    [string]$Password = "admin123",
    [int]$PollSeconds = 90
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"

& (Join-Path $PSScriptRoot "test-health.ps1") -BackendUrl $BackendUrl -CadUrl $CadUrl -NoFrontend | Out-Host
& $python (Join-Path $root "tools\run_dataset_factory_e2e.py") `
    --base-url $BackendUrl `
    --username $Username `
    --password $Password `
    --poll-seconds $PollSeconds
exit $LASTEXITCODE
```

- [ ] **Step 5: Run helper tests and local live E2E**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_run_dataset_factory_e2e.py -q
.\deploy\run-dataset-factory-e2e.ps1
```

Expected:

- helper tests pass;
- V1 has zero issues;
- V2 has one revision-record issue;
- version comparison reports two added circles;
- Markdown and JSON artifacts are written.

- [ ] **Step 6: Add CI live gate**

In `.github/workflows/ci.yml`, after complex scenarios:

```yaml
      - name: Run dataset factory version-pair E2E
        run: python tools/run_dataset_factory_e2e.py
```

- [ ] **Step 7: Add MVP acceptance step**

In `deploy/run-mvp-acceptance.ps1`, after complex scenarios:

```powershell
Invoke-AcceptanceStep "Run dataset factory version pair" `
    ".\deploy\run-dataset-factory-e2e.ps1" {
        & (Join-Path $PSScriptRoot "run-dataset-factory-e2e.ps1") `
            -BackendUrl $backendUrl `
            -CadUrl $cadUrl `
            -Username $Username `
            -Password $Password | Out-Host
    }
```

Add the latest `.run/dataset-factory-e2e/*.md` and `.json` to acceptance artifacts.

- [ ] **Step 8: Commit**

```powershell
git add tools/run_dataset_factory_e2e.py tools/tests/test_run_dataset_factory_e2e.py deploy/run-dataset-factory-e2e.ps1 deploy/run-mvp-acceptance.ps1 .github/workflows/ci.yml
git commit -m "test: verify generated revision pair end to end"
```

## Task 8: Documentation, Full Verification, and Progress Update

**Files:**

- Modify: `docs/datasets/specification.md`
- Modify: `docs/quality/verification.md`
- Modify: `docs/architecture/overview.md`
- Modify: `datasets/README.md`
- Modify: `README.md`

- [ ] **Step 1: Update dataset documentation**

Document:

- `datasets/factory/` inputs and outputs;
- AI candidate versus trusted deterministic generation;
- scenario Schema and semantic validation;
- V1/V2 version-pair expectations;
- why synthetic pass rates are not real-world accuracy;
- generated artifacts and commands.

Required command block:

```powershell
.\.venv\Scripts\python.exe tools\generate_dataset_factory.py
.\.venv\Scripts\python.exe tools\validate_dataset_factory.py
node tools\check_dxf_viewer_dataset.mjs datasets\factory\manifest.json
.\deploy\run-dataset-factory-e2e.ps1
```

- [ ] **Step 2: Update architecture documentation**

Add this data flow:

```text
Current DrawingVersion
  -> PreviousVersionReviewContextService
  -> previous successful DrawingVersion + parsed entities
  -> RuleEngine material signature comparison
  -> REVISION_BLOCK current-version lookup
  -> ReviewIssue + evidence chain
```

Explicitly state:

- first version does not trigger the rule;
- failed or later versions are ignored as previous context;
- title and revision-table-only changes are excluded from material signatures;
- this rule checks traceability, not engineering correctness of the change.

- [ ] **Step 3: Run all static tests**

Run:

```powershell
.\.venv\Scripts\python.exe tools\generate_dataset_factory.py
.\.venv\Scripts\python.exe tools\validate_dataset_factory.py
.\.venv\Scripts\python.exe tools\check_complex_dxf_dataset.py
node tools\check_dxf_viewer_dataset.mjs
node tools\check_dxf_viewer_dataset.mjs datasets\factory\manifest.json
.\.venv\Scripts\python.exe tools\check_rule_golden_coverage.py
.\.venv\Scripts\python.exe -m pytest cad_worker\tests ocr_worker\tests vision_worker\tests tools\tests -q
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml test -q
Push-Location frontend-vue
npm run build
Pop-Location
```

Expected: all pass. The existing large `dxf-viewer` chunk warning is acceptable if no new build error appears.

- [ ] **Step 4: Run complete live acceptance**

Run:

```powershell
.\deploy\run-mvp-acceptance.ps1
```

Expected:

- golden rule E2E passes;
- complex scenarios pass;
- factory version pair passes;
- demo walkthrough passes;
- official WebGL smoke passes;
- issue-focus smoke passes;
- retry E2E passes;
- release preflight passes;
- final status is `PASS`.

- [ ] **Step 5: Inspect repository state and generated artifacts**

Run:

```powershell
git status --short
git diff --check
Get-ChildItem .run\dataset-factory-e2e -File | Sort-Object LastWriteTime -Descending | Select-Object -First 2
Get-ChildItem .run\mvp-acceptance -File | Sort-Object LastWriteTime -Descending | Select-Object -First 2
```

Expected:

- no untracked runtime files outside ignored `.run/`;
- no whitespace errors;
- latest factory and MVP artifacts exist.

- [ ] **Step 6: Commit documentation and acceptance record**

```powershell
git add README.md datasets/README.md docs/datasets/specification.md docs/quality/verification.md docs/architecture/overview.md
git commit -m "docs: document generated CAD validation"
```

- [ ] **Step 7: Report progress without changing historical percentages**

After successful full acceptance, report:

- 稳住 MVP: `100%`
- 扩充 DXF/DWG 样例: `100%`, with the factory now adding reproducible version-pair coverage
- 完善规则库: raise from `78%` to `82%`
- 前端体验: remain `75%`

Also state the remaining data limitation: there is still no legal, manually reviewed real shipyard drawing test set, so no real-world rule or YOLO accuracy claim is allowed.
