# CAD Attribute Parent Handle Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Associate parsed block attributes with their exact DXF block-reference instance and use that relationship for per-symbol weld-code validation.

**Architecture:** Extend the existing worker geometry payload with `parentHandle`; keep persistence schema unchanged because `WorkerEntity.geometry` is already serialized into `ParsedEntity.rawJson`. Upgrade the rule to use exact handles when available and preserve the current conservative behavior for legacy records.

**Tech Stack:** Python, ezdxf, pytest, Java 17, Spring Boot, Easy Rules, JUnit 5, AssertJ.

---

### Task 1: CAD Worker Parent Handle

**Files:**
- Modify: `cad_worker/tests/test_parser.py`
- Modify: `cad_worker/app/parser.py`

- [ ] **Step 1: Write the failing parser assertion**

Add an assertion to `test_parse_dimension_and_insert_attributes`:

```python
block_reference = next(entity for entity in parsed["entities"] if entity["entityType"] == "INSERT")
assert attribute["geometry"]["parentHandle"] == block_reference["handle"]
```

- [ ] **Step 2: Verify the parser test fails**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest cad_worker\tests\test_parser.py::test_parse_dimension_and_insert_attributes -q
```

Expected: failure because `parentHandle` is absent.

- [ ] **Step 3: Pass the parent handle through normalization**

Read the owning insert handle in `_entity_records`, pass it to `_entity_record`, and add it only to `ATTRIB` geometry:

```python
parent_handle = getattr(entity.dxf, "handle", "") or ""
records.append(_entity_record(attrib, parent_block_name=block_name, parent_handle=parent_handle))
```

- [ ] **Step 4: Verify parser tests pass**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest cad_worker\tests -q
```

Expected: all CAD Worker tests pass.

### Task 2: Per-Instance Weld Rule

**Files:**
- Modify: `backend-spring/src/test/java/com/shipcad/review/service/RuleEngineTest.java`
- Modify: `backend-spring/src/main/java/com/shipcad/review/service/RuleEngine.java`

- [ ] **Step 1: Write a failing mixed-symbol test**

Create two `WELD_SYMBOL` entities with different `cadHandle` values and one populated `WELD_CODE` attribute whose `geometry.parentHandle` matches only the first symbol. Assert the rule returns one issue referencing the second symbol.

- [ ] **Step 2: Verify the rule test fails**

Run the specific Maven test and confirm the existing version-level implementation returns zero issues.

- [ ] **Step 3: Implement exact matching with legacy fallback**

Read `parentHandle` through the existing geometry JSON helper. When any weld-code attribute has a parent handle, match each symbol by `cadHandle`; otherwise use the legacy version-level check.

- [ ] **Step 4: Verify all rule tests pass**

Run:

```powershell
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml -Dtest=RuleEngineTest test -q
```

Expected: all rule engine tests pass.

### Task 3: Golden Dataset And Documentation

**Files:**
- Modify: `tools/generate_golden_dataset.py`
- Modify: `datasets/rules/expected.json`
- Modify: `datasets/rules/cases/weld_symbol_missing_code.dxf`
- Modify: `docs/datasets/specification.md`
- Modify: `docs/quality/verification.md`
- Modify: `cad_worker/README.md`

- [ ] **Step 1: Make the weld sample contain two symbol instances**

Give one symbol a valid `WELD_CODE` and leave the second without an attribute. Keep the expected issue count at one and require entity evidence.

- [ ] **Step 2: Regenerate and check rule coverage**

Run:

```powershell
.\.venv\Scripts\python.exe tools\generate_golden_dataset.py
.\.venv\Scripts\python.exe tools\check_rule_golden_coverage.py
```

Expected: 17 rules covered by 18 cases.

- [ ] **Step 3: Update contract documentation**

Document `geometry.parentHandle`, strict per-instance behavior, and the legacy fallback.

### Task 4: Full Verification And Commit

**Files:**
- Verify all modified files.

- [ ] **Step 1: Run static test suites**

Run backend tests, CAD Worker tests, tool tests, and the frontend production build.

- [ ] **Step 2: Run live golden E2E**

Start the development stack and run all 18 golden cases.

- [ ] **Step 3: Run release preflight and full MVP acceptance**

Expected: all acceptance steps pass and the worktree contains no untracked runtime artifacts.

- [ ] **Step 4: Commit**

```powershell
git commit -m "feat: associate CAD block attributes"
```
