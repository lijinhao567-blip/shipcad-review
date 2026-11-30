# MVP One-Command Acceptance Runner Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add one PowerShell command that starts or reuses the local stack, runs the complete MVP acceptance sequence, always applies the correct cleanup policy, and writes machine-readable and human-readable summaries.

**Architecture:** `deploy/run-mvp-acceptance.ps1` is a thin sequential orchestrator over existing scripts. It owns parameters, step timing, fail-fast behavior, cleanup, and summary generation; existing E2E and smoke scripts remain the source of truth for business assertions.

**Tech Stack:** PowerShell 7/Windows PowerShell, Python pytest static contract tests, existing Python/Node/PowerShell acceptance tools.

---

## File Structure

- Create `deploy/run-mvp-acceptance.ps1`: unified orchestration, lifecycle ownership, step results, JSON/Markdown output.
- Create `tools/tests/test_run_mvp_acceptance_script.py`: static contract tests for required step order, parameter propagation, report output, and cleanup policy.
- Modify `README.md`: expose the one-command acceptance entry.
- Modify `docs/guides/user-guide.md`: document normal, reuse, and keep-running usage.
- Modify `docs/quality/verification.md`: define the runner as the local MVP acceptance gate.
- Modify `docs/quality/mvp-acceptance.md`: record the latest real execution result and artifact.

### Task 1: Define the Runner Contract

**Files:**
- Create: `tools/tests/test_run_mvp_acceptance_script.py`
- Test: `tools/tests/test_run_mvp_acceptance_script.py`

- [ ] **Step 1: Write the failing contract tests**

Create tests that load `deploy/run-mvp-acceptance.ps1` and assert:

```python
from pathlib import Path


SCRIPT = Path("deploy/run-mvp-acceptance.ps1")


def script_text() -> str:
    return SCRIPT.read_text(encoding="utf-8")


def test_runs_required_acceptance_steps_in_order() -> None:
    script = script_text()
    commands = [
        "run-demo.ps1",
        "run-demo-walkthrough.ps1",
        "run-dxf-viewer-smoke.ps1",
        "run-dxf-issue-focus-smoke.ps1",
        "run-task-retry-e2e.ps1",
        "check_release_readiness.py",
        "check_mvp_acceptance.py",
    ]
    positions = [script.index(command) for command in commands]
    assert positions == sorted(positions)


def test_propagates_service_and_browser_ports() -> None:
    script = script_text()
    for token in (
        "-BackendPort $BackendPort",
        "-FrontendPort $FrontendPort",
        "-CadPort $CadPort",
        "-VisionPort $VisionPort",
        "-OcrPort $OcrPort",
        "-BrowserDebugPort $ViewerBrowserDebugPort",
        "-BrowserDebugPort $IssueBrowserDebugPort",
    ):
        assert token in script


def test_cleanup_only_applies_to_owned_stack() -> None:
    script = script_text()
    assert "if ($startedStack -and -not $KeepRunning)" in script
    assert "stop-dev.ps1" in script
    assert "-ReuseRunning" in script


def test_writes_json_and_markdown_summaries() -> None:
    script = script_text()
    assert "mvp-acceptance-$timestamp.json" in script
    assert "mvp-acceptance-$timestamp.md" in script
    assert "ConvertTo-Json" in script
```

- [ ] **Step 2: Run the test and verify RED**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_run_mvp_acceptance_script.py -q
```

Expected: FAIL with `FileNotFoundError` because `deploy/run-mvp-acceptance.ps1` does not exist.

- [ ] **Step 3: Commit the failing contract**

```powershell
git add -- tools/tests/test_run_mvp_acceptance_script.py
git commit -m "test: define MVP acceptance runner contract"
```

### Task 2: Implement the Thin Orchestrator

**Files:**
- Create: `deploy/run-mvp-acceptance.ps1`
- Test: `tools/tests/test_run_mvp_acceptance_script.py`

- [ ] **Step 1: Add parameters and lifecycle ownership**

Define explicit ports, credentials, wait duration, browser path, `ReuseRunning`, `KeepRunning`, and `Headed`. Set `$startedStack = $false`; start the stack only when `ReuseRunning` is absent and set it to true only after successful startup.

- [ ] **Step 2: Add a fail-fast step runner**

Implement `Invoke-AcceptanceStep` to:

- append a `RUNNING` result;
- invoke a script block;
- reject nonzero native exit codes;
- update status to `PASS` or `FAIL`;
- record elapsed milliseconds and a sanitized one-line error;
- rethrow failures so later acceptance steps do not run.

- [ ] **Step 3: Invoke existing checks in the specified order**

Pass the same backend, frontend, CAD, Vision, and OCR ports to all relevant scripts. Invoke both browser smoke scripts with `-ReuseRunning` and distinct debug ports so they do not restart the stack.

- [ ] **Step 4: Write summaries in `finally`**

Create `.run/mvp-acceptance/`, serialize the run object to JSON, and render a Markdown table with step name, status, duration, and command. Include paths for the newest walkthrough, smoke reports, screenshots, task retry report, and release preflight report when present.

- [ ] **Step 5: Apply cleanup policy**

In the outer `finally`, call `stop-dev.ps1` only when:

```powershell
if ($startedStack -and -not $KeepRunning) {
    & (Join-Path $PSScriptRoot "stop-dev.ps1") | Out-Host
}
```

Preserve a nonzero exit code after summary generation and cleanup when any step fails.

- [ ] **Step 6: Run the contract test and verify GREEN**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_run_mvp_acceptance_script.py -q
```

Expected: `4 passed`.

- [ ] **Step 7: Run all tool tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests -q
```

Expected: all tests pass.

- [ ] **Step 8: Commit the implementation**

```powershell
git add -- deploy/run-mvp-acceptance.ps1
git commit -m "feat: add one-command MVP acceptance runner"
```

### Task 3: Document the New Entry Point

**Files:**
- Modify: `README.md`
- Modify: `docs/guides/user-guide.md`
- Modify: `docs/quality/verification.md`

- [ ] **Step 1: Add concise usage**

Document:

```powershell
# Start, validate, summarize, and stop the complete local MVP chain
.\deploy\run-mvp-acceptance.ps1

# Validate an already running stack without owning its lifecycle
.\deploy\run-mvp-acceptance.ps1 -ReuseRunning

# Keep a newly started stack running after validation for manual inspection
.\deploy\run-mvp-acceptance.ps1 -KeepRunning
```

State that artifacts are written to `.run/mvp-acceptance/`, browser failures remain blocking, and the command does not replace separate MinIO, Redis, DM8, Compose, or real model validation.

- [ ] **Step 2: Run documentation and contract checks**

Run:

```powershell
git diff --check
.\.venv\Scripts\python.exe -m pytest tools\tests\test_run_mvp_acceptance_script.py -q
```

Expected: no whitespace errors and `4 passed`.

- [ ] **Step 3: Commit documentation**

```powershell
git add -- README.md docs/guides/user-guide.md docs/quality/verification.md
git commit -m "docs: document unified MVP acceptance command"
```

### Task 4: Execute the Real Acceptance Chain

**Files:**
- Modify: `docs/quality/mvp-acceptance.md`
- Generated but ignored: `.run/mvp-acceptance/*`

- [ ] **Step 1: Run the unified acceptance command**

Run:

```powershell
.\deploy\run-mvp-acceptance.ps1 -WaitSeconds 240
```

Expected: every step reports `PASS`, the command exits 0, and the stack is stopped at the end.

- [ ] **Step 2: Verify generated artifacts**

Run:

```powershell
Get-ChildItem .run\mvp-acceptance | Sort-Object LastWriteTime -Descending | Select-Object -First 2
.\.venv\Scripts\python.exe tools\check_mvp_acceptance.py
```

Expected: latest JSON and Markdown summaries exist; MVP artifact check exits 0.

- [ ] **Step 3: Refresh acceptance evidence**

Update `docs/quality/mvp-acceptance.md` with the command, overall result, latest summary filename, step count, and any remaining warning. Do not claim MinIO, Redis, DM8, Compose, real YOLO/OCR, DWG compatibility, high concurrency, or 100 MB performance were covered by this command.

- [ ] **Step 4: Run final verification**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests -q
git diff --check
git status --short
```

Expected: all tool tests pass, no whitespace errors, and only the intended acceptance-record change remains.

- [ ] **Step 5: Commit the evidence update**

```powershell
git add -- docs/quality/mvp-acceptance.md
git commit -m "docs: record unified MVP acceptance run"
```
