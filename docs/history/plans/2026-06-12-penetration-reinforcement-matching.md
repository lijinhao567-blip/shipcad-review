# Penetration Reinforcement Matching Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace drawing-level reinforcement presence checks with conservative per-penetration CAD geometry matching and prove the behavior with unit and live golden E2E tests.

**Architecture:** Keep the existing Easy Rules registration and evidence contract unchanged. `PenetrationReinforcementRule` will extract normalized center/radius/bounds data from `ParsedEntity.rawJson`, match each penetration only against spatially associated `REINF-*`/`DOUBLER` entities, and emit one issue per confidently unmatched penetration. The golden runner will gain a small geometry-center assertion so the live test proves that the issue references the unreinforced opening rather than merely any opening.

**Tech Stack:** Java 17, Spring Boot, Easy Rules, Jackson, JUnit 5, AssertJ, Python 3, ezdxf, pytest, live REST E2E.

---

## File Map

- `backend-spring/src/main/java/com/shipcad/review/service/RuleEngine.java`: implement geometry extraction and per-instance reinforcement matching.
- `backend-spring/src/test/java/com/shipcad/review/service/RuleEngineTest.java`: define rule behavior for mixed, distant, enclosing, unknown-geometry, and legacy cases.
- `tools/generate_golden_dataset.py`: generate a mixed two-penetration fixture with only one reinforcement ring.
- `tools/tests/test_generate_golden_dataset.py`: verify the generated fixture contains the intended controlled geometry.
- `datasets/rules/cases/penetration_partial_reinforcement.dxf`: generated deterministic golden input.
- `datasets/rules/expected.json`: declare exact issue count and expected unreinforced center.
- `tools/run_golden_e2e.py`: validate the referenced issue entity has the declared CAD center.
- `docs/datasets/specification.md`, `docs/architecture/evidence-model.md`, `docs/quality/verification.md`, `docs/quality/mvp-acceptance.md`: record the upgraded semantics and final evidence.

### Task 1: Rule Behavior Tests

**Files:**
- Modify: `backend-spring/src/test/java/com/shipcad/review/service/RuleEngineTest.java`

- [ ] **Step 1: Add a geometry helper for test entities**

Add a helper that creates parsed circle entities with the same shape emitted by CAD Worker:

```java
private ParsedEntity circle(String id, String layer, double x, double y, double radius) {
    ParsedEntity entity = entity(
            id,
            "CIRCLE",
            layer,
            "",
            "",
            "{\"geometry\":{\"kind\":\"circle\",\"center\":[" + x + "," + y + "],\"radius\":" + radius
                    + ",\"bounds\":{\"minX\":" + (x - radius) + ",\"minY\":" + (y - radius)
                    + ",\"maxX\":" + (x + radius) + ",\"maxY\":" + (y + radius) + "}}}"
    );
    entity.x = x;
    entity.y = y;
    return entity;
}
```

- [ ] **Step 2: Write the mixed-instance failing test**

Create `reportsOnlyThePenetrationWithoutSpatiallyMatchedReinforcement`. Use penetrations at `(20, 20)` and `(80, 20)`, plus a reinforcement circle at `(20, 20)` with a larger radius. Assert exactly one issue and `entityRef == "entity_penetration_unmatched"`.

- [ ] **Step 3: Add geometry edge-case tests**

Add tests proving:

- a reinforcement circle at a distant center does not match;
- a larger concentric circle does match;
- a rectangular `geometry.bounds` enclosing the penetration matches;
- an existing reinforcement entity with unusable `{}` geometry suppresses a definitive missing-reinforcement claim;
- the existing no-reinforcement legacy test remains valid.

- [ ] **Step 4: Run the focused test and verify RED**

Run:

```powershell
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml -Dtest=RuleEngineTest#reportsOnlyThePenetrationWithoutSpatiallyMatchedReinforcement test -q
```

Expected: FAIL because the current drawing-level rule sees one reinforcement entity and returns no issue.

### Task 2: Conservative Geometry Matching

**Files:**
- Modify: `backend-spring/src/main/java/com/shipcad/review/service/RuleEngine.java`
- Test: `backend-spring/src/test/java/com/shipcad/review/service/RuleEngineTest.java`

- [ ] **Step 1: Add normalized geometry records**

Inside `PenetrationReinforcementRule`, add private records for a point, bounds, and entity geometry. Parse `geometry.center`, `geometry.radius`, and `geometry.bounds` from `rawJson`; use entity `x/y` only as a center fallback.

- [ ] **Step 2: Replace drawing-level condition**

Replace `firstPenetrationEntity` and `hasReinforcementEvidence` with:

```java
private List<ParsedEntity> unmatchedPenetrations(Facts facts)
```

The method must:

- collect penetration and reinforcement candidates by layer;
- return every geometrically reliable penetration with no matching usable reinforcement geometry;
- return no issues when reinforcement candidates exist but all their geometry is unusable;
- retain one compatibility issue when no reinforcement candidate exists and all penetration geometry is unusable.

- [ ] **Step 3: Implement matching predicates**

For two circles, match only when:

```text
centerDistance <= max(0.5, penetrationRadius * 0.10)
reinforcementRadius > penetrationRadius
```

For bounds, match only when reinforcement bounds enclose the full penetration bounds and extend beyond them by a positive epsilon. Do not match solely because another reinforcement exists elsewhere on the drawing.

- [ ] **Step 4: Emit one issue per unmatched opening**

Iterate over `unmatchedPenetrations(facts)` in the action. Keep `layerName` and `entityRef` on the penetration and change the description to state that no spatially associated reinforcement CAD evidence was found.

- [ ] **Step 5: Run all rule tests**

Run:

```powershell
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml -Dtest=RuleEngineTest test -q
```

Expected: PASS.

- [ ] **Step 6: Commit the rule change**

```powershell
git add backend-spring/src/main/java/com/shipcad/review/service/RuleEngine.java backend-spring/src/test/java/com/shipcad/review/service/RuleEngineTest.java
git commit -m "feat: match penetration reinforcement by geometry"
```

### Task 3: Mixed Golden Fixture

**Files:**
- Modify: `tools/generate_golden_dataset.py`
- Create: `tools/tests/test_generate_golden_dataset.py`
- Create: `datasets/rules/cases/penetration_partial_reinforcement.dxf`
- Modify: `datasets/rules/expected.json`

- [ ] **Step 1: Write the generator test**

Generate `penetration_partial_reinforcement` into a temporary path, parse it with `cad_worker.app.parser.parse_dxf`, and assert:

- two `CIRCLE` entities on `PIPE-PENETRATION`;
- one `CIRCLE` entity on `REINF-DOUBLER`;
- the reinforcement center equals the first penetration center;
- the second penetration center is `[95.0, 42.0]`.

- [ ] **Step 2: Run the generator test and verify RED**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_generate_golden_dataset.py -q
```

Expected: FAIL because the case and builder do not exist.

- [ ] **Step 3: Implement the deterministic fixture**

Add `build_penetration_partial_reinforcement` using:

- penetration circles at `(45, 42)` and `(95, 42)`, radius `8`;
- one reinforcement circle at `(45, 42)`, radius `13`, on `REINF-DOUBLER`;
- centerlines and labels on accepted layers;
- the existing standard title, geometry, and dimension.

Register a `Case` whose only expected rule is `PENETRATION_REINFORCEMENT_REQUIRED`.

- [ ] **Step 4: Add strict expected evidence**

Declare:

```json
"expectedEvidence": {
  "PENETRATION_REINFORCEMENT_REQUIRED": {
    "layerName": "PIPE-PENETRATION",
    "requireEntityRef": true,
    "geometryCenter": [95.0, 42.0]
  }
}
```

- [ ] **Step 5: Generate and validate**

Run:

```powershell
.\.venv\Scripts\python.exe tools\generate_golden_dataset.py
.\.venv\Scripts\python.exe -m pytest tools\tests\test_generate_golden_dataset.py -q
.\.venv\Scripts\python.exe tools\check_rule_golden_coverage.py
```

Expected: generator test passes and coverage reports 18 rules covered by 20 cases.

### Task 4: Live Entity Geometry Assertion

**Files:**
- Modify: `tools/run_golden_e2e.py`
- Create: `tools/tests/test_run_golden_e2e.py`

- [ ] **Step 1: Add a focused unit test for geometry-center comparison**

Extract a small helper that reads `entity["geometry"]["center"]` and compares both coordinates with an absolute tolerance of `1e-6`. Test both a matching center and a mismatch that raises `AssertionError`.

- [ ] **Step 2: Run the focused test and verify RED**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_run_golden_e2e.py -q
```

Expected: FAIL because the helper is not implemented.

- [ ] **Step 3: Enforce `geometryCenter` in evidence assertions**

When an expected evidence object includes `geometryCenter`, verify that the issue's referenced parsed entity has the same two CAD coordinates. Keep existing layer, entity, owned-attribute, and evidence-type checks unchanged.

- [ ] **Step 4: Run tool tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests -q
```

Expected: PASS.

- [ ] **Step 5: Commit the dataset and E2E contract**

```powershell
git add tools/generate_golden_dataset.py tools/run_golden_e2e.py tools/tests/test_generate_golden_dataset.py tools/tests/test_run_golden_e2e.py datasets/rules/cases/penetration_partial_reinforcement.dxf datasets/rules/expected.json
git commit -m "test: verify partial penetration reinforcement"
```

### Task 5: Documentation And Full Acceptance

**Files:**
- Modify: `docs/datasets/specification.md`
- Modify: `docs/architecture/evidence-model.md`
- Modify: `docs/quality/verification.md`
- Modify: `docs/quality/mvp-acceptance.md`

- [ ] **Step 1: Update rule semantics**

Document that `PENETRATION_REINFORCEMENT_REQUIRED` is now per-instance and geometry-based, including conservative behavior for unusable legacy geometry. State explicitly that this is CAD evidence association, not classification-society reinforcement calculation.

- [ ] **Step 2: Run static verification**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest cad_worker\tests tools\tests -q
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml test -q
Push-Location frontend-vue
npm run build
Pop-Location
.\.venv\Scripts\python.exe tools\check_rule_golden_coverage.py
```

Expected: all commands pass and coverage reports 20 cases.

- [ ] **Step 3: Commit documentation**

```powershell
git add docs/datasets/specification.md docs/architecture/evidence-model.md docs/quality/verification.md docs/quality/mvp-acceptance.md
git commit -m "docs: record per-penetration reinforcement review"
```

- [ ] **Step 4: Run committed-state MVP acceptance**

Run:

```powershell
.\deploy\run-mvp-acceptance.ps1 -WaitSeconds 240
```

Expected: 20/20 rule golden cases, 4/4 complex scenarios, WebGL preview smoke, issue-focus smoke, retry E2E, and release preflight all pass.

- [ ] **Step 5: Verify clean shutdown and repository state**

Confirm:

- `git status --short` is empty;
- ports `5173`, `8080`, and `9000` have no remaining listeners;
- the newest `.run/mvp-acceptance/*.md` reports `Status: PASS`.
