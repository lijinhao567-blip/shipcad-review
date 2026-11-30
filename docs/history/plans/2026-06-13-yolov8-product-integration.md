# YOLOv8 Product Evidence Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Carry validated real-model detections through Spring Boot, the evidence store, deterministic rules, reports, and the Vue review workspace, then prove the path with a live end-to-end test.

**Architecture:** Extend the existing Vision Worker DTO instead of creating a second endpoint. Spring Boot validates the worker response defensively, preserves model/full-or-tile metadata in `YOLO_SYMBOL` evidence, reuses the existing raster-to-CAD transform, and lets existing or new explicit rules consume that evidence. The frontend presents provenance and focuses the mapped CAD region without treating confidence as a compliance verdict.

**Tech Stack:** Spring Boot 3, Java 17, Jackson, Easy Rules, Vue 3, TypeScript, Node test runner, Python E2E tooling.

---

## Preconditions

- Complete the dataset, training, and dual-path inference plans.
- `models/shipcad-yolov8n-phase1.pt` exists locally and is not tracked.
- CAD Worker, Vision Worker, backend, and frontend can run locally.

## File Map

- Modify `backend-spring/src/main/java/com/shipcad/review/dto/ApiDtos.java`: extended Vision response records.
- Modify `backend-spring/src/main/java/com/shipcad/review/service/VisionWorkerClient.java`: safe upstream errors.
- Create `backend-spring/src/main/java/com/shipcad/review/service/VisionDetectionValidator.java`: defensive response validation.
- Create `backend-spring/src/test/java/com/shipcad/review/service/VisionDetectionValidatorTest.java`.
- Create `backend-spring/src/test/java/com/shipcad/review/service/VisionWorkerClientTest.java`.
- Modify `backend-spring/src/main/java/com/shipcad/review/service/ReviewPlatformService.java`: evidence payload and audit metadata.
- Modify `backend-spring/src/test/java/com/shipcad/review/service/ReviewPlatformServiceTest.java`.
- Modify `tools/run_golden_e2e.py`: migrate deterministic Mock Vision responses.
- Modify `tools/run_multimodal_evidence_e2e.py`: migrate multimodal Mock Vision responses.
- Modify `tools/tests/test_run_golden_e2e.py`: assert the new mock contract.
- Modify `backend-spring/src/main/java/com/shipcad/review/service/ReviewReportBuilder.java`.
- Modify `backend-spring/src/test/java/com/shipcad/review/service/ReviewReportBuilderTest.java`.
- Create `frontend-vue/src/evidencePresentation.ts`: safe visual-evidence payload parsing.
- Create `frontend-vue/tests/evidencePresentation.test.ts`.
- Modify `frontend-vue/src/App.vue`.
- Modify `frontend-vue/package.json`.
- Create `tools/generate_real_vision_e2e_fixture.py`.
- Create `tools/run_real_vision_e2e.py`.
- Create `tools/tests/test_run_real_vision_e2e.py`.
- Modify `docs/architecture/overview.md`, `docs/quality/verification.md`, `docs/guides/user-guide.md`, and `README.md`.

### Task 1: Extend And Validate The Vision Worker Contract

**Files:**
- Modify: `backend-spring/src/main/java/com/shipcad/review/dto/ApiDtos.java`
- Modify: `backend-spring/src/main/java/com/shipcad/review/service/VisionWorkerClient.java`
- Create: `backend-spring/src/main/java/com/shipcad/review/service/VisionDetectionValidator.java`
- Test: `backend-spring/src/test/java/com/shipcad/review/service/VisionDetectionValidatorTest.java`
- Test: `backend-spring/src/test/java/com/shipcad/review/service/VisionWorkerClientTest.java`

- [ ] **Step 1: Write response validation tests**

```java
class VisionDetectionValidatorTest {
    private final VisionDetectionValidator validator = new VisionDetectionValidator();

    @Test
    void acceptsPhaseOneTileDetection() {
        VisionDetectionResponse response = new VisionDetectionResponse(
                List.of(new VisionDetection(
                        0, "welding_symbol", 0.82, List.of(10.0, 20.0, 30.0, 40.0),
                        "tile", new VisionTile(0, 0, 1024, 1024)
                )),
                1600, 1200, "ultralytics-yolov8",
                new VisionModelMetadata(
                        "shipcad-yolov8n-phase1",
                        "a".repeat(64),
                        List.of("welding_symbol", "section_marker", "title_block", "revision_block")
                ),
                new VisionInferenceMetadata(1024, 1024, 0.2, 0.5)
        );

        assertThat(validator.validate(response)).isSameAs(response);
    }

    @Test
    void rejectsClassNameMismatch() {
        VisionDetectionResponse response = validResponseWith(
                new VisionDetection(0, "section_marker", 0.82, List.of(10.0, 20.0, 30.0, 40.0), "tile",
                        new VisionTile(0, 0, 1024, 1024))
        );

        assertThatThrownBy(() -> validator.validate(response))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("class map");
    }

    @Test
    void rejectsOutOfImageBounds() {
        VisionDetectionResponse response = validResponseWith(
                new VisionDetection(2, "title_block", 0.9, List.of(10.0, 20.0, 1700.0, 40.0), "full", null)
        );

        assertThatThrownBy(() -> validator.validate(response))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("bounds");
    }
}
```

- [ ] **Step 2: Run the test and confirm compilation fails**

Run:

```powershell
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml `
  -Dtest=VisionDetectionValidatorTest test -q
```

Expected: compilation fails because the new records and validator do not exist.

- [ ] **Step 3: Extend DTO records**

```java
public record VisionDetectionResponse(
        List<VisionDetection> detections,
        Integer imageWidth,
        Integer imageHeight,
        String engine,
        VisionModelMetadata model,
        VisionInferenceMetadata inference
) {
}

public record VisionDetection(
        Integer classId,
        String className,
        Double confidence,
        List<Double> xyxy,
        String inferencePath,
        VisionTile tile
) {
}

public record VisionTile(Integer x, Integer y, Integer width, Integer height) {
}

public record VisionModelMetadata(String modelId, String sha256, List<String> classNames) {
}

public record VisionInferenceMetadata(
        Integer tileWidth,
        Integer tileHeight,
        Double tileOverlap,
        Double nmsIou
) {
}
```

- [ ] **Step 4: Implement defensive validation**

`VisionDetectionValidator` must enforce:

```java
private static final List<String> PHASE_ONE_CLASSES = List.of(
        "welding_symbol",
        "section_marker",
        "title_block",
        "revision_block"
);
```

Validation rules:

- non-null positive image dimensions;
- engine exactly `ultralytics-yolov8`;
- model ID nonblank;
- model hash matches `[0-9a-f]{64}`;
- class names exactly equal `PHASE_ONE_CLASSES`;
- class ID between `0` and `3`;
- class name equals the taxonomy entry at class ID;
- finite confidence in `[0, 1]`;
- exactly four finite coordinates with positive area inside image bounds;
- `full` allowed only for class IDs `2` and `3` and requires `tile == null`;
- `tile` allowed only for class IDs `0` and `1` and requires a positive tile wholly inside the image;
- any violation throws `IllegalStateException` with a safe reason and no worker response body.

The public entry point is:

```java
public VisionDetectionResponse validate(VisionDetectionResponse response) {
    if (response == null) {
        throw new IllegalStateException("Vision Worker returned no response");
    }
    validateMetadata(response);
    List<VisionDetection> detections = response.detections() == null ? List.of() : response.detections();
    detections.forEach(detection -> validateDetection(response, detection));
    return response;
}
```

- [ ] **Step 5: Verify and commit**

Before verification, replace the upstream exception message in `VisionWorkerClient`:

```java
} catch (RestClientResponseException exception) {
    throw new IllegalStateException(
            "Vision Worker request failed with status " + exception.getStatusCode().value(),
            exception
    );
}
```

Add an HTTP stub test that returns status `503` with a body containing `C:\private\models\best.pt`. Assert the thrown message contains `503` and does not contain `private`, `models`, or the response body.

Run:

```powershell
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml `
  -Dtest=VisionDetectionValidatorTest,VisionWorkerClientTest test -q
```

Expected: all validator tests pass.

Commit:

```powershell
git add backend-spring/src/main/java/com/shipcad/review/dto/ApiDtos.java backend-spring/src/main/java/com/shipcad/review/service/VisionWorkerClient.java backend-spring/src/main/java/com/shipcad/review/service/VisionDetectionValidator.java backend-spring/src/test/java/com/shipcad/review/service/VisionDetectionValidatorTest.java backend-spring/src/test/java/com/shipcad/review/service/VisionWorkerClientTest.java
git commit -m "feat: validate vision worker evidence contract"
```

### Task 2: Preserve Model And Inference Provenance In Evidence

**Files:**
- Modify: `backend-spring/src/main/java/com/shipcad/review/service/ReviewPlatformService.java`
- Modify: `backend-spring/src/test/java/com/shipcad/review/service/ReviewPlatformServiceTest.java`

- [ ] **Step 1: Add an evidence payload test**

Create a service test whose mocked `VisionWorkerClient` returns one full-path title-block detection with model metadata. Capture `ReviewEvidenceRepository.saveAll(...)` and assert:

```java
ReviewEvidence evidence = captured.getValue().getFirst();
Map<String, Object> payload = objectMapper.readValue(evidence.payloadJson, Map.class);
assertThat(payload).containsEntry("className", "title_block");
assertThat(payload).containsEntry("inferencePath", "full");
assertThat(payload).containsEntry("modelId", "shipcad-yolov8n-phase1");
assertThat(payload).containsEntry("modelSha256", "a".repeat(64));
assertThat(payload.get("tile")).isNull();
assertThat(evidence.location.coordinateSpace()).isEqualTo("RASTER_IMAGE");
assertThat(evidence.location.transform()).isNotNull();
```

Add two workflow regression tests:

```java
@Test
void multimodalTaskRecordsFailedVisionStepInsteadOfEmptySuccess() {
    when(visionWorker.detect(any(), anyDouble()))
            .thenThrow(new IllegalStateException("Vision Worker request failed with status 503"));

    service.runQueuedReviewTask("task_with_vision", "admin");

    assertThat(savedStep("VISION").status).isEqualTo("FAILED");
    assertThat(savedTask().status).isEqualTo("FAILED");
    verify(evidences, never()).saveAll(any());
}

@Test
void ruleOnlyTaskStillCompletesWhenVisionIsDisabled() {
    task.autoVision = false;
    service.runQueuedReviewTask(task.id, "admin");
    assertThat(savedStep("VISION").status).isEqualTo("SKIPPED");
    assertThat(savedTask().status).isEqualTo("FINISHED");
    verifyNoInteractions(visionWorker);
}
```

Implement the helpers using the existing repository captors in `ReviewPlatformServiceTest`; do not expose new production methods only for tests.

- [ ] **Step 2: Wire the validator**

Inject `VisionDetectionValidator` into `ReviewPlatformService`, then replace:

```java
VisionDetectionResponse response = visionWorker.detect(image, confidence);
```

with:

```java
VisionDetectionResponse response = visionValidator.validate(
        visionWorker.detect(image, confidence)
);
```

- [ ] **Step 3: Extend the evidence payload**

Add:

```java
payload.put("inferencePath", detection.inferencePath());
payload.put("tile", detection.tile());
payload.put("modelId", response.model().modelId());
payload.put("modelSha256", response.model().sha256());
payload.put("modelClassNames", response.model().classNames());
payload.put("inference", response.inference());
```

Set:

```java
evidence.sourceLabel = "vision_worker.yolov8/" + response.model().modelId();
```

Keep `EvidenceLocations.rasterBox(...)` unchanged so rendered-version input continues to carry the raster-to-CAD transform.

- [ ] **Step 4: Extend audit detail**

The Vision audit record must include model ID, model SHA-256, full detection count, tile detection count, and total detection count. Do not log the local model path or raw image bytes.

- [ ] **Step 5: Migrate deterministic Mock Vision responses**

Both existing E2E mock workers must return the same contract as the real Worker. Add this metadata:

```python
MOCK_MODEL = {
    "modelId": "mock-shipcad-yolov8n-phase1",
    "sha256": "0" * 64,
    "classNames": [
        "welding_symbol",
        "section_marker",
        "title_block",
        "revision_block",
    ],
}

MOCK_INFERENCE = {
    "tileWidth": 1024,
    "tileHeight": 1024,
    "tileOverlap": 0.2,
    "nmsIou": 0.5,
}
```

Normalize every mock detection before serialization:

```python
def complete_mock_detection(detection: dict) -> dict:
    class_id = int(detection["classId"])
    completed = dict(detection)
    completed["inferencePath"] = "full" if class_id in {2, 3} else "tile"
    completed["tile"] = (
        None
        if completed["inferencePath"] == "full"
        else {"x": 0, "y": 0, "width": 640, "height": 480}
    )
    return completed
```

Add `model` and `inference` to the top-level response in both `tools/run_golden_e2e.py` and `tools/run_multimodal_evidence_e2e.py`. Update `tools/tests/test_run_golden_e2e.py` to assert the exact taxonomy, hash length, and completed `inferencePath`.

- [ ] **Step 6: Verify**

Run:

```powershell
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml `
  -Dtest=ReviewPlatformServiceTest test -q
.\.venv\Scripts\python.exe -m pytest tools\tests\test_run_golden_e2e.py -q
```

Expected: service and mock-contract tests pass.

- [ ] **Step 7: Commit**

```powershell
git add backend-spring/src/main/java/com/shipcad/review/service/ReviewPlatformService.java backend-spring/src/test/java/com/shipcad/review/service/ReviewPlatformServiceTest.java tools/run_golden_e2e.py tools/run_multimodal_evidence_e2e.py tools/tests/test_run_golden_e2e.py
git commit -m "feat: preserve visual model provenance"
```

### Task 3: Keep Rule Consumption Explicit And Traceable

**Files:**
- Modify: `backend-spring/src/test/java/com/shipcad/review/service/RuleEngineTest.java`
- Modify: `backend-spring/src/main/java/com/shipcad/review/service/ReviewReportBuilder.java`
- Modify: `backend-spring/src/test/java/com/shipcad/review/service/ReviewReportBuilderTest.java`

- [ ] **Step 1: Strengthen the existing title-block cross-check test**

Update the YOLO evidence payload used by `crossChecksYoloTitleBlockAgainstCadParsing` to include:

```json
{
  "classId": 2,
  "className": "title_block",
  "confidence": 0.91,
  "inferencePath": "full",
  "modelId": "shipcad-yolov8n-phase1",
  "modelSha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
}
```

Assert the produced issue references the source YOLO evidence through its derived evidence payload and preserves the visual location.

- [ ] **Step 2: Do not add confidence-only compliance rules**

Keep `YOLO_TITLE_BLOCK_CAD_MISSING` as a cross-evidence rule: visual title block present plus CAD title block absent. Do not create a rule whose condition is only `confidence >= value`.

Add a regression assertion that a `welding_symbol` detection by itself creates no issue:

```java
assertThat(runWithOnlyYoloEvidence("welding_symbol")).isEmpty();
```

- [ ] **Step 3: Include visual provenance in reports**

For `YOLO_SYMBOL` evidence, append a concrete provenance suffix such as:

```text
model=shipcad-yolov8n-phase1, path=full, confidence=0.91
```

to the report evidence summary. Parse payload JSON safely; malformed optional payload metadata must not break report generation.

- [ ] **Step 4: Verify rule and report tests**

Run:

```powershell
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml `
  -Dtest=RuleEngineTest,ReviewReportBuilderTest test -q
```

Expected: tests pass; title-block conflict remains traceable; isolated welding evidence creates no compliance issue.

- [ ] **Step 5: Commit**

```powershell
git add backend-spring/src/main/java/com/shipcad/review/service/ReviewReportBuilder.java backend-spring/src/test/java/com/shipcad/review/service/RuleEngineTest.java backend-spring/src/test/java/com/shipcad/review/service/ReviewReportBuilderTest.java
git commit -m "feat: report traceable visual evidence"
```

### Task 4: Present Visual Evidence Provenance In Vue

**Files:**
- Create: `frontend-vue/src/evidencePresentation.ts`
- Create: `frontend-vue/tests/evidencePresentation.test.ts`
- Modify: `frontend-vue/src/App.vue`
- Modify: `frontend-vue/package.json`

- [ ] **Step 1: Write payload presentation tests**

```typescript
import assert from 'node:assert/strict'
import test from 'node:test'

import { visionEvidenceDetails } from '../src/evidencePresentation.ts'

test('formats model and full-image provenance', () => {
  const result = visionEvidenceDetails(JSON.stringify({
    className: 'title_block',
    modelId: 'shipcad-yolov8n-phase1',
    inferencePath: 'full',
    confidence: 0.91
  }))
  assert.equal(result, 'title_block / shipcad-yolov8n-phase1 / 全图 / 置信度 0.91')
})

test('formats tile origin without exposing image path', () => {
  const result = visionEvidenceDetails(JSON.stringify({
    className: 'welding_symbol',
    modelId: 'shipcad-yolov8n-phase1',
    inferencePath: 'tile',
    confidence: 0.82,
    tile: { x: 1024, y: 0, width: 1024, height: 1024 },
    imagePath: 'D:\\private\\render.png'
  }))
  assert.match(result, /切片 \(1024, 0, 1024x1024\)/)
  assert.doesNotMatch(result, /private/)
})

test('returns empty text for malformed payload', () => {
  assert.equal(visionEvidenceDetails('{bad json'), '')
})
```

- [ ] **Step 2: Implement safe presentation parsing**

```typescript
type VisionPayload = {
  className?: unknown
  modelId?: unknown
  inferencePath?: unknown
  confidence?: unknown
  tile?: { x?: unknown; y?: unknown; width?: unknown; height?: unknown }
}

export function visionEvidenceDetails(payloadJson: string): string {
  try {
    const payload = JSON.parse(payloadJson) as VisionPayload
    const className = text(payload.className)
    const modelId = text(payload.modelId)
    const confidence = number(payload.confidence)
    const path = inferencePathLabel(payload)
    if (!className || !modelId || confidence == null || !path) return ''
    return `${className} / ${modelId} / ${path} / 置信度 ${confidence.toFixed(2)}`
  } catch {
    return ''
  }
}
```

`inferencePathLabel` must return `全图` for `full`; for `tile`, require four finite tile values and return `切片 (x, y, widthxheight)`; otherwise return an empty string.

- [ ] **Step 3: Use the helper in `formatEvidence`**

For `YOLO_SYMBOL`, include the helper output before the existing summary. Keep the existing `evidenceLocationLabel` and `DxfViewerPreview` coordinate mapping unchanged. Do not display `imagePath` from payload.

- [ ] **Step 4: Add the test to the existing UI test command**

```json
"test:ui": "node --test --experimental-strip-types tests/uiState.test.ts tests/reviewWorkspace.test.ts tests/evidencePresentation.test.ts"
```

- [ ] **Step 5: Verify and commit**

Run:

```powershell
Set-Location frontend-vue
npm run test:ui
npm run build
Set-Location ..
```

Expected: all UI tests pass and the production build succeeds.

Commit:

```powershell
git add frontend-vue/src/evidencePresentation.ts frontend-vue/tests/evidencePresentation.test.ts frontend-vue/src/App.vue frontend-vue/package.json
git commit -m "feat: show visual evidence provenance"
```

### Task 5: Build A Real-Model Product E2E Fixture

**Files:**
- Create: `tools/generate_real_vision_e2e_fixture.py`
- Create: `tools/run_real_vision_e2e.py`
- Test: `tools/tests/test_run_real_vision_e2e.py`

- [ ] **Step 1: Write fixture and assertion tests**

```python
from pathlib import Path

from cad_worker.app.parser import parse_dxf
from tools.generate_real_vision_e2e_fixture import generate_fixture


def test_fixture_looks_like_title_block_but_has_no_title_block_insert(tmp_path):
    path = tmp_path / "exploded-title-block.dxf"
    generate_fixture(path)
    parsed = parse_dxf(path)
    assert "TITLE_BLOCK" not in parsed["summary"]["blocks"]
    assert parsed["summary"]["entityCount"] > 20


def test_real_vision_e2e_requires_visual_issue(result_fixture):
    result_fixture.assert_rule("YOLO_TITLE_BLOCK_CAD_MISSING")
    result_fixture.assert_evidence_type("YOLO_SYMBOL")
    result_fixture.assert_payload("modelId", "shipcad-yolov8n-phase1")
    result_fixture.assert_location_transform()
```

- [ ] **Step 2: Generate an exploded visual title block**

Create the title frame, separators, drawing number, revision, scale, and labels as ordinary `LINE`, `LWPOLYLINE`, and `TEXT` entities. Do not create or insert a block named `TITLE_BLOCK`. Use `save_deterministic` and write only to `.run/real-vision-e2e/exploded-title-block.dxf`.

- [ ] **Step 3: Implement the live E2E**

The script must:

1. require `models/shipcad-yolov8n-phase1.pt`;
2. require healthy CAD Worker, Vision Worker, and backend URLs;
3. log in;
4. create an isolated project and drawing;
5. upload the generated DXF as V1;
6. wait for parsing;
7. start a review task with `autoVision=true`, `autoOcr=false`, `forceRender=true`;
8. wait for terminal task status;
9. require the Vision step to be `SUCCESS`;
10. require a real `YOLO_SYMBOL` with the expected model ID/hash, `inferencePath=full`, raster bounds, and CAD transform;
11. require `YOLO_TITLE_BLOCK_CAD_MISSING`;
12. require the issue-derived evidence to reference the source YOLO evidence;
13. generate a report and require model/path provenance text;
14. write a machine-readable result to `.run/real-vision-e2e/result.json`.

The script must fail honestly when the trained model does not detect the fixture. It must not inject mock detections or alter the rule result.

- [ ] **Step 4: Verify tests and commit**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_run_real_vision_e2e.py -q
```

Expected: pure fixture/assertion tests pass without requiring running services.

Commit:

```powershell
git add tools/generate_real_vision_e2e_fixture.py tools/run_real_vision_e2e.py tools/tests/test_run_real_vision_e2e.py
git commit -m "test: add real YOLO evidence product E2E"
```

### Task 6: Run Full Product Verification And Update Documentation

**Files:**
- Modify: `docs/architecture/overview.md`
- Modify: `docs/quality/verification.md`
- Modify: `docs/guides/user-guide.md`
- Modify: `README.md`

- [ ] **Step 1: Run all unit and build checks**

```powershell
.\.venv\Scripts\python.exe -m pytest cad_worker\tests vision_worker\tests tools\tests -q
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml test -q
Set-Location frontend-vue
npm run test:ui
npm run build
Set-Location ..
```

Expected: all commands exit `0`.

- [ ] **Step 2: Start the real services and run the live E2E**

With CAD Worker on `9000`, Vision Worker on `9100`, and backend on `8080`:

```powershell
.\.venv\Scripts\python.exe tools\run_real_vision_e2e.py `
  --backend-url http://127.0.0.1:8080 `
  --cad-url http://127.0.0.1:9000 `
  --vision-url http://127.0.0.1:9100
```

Expected: result JSON records a successful Vision step, real model identity, mapped evidence, the title-block conflict issue, and report output.

- [ ] **Step 3: Re-run deterministic MVP acceptance**

Run the existing full acceptance command documented in `docs/quality/verification.md`.

Expected: all existing deterministic MVP acceptance items remain green. The real-model E2E is additional evidence and does not replace deterministic golden tests.

- [ ] **Step 4: Update documentation**

Document:

- one-model dual-path inference;
- exact four-class taxonomy;
- model/data artifact locations;
- failure behavior;
- model evidence versus compliance-rule boundary;
- how to enable `autoVision`;
- how users inspect model, path, confidence, raster bounds, and mapped CAD location;
- real-model E2E command;
- known synthetic/public domain limitations.

- [ ] **Step 5: Commit**

```powershell
git add docs/architecture/overview.md docs/quality/verification.md docs/guides/user-guide.md README.md
git commit -m "docs: document real YOLO evidence workflow"
```

## Acceptance Check

The plan is complete only when:

- backend rejects malformed or taxonomy-incompatible detections;
- every saved YOLO evidence contains model identity, model hash, inference path, and valid location;
- the existing title-block cross-check consumes real model evidence;
- confidence alone never creates a compliance issue;
- the report includes model and inference provenance;
- the frontend shows provenance and focuses mapped CAD bounds;
- the live real-model E2E passes without mocks;
- all existing MVP acceptance tests still pass.
