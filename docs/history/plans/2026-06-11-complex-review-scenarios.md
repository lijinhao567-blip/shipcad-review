# Complex Review Scenarios Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a full review workflow regression gate for the three complex synthetic ship DXF fixtures.

**Architecture:** Keep isolated rule golden cases unchanged and add a separate scenario manifest that reuses `tools/run_golden_e2e.py`. A focused PowerShell wrapper runs the scenarios against an existing stack, and the MVP acceptance runner records the new gate as its own step.

**Tech Stack:** Python 3, Java/Spring Boot REST API, CAD Worker/ezdxf, PowerShell, pytest.

---

### Task 1: Scenario Runner Contract

**Files:**
- Create: `tools/tests/test_run_complex_review_script.py`
- Create: `deploy/run-complex-review-e2e.ps1`

- [ ] **Step 1: Write the failing script contract test**

Assert that the wrapper checks health, invokes `tools/run_golden_e2e.py`, passes `datasets/scenarios/expected.json` through `--manifest`, and preserves `--keep-going`.

- [ ] **Step 2: Run the test to verify RED**

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_run_complex_review_script.py -q
```

Expected: fail because `deploy/run-complex-review-e2e.ps1` does not exist.

- [ ] **Step 3: Implement the wrapper**

Accept backend URL, CAD URL, credentials, and poll timeout. Run `deploy/test-health.ps1 -NoFrontend`, then invoke `tools/run_golden_e2e.py` with the scenario manifest.

- [ ] **Step 4: Run the test to verify GREEN**

Expected: one passing test.

### Task 2: Complex Scenario Manifest

**Files:**
- Create: `datasets/scenarios/expected.json`
- Create: `datasets/scenarios/README.md`

- [ ] **Step 1: Add the three scenario cases**

Reference the parser fixtures with `../parser/cases/<name>.dxf`. Copy their minimum parser contracts and initially declare the expected deterministic rule outcomes.

- [ ] **Step 2: Run the scenarios against the local stack**

```powershell
.\deploy\start-dev.ps1 -NoFrontend -WaitSeconds 120
.\deploy\run-complex-review-e2e.ps1
.\deploy\stop-dev.ps1
```

Expected: all three cases pass. If a case fails, inspect the actual rule codes and fixture intent; fix a genuine rule defect or correct an inaccurate scenario expectation, but do not loosen matching with `allowUnexpectedRuleCodes`.

### Task 3: MVP Acceptance Integration

**Files:**
- Modify: `tools/tests/test_run_mvp_acceptance_script.py`
- Modify: `deploy/run-mvp-acceptance.ps1`

- [ ] **Step 1: Add a failing acceptance-script assertion**

Require a `Run complex review scenarios` step that invokes `run-complex-review-e2e.ps1`.

- [ ] **Step 2: Run the test to verify RED**

Expected: fail because the acceptance runner has no complex scenario step.

- [ ] **Step 3: Add the scenario step**

Run it immediately after `Run rule golden E2E`, passing the active backend/CAD URLs and credentials.

- [ ] **Step 4: Run script tests to verify GREEN**

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_run_complex_review_script.py tools\tests\test_run_mvp_acceptance_script.py -q
```

### Task 4: Documentation And Verification

**Files:**
- Modify: `datasets/README.md`
- Modify: `docs/datasets/specification.md`
- Modify: `docs/quality/verification.md`
- Modify: `docs/quality/mvp-acceptance.md`
- Modify: `README.md`

- [ ] **Step 1: Document the separate scenario truth boundary**

Explain that complex scenarios verify combined behavior but do not claim classification-society compliance.

- [ ] **Step 2: Run static verification**

```powershell
.\.venv\Scripts\python.exe -m pytest cad_worker\tests tools\tests -q
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml test -q
cd frontend-vue
npm run build
```

- [ ] **Step 3: Commit**

```powershell
git add deploy datasets docs README.md tools
git commit -m "test: add complex review scenarios"
```

- [ ] **Step 4: Run committed-state MVP acceptance**

```powershell
.\deploy\run-mvp-acceptance.ps1 -WaitSeconds 240
```

Expected: PASS with a named complex scenario step and all three scenario cases passing.
