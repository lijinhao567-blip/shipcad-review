# Review Workspace UX Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make issue triage, evidence focus, remediation and report actions clear and task-scoped in the Vue review workspace.

**Architecture:** Add a pure TypeScript view-model module for issue filtering and action derivation, cover it with Node tests, then integrate those models into the existing `App.vue` workflow without changing backend APIs.

**Tech Stack:** Vue 3, TypeScript, Node test runner, Vite, Playwright-backed in-app browser smoke, existing Spring Boot APIs.

---

### Task 1: Pure Review Workspace Model

**Files:**
- Create: `frontend-vue/src/reviewWorkspace.ts`
- Create: `frontend-vue/tests/reviewWorkspace.test.ts`
- Modify: `frontend-vue/package.json`

- [x] **Step 1: Write failing tests**

Cover task-scoped filtering, evidence-type matching, option derivation, legal remediation transitions and report action state.

- [x] **Step 2: Run the focused UI tests**

```powershell
cd frontend-vue
npm run test:ui
```

Expected: fail because `reviewWorkspace.ts` does not exist.

- [x] **Step 3: Implement the pure model**

Keep the model independent of Vue and browser APIs so it remains inexpensive to test.

- [x] **Step 4: Run the UI tests**

Expected: all UI model tests pass.

### Task 2: Issue Filtering And Focus Feedback

**Files:**
- Modify: `frontend-vue/src/App.vue`
- Modify: `frontend-vue/src/styles.css`

- [x] **Step 1: Add task-scoped filter state and computed results**

Use the selected task's issues as the base set. Add severity, status, rule, evidence and search filters plus a reset action.

- [x] **Step 2: Replace the global issue loop**

Render filtered task issues, visible/total counts and a useful empty state.

- [x] **Step 3: Strengthen selected issue feedback**

Show rule, status, severity, evidence sources and primary location above the formal preview.

### Task 3: Remediation And Report Actions

**Files:**
- Modify: `frontend-vue/src/App.vue`
- Modify: `frontend-vue/src/styles.css`

- [x] **Step 1: Render state-derived remediation actions**

Only show transitions allowed by the issue state and user permissions.

- [x] **Step 2: Add the active-task report action panel**

Reuse `createReport`, `downloadReport` and the reports tab. Keep the active task synchronized before generating a report.

- [x] **Step 3: Add responsive styles**

Keep filters, action panels and issue cards readable on desktop and mobile without nested decorative cards.

### Task 4: Verification And Documentation

**Files:**
- Modify: `README.md`
- Modify: `docs/guides/user-guide.md`

- [x] **Step 1: Document the task-scoped issue workflow**

Describe filters, evidence focus, valid status transitions and report actions.

- [x] **Step 2: Run frontend verification**

```powershell
cd frontend-vue
npm run test:ui
npm run build
```

- [x] **Step 3: Run browser smoke**

Start the development stack, verify desktop and mobile issue workflow states, and stop the stack.

- [ ] **Step 4: Run full MVP acceptance**

```powershell
.\deploy\run-mvp-acceptance.ps1 -WaitSeconds 240
```

Expected: PASS.

- [ ] **Step 5: Commit the verified change**

```powershell
git commit -m "feat: streamline issue review workflow"
```
