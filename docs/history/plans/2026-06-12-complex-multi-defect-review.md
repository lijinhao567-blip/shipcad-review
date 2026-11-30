# Complex Multi-Defect Review Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a generated complex bulkhead DXF that produces five independently located deterministic review issues in one task.

**Architecture:** Extend the existing complex DXF generator with optional defect injection while preserving the clean bulkhead fixture. Register the defective variant in the parser manifest and complex scenario manifest, then reuse the existing strict live E2E runner.

**Tech Stack:** Python 3, ezdxf, pytest, Spring Boot review API, PowerShell acceptance scripts.

---

### Task 1: Defect Injection Contract

**Files:**
- Modify: `tools/tests/test_generate_complex_dxf_dataset.py`
- Modify: `tools/generate_complex_dxf_dataset.py`

- [ ] **Step 1: Write a failing generator test**

Generate the defective bulkhead variant and assert:

- one placeholder text;
- one dimension outside `DIM-*`;
- one symbol `INSERT` outside `SYM-*`;
- one `WELD_SYMBOL` without a matching populated `WELD_CODE`;
- one `SECTION_MARK` without a matching populated section identifier;
- at least one valid sibling for each ownership rule.

- [ ] **Step 2: Run the focused test**

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_generate_complex_dxf_dataset.py::test_multi_defect_bulkhead_scenario_has_five_independent_defects -q
```

Expected: fail because the generator has no defective variant.

- [ ] **Step 3: Add optional helper parameters**

Allow dimension, weld-symbol and section-mark helpers to choose layer and whether to create their owned attribute. Keep defaults identical to current clean fixtures.

- [ ] **Step 4: Generate the defective variant**

Add `bulkhead_multi_defect_review.dxf` as a fourth `ParserCase`, using the same bulkhead layout with the five controlled defects.

- [ ] **Step 5: Run generator tests**

Expected: all generator tests pass.

### Task 2: Strict Scenario Expectations

**Files:**
- Modify: `datasets/scenarios/expected.json`
- Modify: `datasets/scenarios/README.md`

- [ ] **Step 1: Add the strict scenario case**

Require exactly five issues and the five declared rule codes. Add per-rule `expectedEvidence` with expected layers and required entity references. Use owned-attribute checks for weld and section rules.

- [ ] **Step 2: Regenerate and validate the parser dataset**

```powershell
.\.venv\Scripts\python.exe tools\generate_complex_dxf_dataset.py
.\.venv\Scripts\python.exe tools\check_complex_dxf_dataset.py
node tools\check_dxf_viewer_dataset.mjs
```

Expected: four parser samples validate.

- [ ] **Step 3: Run live complex review scenarios**

```powershell
.\deploy\start-dev.ps1 -NoFrontend -WaitSeconds 120
.\deploy\run-complex-review-e2e.ps1 -PollSeconds 120
.\deploy\stop-dev.ps1
```

Expected: four of four scenarios pass; the defective case reports exactly five issues.

### Task 3: Documentation And Completion

**Files:**
- Modify: `README.md`
- Modify: `datasets/README.md`
- Modify: `docs/datasets/specification.md`
- Modify: `docs/quality/verification.md`
- Modify: `docs/quality/mvp-acceptance.md`

- [ ] **Step 1: Record the multi-defect scenario**

Document the five defects and explain that this verifies combined deterministic behavior, not classification-society completeness.

- [ ] **Step 2: Run full static verification**

```powershell
.\.venv\Scripts\python.exe -m pytest cad_worker\tests tools\tests -q
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml test -q
cd frontend-vue
npm run build
```

- [ ] **Step 3: Commit**

```powershell
git commit -m "test: add complex multi-defect review"
```

- [ ] **Step 4: Run full committed-state acceptance**

```powershell
.\deploy\run-mvp-acceptance.ps1 -WaitSeconds 240
```

Expected: PASS with 19 isolated rule cases and four complex scenarios.
