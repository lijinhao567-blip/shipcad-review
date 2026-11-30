# CAD Worker Structured Error Contract Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Return safe machine-readable CAD processing errors and preserve them through Spring review task failures.

**Architecture:** Map CAD processing exceptions to a stable FastAPI `detail` object at the Worker boundary. Catch Spring `RestClientResponseException` in `CadWorkerClient`, parse only the approved fields, and throw a dedicated safe exception.

**Tech Stack:** Python 3, FastAPI, pytest, Java 17, Spring RestClient, Jackson, JUnit 5

---

### Task 1: Define Worker error behavior with failing tests

**Files:**
- Modify: `cad_worker/tests/test_api.py`

- [x] **Step 1: Add malformed DXF parse and render tests**

Post invalid bytes as `broken.dxf`. Assert HTTP 422 and exact `detail.code`, `detail.message`, `detail.operation`, and `detail.format`.

- [x] **Step 2: Assert sensitive implementation details are absent**

Serialize the response and assert it does not contain `Temp`, `.dxf' is not a DXF file`, a 32-character UUID filename, or a Windows absolute path.

- [x] **Step 3: Run RED**

```powershell
.\.venv\Scripts\python.exe -m pytest cad_worker\tests\test_api.py -q
```

Expected: malformed-file tests fail because `detail` is currently a string containing an absolute temporary path.

### Task 2: Implement Worker error mapping

**Files:**
- Modify: `cad_worker/app/main.py`
- Test: `cad_worker/tests/test_api.py`

- [x] **Step 1: Add a structured detail helper**

Create a helper returning `{"code", "message", "operation", "format"}`.

- [x] **Step 2: Replace generic exception passthrough**

For `/parse`, return `CAD_DXF_INVALID` or `CAD_DWG_INVALID`; for `/render`, return `CAD_DXF_RENDER_INVALID` or `CAD_DWG_RENDER_INVALID`. Do not include `str(exc)` in HTTP 422 responses.

- [x] **Step 3: Run GREEN**

```powershell
.\.venv\Scripts\python.exe -m pytest cad_worker\tests -q
```

Expected: all CAD Worker tests pass.

### Task 3: Define backend error consumption with failing tests

**Files:**
- Create: `backend-spring/src/test/java/com/shipcad/review/service/CadWorkerClientTest.java`

- [x] **Step 1: Test structured Worker error**

Start a JDK `HttpServer`, return HTTP 422 with structured FastAPI JSON, call `CadWorkerClient.parse`, and assert `CadWorkerException` exposes code, status and safe message.

- [x] **Step 2: Test malformed Worker error**

Return a non-JSON HTTP 500 body containing a fake secret path and assert the thrown message is `CAD_WORKER_ERROR: CAD Worker 请求失败（HTTP 500）` without the response body.

- [x] **Step 3: Run RED**

```powershell
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml -Dtest=CadWorkerClientTest test -q
```

Expected: compilation or assertions fail because `CadWorkerException` and response parsing do not exist.

### Task 4: Implement backend Worker exception mapping

**Files:**
- Create: `backend-spring/src/main/java/com/shipcad/review/service/CadWorkerException.java`
- Modify: `backend-spring/src/main/java/com/shipcad/review/service/CadWorkerClient.java`
- Test: `backend-spring/src/test/java/com/shipcad/review/service/CadWorkerClientTest.java`

- [x] **Step 1: Add `CadWorkerException`**

Store the stable code and HTTP status while using `<code>: <message>` as the exception message.

- [x] **Step 2: Parse approved response fields**

Catch `RestClientResponseException` in parse and render calls. Parse `detail.code` and `detail.message` with Jackson; ignore all other response content.

- [x] **Step 3: Add safe fallback**

When parsing fails or required fields are absent, throw `CAD_WORKER_ERROR` with only the HTTP status.

- [x] **Step 4: Run GREEN and backend regression**

```powershell
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml -Dtest=CadWorkerClientTest test -q
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml test -q
```

Expected: all backend tests pass.

### Task 5: Document, verify, and commit

**Files:**
- Modify: `cad_worker/README.md`
- Modify: `docs/quality/verification.md`
- Modify: `docs/quality/mvp-acceptance.md`

- [x] **Step 1: Document the contract and limitations**

Describe safe error fields, HTTP status behavior and the fact that low-level details remain server-side only.

- [x] **Step 2: Run final checks**

```powershell
git diff --check
.\.venv\Scripts\python.exe -m pytest cad_worker\tests -q
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml test -q
.\.venv\Scripts\python.exe tools\check_release_readiness.py --allow-dirty
```

- [x] **Step 3: Commit**

```powershell
git add cad_worker backend-spring/src/main/java/com/shipcad/review/service/CadWorkerClient.java backend-spring/src/main/java/com/shipcad/review/service/CadWorkerException.java backend-spring/src/test/java/com/shipcad/review/service/CadWorkerClientTest.java docs
git commit -m "fix: sanitize CAD worker processing errors"
```
