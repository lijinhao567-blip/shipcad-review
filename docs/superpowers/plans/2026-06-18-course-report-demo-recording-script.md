# Course Report Demo Recording Script Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create a Chinese recording guide that can be followed verbatim to record the course-design report presentation in report order while alternating among report explanation, live frontend operation, and representative source code.

**Architecture:** Produce one focused Markdown deliverable with eight independently recordable segments. Every segment uses the same five-part structure: report location, screen operation, complete narration, source-code switch, and editing cue; a final source index and preflight checklist make the recording reproducible.

**Tech Stack:** Markdown, the 52-page DOCX report, Vue frontend, Spring Boot backend, Python CAD/Vision workers, PowerShell deployment and acceptance scripts.

---

## File Structure

- Create: `docs/course_report_demo_recording_script.md` — the only final recording guide, including operations, narration, code anchors, transitions, and preflight checks.
- Reference without modification: `docs/superpowers/specs/2026-06-18-course-report-demo-video-design.md` — approved recording design and scope.
- Reference without modification: `docs/demo_storyboard.md` and `docs/ddl_mvp_demo_guide.md` — existing product-demo facts and capability boundaries.
- Reference without modification: `A22-船舶CAD图纸AI智能审查与版本管理系统.2023201103李金昊.docx` — authoritative report chapter order and terminology.

### Task 1: Build the recording-guide skeleton and evidence index

**Files:**
- Create: `docs/course_report_demo_recording_script.md`

- [ ] **Step 1: Create the guide header and recording conventions**

Write the purpose, recommended 1920×1080 layout, browser/IDE zoom, segment naming, demo-account privacy rule, and the standard five-part segment structure.

- [ ] **Step 2: Create eight ordered segment headings**

Use these exact headings and order:

```markdown
## 片段 0：封面与项目定位
## 片段 1：第一章——功能实现展示
## 片段 2：第二章——技术架构
## 片段 3：第三章——业务架构
## 片段 4：第四章——核心架构设计
## 片段 5：第五章——接口技术
## 片段 6：第六章——国产数据库与工程化部署
## 片段 7：结论与收尾
```

- [ ] **Step 3: Add the standard subsection set to every segment**

Each segment must contain `### 报告定位`, `### 屏幕操作`, `### 讲解台词`, `### 源码切换`, and `### 剪辑提示`. For a segment without source code, explicitly state that the segment intentionally stays on the report or product screen.

- [ ] **Step 4: Add the representative source index**

Index these exact source anchors by report subsection:

```text
4.1 backend-spring/src/main/java/com/shipcad/review/service/EvidenceLocations.java
4.2 backend-spring/src/main/java/com/shipcad/review/service/ReviewTaskQueue.java
4.2 backend-spring/src/main/java/com/shipcad/review/service/RedisReviewTaskQueue.java
4.3 frontend-vue/src/uiState.ts
4.3 frontend-vue/src/reviewWorkspace.ts
4.4 backend-spring/src/main/java/com/shipcad/review/service/ReviewPlatformService.java
4.5 backend-spring/src/main/java/com/shipcad/review/service/CadWorkerClient.java
4.5 cad_worker/app/main.py
4.5 vision_worker/app/main.py
4.6 deploy/database/dm8/V5__evidence_location_contract.sql
4.7 backend-spring/src/main/java/com/shipcad/review/service/RuleEngine.java
5.1 frontend-vue/src/api.ts
5.2 backend-spring/src/main/java/com/shipcad/review/api/AuthController.java
5.2 backend-spring/src/main/java/com/shipcad/review/api/BaseController.java
5.3 backend-spring/src/main/java/com/shipcad/review/api/ProjectController.java
5.3 backend-spring/src/main/java/com/shipcad/review/api/VersionController.java
5.4 backend-spring/src/main/java/com/shipcad/review/api/ReviewController.java
5.5 backend-spring/src/main/java/com/shipcad/review/api/KnowledgeController.java
5.6 backend-spring/src/main/java/com/shipcad/review/api/ApiExceptionHandler.java
5.6 backend-spring/src/main/java/com/shipcad/review/api/HealthController.java
6.2 backend-spring/src/main/resources/application-prod.yml
6.2 backend-spring/src/main/java/com/shipcad/review/database/ShipCadDmDialect.java
6.3 deploy/database/dm8/V1__initial_schema.sql through V5__evidence_location_contract.sql
6.4 backend-spring/src/main/java/com/shipcad/review/storage/ObjectStorageService.java
6.4 deploy/docker-compose.yml
6.4 deploy/kubernetes/shipcad-review.yaml
```

- [ ] **Step 5: Verify skeleton structure**

Run:

```powershell
rg -n "^## 片段 [0-7]" docs/course_report_demo_recording_script.md
rg -c "^### 报告定位|^### 屏幕操作|^### 讲解台词|^### 源码切换|^### 剪辑提示" docs/course_report_demo_recording_script.md
```

Expected: eight ordered segment headings and `40` standard subsections.

### Task 2: Write the opening and full Chapter 1 functional walkthrough

**Files:**
- Modify: `docs/course_report_demo_recording_script.md`

- [ ] **Step 1: Write Segment 0 narration**

Provide complete sentences introducing the target users, DXF-first direction, deterministic-rule main path, evidence chain, and self-hosted open-source positioning. Keep the opening to approximately 60–90 seconds.

- [ ] **Step 2: Write Chapter 1 report-to-page transitions in sections 1.1–1.4**

For each subsection, name the report page range, the report figure or paragraph to hold on screen, the exact navigation item to click, and the sentence that bridges the report claim to the running page.

- [ ] **Step 3: Write the live data-creation operations**

Use a clear click path for login, system status, project creation/selection, drawing creation/selection, and upload of `samples/dxf/invalid_ship_section.dxf` as V1. Explain that upload archives a version while review is a separate asynchronous action.

- [ ] **Step 4: Write the review-task and issue-workspace operations**

Include the exact narration for PENDING/RUNNING/FINISHED, PARSE/RENDER/VISION/OCR/RULES, issue filters, evidence groups, `dxf-viewer` focus/highlight, and the Canvas diagnostic boundary.

- [ ] **Step 5: Write the remediation, report, and comparison operations**

Include `开始整改 -> 提交复核 -> 关闭`, report generation/download, upload of `samples/dxf/valid_ship_section.dxf` as V2, and V1/V2 comparison. State what the audience should observe after every click.

- [ ] **Step 6: Write sections 1.7 and 1.8**

Return to the dashboard, show acceptance evidence, then show YOLO/OCR evidence entrances and the knowledge graph. Use explicit boundary wording: model/OCR evidence supplements the evidence layer and does not replace auditable rules.

- [ ] **Step 7: Commit the opening and Chapter 1 script**

```powershell
git add docs/course_report_demo_recording_script.md
git commit -m "docs: script course demo functional walkthrough"
```

### Task 3: Write Chapters 2 and 3 architecture narration

**Files:**
- Modify: `docs/course_report_demo_recording_script.md`

- [ ] **Step 1: Write Chapter 2 technical-architecture narration**

Map the report architecture diagram to `frontend-vue`, `backend-spring`, `cad_worker`, `vision_worker`, `ocr_worker`, `datasets`, and `deploy`. Explain representation, control, service, persistence, and Worker boundaries without repeating the entire functional walkthrough.

- [ ] **Step 2: Write the Chapter 2 live evidence sequence**

Specify a repository-tree shot, one frontend-to-backend call path, and the system-status page. Narration must explain why CAD processing is isolated from the Java backend and why optional workers may be unavailable without breaking deterministic review.

- [ ] **Step 3: Write Chapter 3 business-architecture narration**

Use the same demo records to explain master data, process data, result/evidence data, remediation, and report archival. The screen sequence is current context -> issue timeline -> version comparison.

- [ ] **Step 4: Add transitions that prevent repetition**

State that Chapter 2 answers "how the system is divided" and Chapter 3 answers "how review work flows through those parts". Do not recreate projects or rerun the review task.

- [ ] **Step 5: Commit Chapters 2 and 3**

```powershell
git add docs/course_report_demo_recording_script.md
git commit -m "docs: script technical and business architecture demo"
```

### Task 4: Write Chapter 4 core-architecture source walkthrough

**Files:**
- Modify: `docs/course_report_demo_recording_script.md`

- [ ] **Step 1: Write sections 4.1 and 4.2**

Pair issue evidence/highlight with `EvidenceLocations.cadEntity` and `rasterToCadTransform`; pair task-step status with `ReviewTaskQueue.enqueue` and Redis `rightPopAndLeftPush`. Explain inputs, responsibility, output, and failure behavior.

- [ ] **Step 2: Write section 4.3**

Pair task summary and issue filters with `buildReviewTaskStatus` in `uiState.ts` and `filterTaskIssues` in `reviewWorkspace.ts`. Focus on turning backend status into readable workflow guidance.

- [ ] **Step 3: Write section 4.4**

Show `ReviewPlatformService.createReviewTask`, authorization parsing, permission checking, and project-scope checking. Explain that global role determines allowed operations while project membership determines accessible project data.

- [ ] **Step 4: Write sections 4.5 and 4.6**

Show `CadWorkerClient.parse`, the FastAPI `/parse` endpoint, the Vision Worker `/detect` endpoint, V5 evidence-location migration, and raster-to-CAD transform. Clearly distinguish CAD model coordinates from temporary browser viewport coordinates.

- [ ] **Step 5: Write section 4.7**

Show the `RuleEngine` registration list, `datasets/rules/expected.json`, and the MVP acceptance PASS artifact. State that filenames locate fixtures but do not determine review results.

- [ ] **Step 6: Commit Chapter 4**

```powershell
git add docs/course_report_demo_recording_script.md
git commit -m "docs: script core architecture source walkthrough"
```

### Task 5: Write Chapters 5, 6, and the conclusion

**Files:**
- Modify: `docs/course_report_demo_recording_script.md`

- [ ] **Step 1: Write Chapter 5 interface sequence**

Use report interface diagrams -> Swagger group overview -> `ApiClient` -> representative controllers. Cover JSON, multipart upload, file/image/report responses, Bearer authentication, project-scope authorization, and readable error responses.

- [ ] **Step 2: Write Chapter 5 representative endpoint narration**

Use one endpoint per responsibility rather than executing every endpoint: login, project/drawing creation, version upload/render, review-task creation/steps, issue evidence/report download, Vision/OCR collection, knowledge graph, and health.

- [ ] **Step 3: Write Chapter 6 DM8 narration**

Show `application-prod.yml`, `ShipCadDmDialect.java`, and DM8 V1–V5 scripts. Explain that production disables Flyway automatic migration and uses `ddl-auto=validate` so missing structures fail visibly.

- [ ] **Step 4: Write Chapter 6 queue, storage, and deployment narration**

Show Redis/Valkey recovery, `ObjectStorageService`, Compose, Kubernetes, health checks, and named E2E scripts. Explain replaceability and private-deployment boundaries without claiming production load testing.

- [ ] **Step 5: Write the conclusion**

Return to the report conclusion and dashboard. Summarize the implemented MVP, state current limits, and name the next investments: professional rule coverage, public fixtures, OCR quality, YOLO annotation data, and knowledge-clause coverage.

- [ ] **Step 6: Commit Chapters 5–7**

```powershell
git add docs/course_report_demo_recording_script.md
git commit -m "docs: complete course report demo narration"
```

### Task 6: Verify the final script against the approved design and report

**Files:**
- Verify: `docs/course_report_demo_recording_script.md`
- Reference: `docs/superpowers/specs/2026-06-18-course-report-demo-video-design.md`

- [ ] **Step 1: Verify structure and chapter order**

Run:

```powershell
rg -n "^## 片段 [0-7]" docs/course_report_demo_recording_script.md
rg -c "^### 报告定位|^### 屏幕操作|^### 讲解台词|^### 源码切换|^### 剪辑提示" docs/course_report_demo_recording_script.md
```

Expected: segment numbers 0 through 7 in ascending order and `40` standard subsections.

- [ ] **Step 2: Verify all report subsections are represented**

Run:

```powershell
rg -n "1\.1|1\.2|1\.3|1\.4|1\.5|1\.6|1\.7|1\.8|2\.1|2\.2|2\.3|3\.1|3\.2|3\.3|4\.1|4\.2|4\.3|4\.4|4\.5|4\.6|4\.7|5\.1|5\.2|5\.3|5\.4|5\.5|5\.6|6\.1|6\.2|6\.3|6\.4|6\.5|6\.6" docs/course_report_demo_recording_script.md
```

Expected: every listed subsection appears at least once in the guide.

- [ ] **Step 3: Verify prohibited placeholders and overclaims are absent**

Run:

```powershell
rg -n "TBD|TODO|待补|略|已完整覆盖船级社|已达生产级高并发|所有DWG都能" docs/course_report_demo_recording_script.md
```

Expected: no output.

- [ ] **Step 4: Verify critical technical boundaries are explicit**

Run:

```powershell
rg -n "dxf-viewer|Canvas|EvidenceLocation|YOLO|OCR|规则|项目成员|ddl-auto=validate|Flyway" docs/course_report_demo_recording_script.md
```

Expected: each term appears in its relevant chapter narration.

- [ ] **Step 5: Verify formatting and final diff**

Run:

```powershell
git diff --check -- docs/course_report_demo_recording_script.md
git diff --stat -- docs/course_report_demo_recording_script.md
```

Expected: no whitespace errors and only the recording-guide document in the scoped diff.
