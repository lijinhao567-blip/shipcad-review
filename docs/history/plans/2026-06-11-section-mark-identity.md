# Section Mark Identity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Validate a non-empty section identifier on each `SECTION_MARK` instance using controlled tag aliases and exact CAD parent-handle association.

**Architecture:** Generalize the existing weld-symbol ownership logic into a deterministic helper in `BaseReviewRule`, then register a dedicated section-mark rule using normalized tag aliases. Preserve conservative behavior for legacy parsed records without parent handles.

**Tech Stack:** Java 17, Spring Boot, Easy Rules, JUnit 5, AssertJ, Python, ezdxf, golden API E2E.

---

### Task 1: Rule Behavior Tests

**Files:**
- Modify: `backend-spring/src/test/java/com/shipcad/review/service/RuleEngineTest.java`

- [ ] **Step 1: Add a mixed-instance failing test**

Create two `SECTION_MARK` inserts with different CAD handles. Attach a non-empty `SEC_ID` attribute to only the first through `geometry.parentHandle`. Assert exactly one `SECTION_MARK_ID_REQUIRED` issue references the second insert.

- [ ] **Step 2: Run the test**

```powershell
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml -Dtest=RuleEngineTest#flagsOnlySectionMarkWithoutMatchingIdentifier test -q
```

Expected: failure because the rule is not registered.

- [ ] **Step 3: Add an alias acceptance test**

Attach `SECTION_NO` to a section mark and assert no issue is generated.

### Task 2: Shared Ownership Helper And Rule

**Files:**
- Modify: `backend-spring/src/main/java/com/shipcad/review/service/RuleEngine.java`

- [ ] **Step 1: Add tag normalization**

Normalize attribute tags by removing non-alphanumeric characters and converting to uppercase.

- [ ] **Step 2: Extract ownership matching**

Add a helper that returns block references missing a populated accepted attribute. Use parent handles when present and the conservative version-level fallback otherwise.

- [ ] **Step 3: Refactor weld validation**

Make `WELD_SYMBOL_CODE_REQUIRED` call the shared helper with block token `WELD_SYMBOL` and alias `WELD_CODE`.

- [ ] **Step 4: Implement section-mark validation**

Register `SECTION_MARK_ID_REQUIRED` after the weld rule. Use block token `SECTION_MARK` and aliases `SEC_ID`, `SECTION_ID`, `SEC_NO`, and `SECTION_NO`.

- [ ] **Step 5: Run all rule tests**

```powershell
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml -Dtest=RuleEngineTest test -q
```

Expected: all rule tests pass.

### Task 3: Default Rule And Golden Dataset

**Files:**
- Modify: `backend-spring/src/main/java/com/shipcad/review/config/DataInitializer.java`
- Modify: `tools/generate_golden_dataset.py`
- Modify: `datasets/rules/expected.json`
- Create: `datasets/rules/cases/section_mark_missing_id.dxf`

- [ ] **Step 1: Seed the knowledge clause and rule**

Add a section-mark traceability clause and a medium-severity `SECTION_MARK_ID_REQUIRED` rule.

- [ ] **Step 2: Generate a mixed section-mark DXF**

Create `SECTION_MARK` with a `SEC_ID` attribute definition. Insert two references on `SYM-SECTION`; populate only the first.

- [ ] **Step 3: Add strict expected evidence**

Require one issue, `entityRef`, `missingOwnedAttributeTag: SEC_ID`, and `requireMatchedSibling: true`.

- [ ] **Step 4: Regenerate and check coverage**

```powershell
.\.venv\Scripts\python.exe tools\generate_golden_dataset.py
.\.venv\Scripts\python.exe tools\check_rule_golden_coverage.py
```

Expected: 18 rules covered by 19 cases.

### Task 4: Documentation And Verification

**Files:**
- Modify: `datasets/README.md`
- Modify: `docs/datasets/specification.md`
- Modify: `docs/quality/verification.md`
- Modify: `docs/quality/mvp-acceptance.md`

- [ ] **Step 1: Document aliases and ownership behavior**

Record the accepted aliases, normalization rule, exact parent-handle association, and legacy fallback.

- [ ] **Step 2: Run static verification**

Run all backend tests, CAD Worker tests, tool tests, frontend build, coverage checker, and release preflight.

- [ ] **Step 3: Run live golden E2E**

Expected: all 19 cases pass, including strict owned-attribute evidence for section marks.

- [ ] **Step 4: Commit and run full MVP acceptance**

Commit with:

```powershell
git commit -m "feat: validate section mark identity"
```

Expected: the complete MVP acceptance runner passes from the committed state.
