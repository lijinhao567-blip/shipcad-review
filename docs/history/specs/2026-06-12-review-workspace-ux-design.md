# Review Workspace UX Design

## Goal

Turn the existing issue, remediation and report functions into a clearer review workspace without changing backend contracts. The page must keep the operator inside the currently selected review task, make evidence focus visible, expose only valid remediation transitions and keep the report action easy to find.

## Scope

This change covers four frontend behaviors:

1. filter the current task's issues by severity, status, rule, evidence source and text;
2. show a persistent focus summary when an issue is selected for drawing preview;
3. derive remediation actions from the issue status and the current user's permissions;
4. expose report generation or download as a prominent action in the issue workspace.

It does not change review rules, evidence generation, report content, backend endpoints or CAD rendering behavior.

## Issue Scope And Filters

The issue list is based on `selectedTaskDetailId`, not the global `/api/issues` result. This prevents issues from other projects, drawings or historical tasks from appearing in the active remediation workflow.

Available filters:

- severity;
- status;
- rule code;
- evidence type;
- free-text search across title, description, suggestion, rule code, layer, entity reference and evidence summaries.

Filter option lists are derived from the current task's issues. The page displays `visible / total` counts and provides one clear reset action. When the selected issue is excluded by a new filter, the selection is cleared so the preview and remediation panel cannot silently refer to a hidden issue.

## Evidence Focus

Selecting an issue continues to set the preview version and selected issue identifier. The preview panel additionally shows:

- issue title and rule;
- current status and severity;
- primary location summary;
- evidence source labels;
- a visible confirmation that the formal `dxf-viewer` preview is the active positioning surface.

The feedback does not claim that every evidence type can be highlighted geometrically. CAD entity and bounded evidence can be located by the preview component; layer- or version-level evidence is presented as contextual evidence.

## Remediation State Model

Actions are derived from the current issue state:

- `OPEN` -> start remediation;
- `IN_PROGRESS` -> submit for review, or return to open;
- `READY_FOR_REVIEW` -> close, or return to remediation;
- `CLOSED` -> reopen.

`ISSUE_REMEDIATE` is required for remediation actions. `ISSUE_REVIEW_DECIDE` is additionally required to close or reopen a reviewed issue. Buttons explain the resulting state, and the panel shows the current step and next expected action.

The existing assignee, note, report reference and remediation timeline remain the source of audit context.

## Report Action

The issue workspace shows one report action panel for the active task:

- unfinished task: explain that the report is unavailable;
- finished task with permission: show `生成审查报告`;
- current in-memory report for the same task: show `下载审查报告` and `查看报告`;
- finished task without generation permission: explain that an expert or administrator must generate it.

The report page continues to provide detailed content, copying, download and version comparison.

## Verification

- pure Node tests cover filtering, option derivation, action transitions and report state;
- `npm run build` verifies Vue and TypeScript integration;
- browser smoke verifies desktop and mobile layouts and the interactive filters;
- the full MVP acceptance runner confirms that the UI change did not break the deployed workflow.
