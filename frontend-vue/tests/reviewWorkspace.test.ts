import assert from 'node:assert/strict'
import test from 'node:test'

import {
  buildIssueFilterOptions,
  buildRemediationActions,
  buildReportActionState,
  filterTaskIssues,
  pageItems,
  totalPages,
} from '../src/reviewWorkspace.ts'

const issues = [
  {
    id: 'issue_1',
    taskId: 'task_a',
    versionId: 'version_a',
    ruleCode: 'TEXT_PLACEHOLDER',
    title: '存在占位文字',
    description: '图纸中仍包含 TBD',
    severity: 'HIGH',
    status: 'OPEN',
    layerName: 'TEXT-NOTE',
    entityRef: 'entity_1',
    suggestion: '替换为正式文字',
    assignee: '',
    evidences: [
      {
        id: 'evidence_1',
        issueId: 'issue_1',
        taskId: 'task_a',
        versionId: 'version_a',
        ruleCode: 'TEXT_PLACEHOLDER',
        evidenceType: 'CAD_ENTITY',
        sourceId: 'entity_1',
        sourceLabel: 'TEXT',
        summary: 'TEXT-NOTE contains TBD',
        payloadJson: '{}',
        location: null,
        confidence: 1,
        createdAt: '2026-06-12T00:00:00Z',
      },
      {
        id: 'evidence_2',
        issueId: 'issue_1',
        taskId: 'task_a',
        versionId: 'version_a',
        ruleCode: 'TEXT_PLACEHOLDER',
        evidenceType: 'RULE_RESULT',
        sourceId: 'TEXT_PLACEHOLDER',
        sourceLabel: 'rule',
        summary: 'placeholder matched',
        payloadJson: '{}',
        location: null,
        confidence: 1,
        createdAt: '2026-06-12T00:00:00Z',
      },
    ],
  },
  {
    id: 'issue_2',
    taskId: 'task_a',
    versionId: 'version_a',
    ruleCode: 'WELD_SYMBOL_CODE_REQUIRED',
    title: '焊接符号缺少代码',
    description: '焊接符号属性不完整',
    severity: 'MEDIUM',
    status: 'READY_FOR_REVIEW',
    layerName: 'SYM-WELD',
    entityRef: 'entity_2',
    suggestion: '补充焊接代码',
    assignee: '设计工程师A',
    evidences: [
      {
        id: 'evidence_3',
        issueId: 'issue_2',
        taskId: 'task_a',
        versionId: 'version_a',
        ruleCode: 'WELD_SYMBOL_CODE_REQUIRED',
        evidenceType: 'KNOWLEDGE_CLAUSE',
        sourceId: 'clause_1',
        sourceLabel: '企业规则',
        summary: '焊接符号必须填写代码',
        payloadJson: '{}',
        location: null,
        confidence: 1,
        createdAt: '2026-06-12T00:00:00Z',
      },
    ],
  },
  {
    id: 'issue_3',
    taskId: 'task_b',
    versionId: 'version_b',
    ruleCode: 'VERSION_FORMAT',
    title: '版本号格式异常',
    description: '历史任务问题',
    severity: 'LOW',
    status: 'CLOSED',
    layerName: '',
    entityRef: '',
    suggestion: '调整版本号',
    assignee: '',
    evidences: [],
  },
]

test('issue filters stay inside the selected task and match evidence sources', () => {
  const result = filterTaskIssues(issues, 'task_a', {
    severity: 'HIGH',
    status: '',
    ruleCode: '',
    evidenceType: 'CAD_ENTITY',
    query: 'TBD',
  })

  assert.deepEqual(result.map((issue) => issue.id), ['issue_1'])
  assert.equal(filterTaskIssues(issues, 'task_a', {
    severity: '',
    status: '',
    ruleCode: '',
    evidenceType: '',
    query: '',
  }).length, 2)
})

test('issue filter options are unique, sorted and task scoped', () => {
  const options = buildIssueFilterOptions(issues.filter((issue) => issue.taskId === 'task_a'))

  assert.deepEqual(options.severities, ['HIGH', 'MEDIUM'])
  assert.deepEqual(options.statuses, ['OPEN', 'READY_FOR_REVIEW'])
  assert.deepEqual(options.ruleCodes, ['TEXT_PLACEHOLDER', 'WELD_SYMBOL_CODE_REQUIRED'])
  assert.deepEqual(options.evidenceTypes, ['CAD_ENTITY', 'KNOWLEDGE_CLAUSE', 'RULE_RESULT'])
})

test('remediation actions follow the issue state and permissions', () => {
  assert.deepEqual(
    buildRemediationActions('OPEN', true, false).map((action) => action.targetStatus),
    ['IN_PROGRESS'],
  )
  assert.deepEqual(
    buildRemediationActions('IN_PROGRESS', true, false).map((action) => action.targetStatus),
    ['READY_FOR_REVIEW', 'OPEN'],
  )
  assert.deepEqual(
    buildRemediationActions('READY_FOR_REVIEW', true, true).map((action) => action.targetStatus),
    ['CLOSED', 'IN_PROGRESS'],
  )
  assert.deepEqual(
    buildRemediationActions('CLOSED', true, true).map((action) => action.targetStatus),
    ['OPEN'],
  )
  assert.deepEqual(buildRemediationActions('READY_FOR_REVIEW', true, false), [])
  assert.deepEqual(buildRemediationActions('OPEN', false, true), [])
})

test('report action state distinguishes pending, generation and download', () => {
  assert.equal(buildReportActionState(null, null, true).mode, 'unavailable')
  assert.equal(buildReportActionState({ id: 'task_a', status: 'RUNNING' }, null, true).mode, 'unavailable')
  assert.equal(buildReportActionState({ id: 'task_a', status: 'FINISHED' }, null, true).mode, 'generate')
  assert.equal(buildReportActionState({ id: 'task_a', status: 'FINISHED' }, null, false).mode, 'restricted')
  assert.equal(buildReportActionState(
    { id: 'task_a', status: 'FINISHED' },
    { id: 'report_1', taskId: 'task_a' },
    false,
  ).mode, 'download')
  assert.equal(buildReportActionState(
    { id: 'task_a', status: 'FINISHED' },
    { id: 'report_2', taskId: 'task_b' },
    true,
  ).mode, 'generate')
})

test('workspace pagination keeps task queue and issue list in bounded pages', () => {
  const rows = Array.from({ length: 18 }, (_, index) => ({ id: `row_${index + 1}` }))

  assert.equal(totalPages(rows, 8), 3)
  assert.equal(totalPages([], 8), 1)
  assert.deepEqual(pageItems(rows, 1, 8).map((row) => row.id), [
    'row_1',
    'row_2',
    'row_3',
    'row_4',
    'row_5',
    'row_6',
    'row_7',
    'row_8',
  ])
  assert.deepEqual(pageItems(rows, 3, 8).map((row) => row.id), ['row_17', 'row_18'])
  assert.deepEqual(pageItems(rows, 99, 6).map((row) => row.id), [])
})

test('workspace pagination helper clamps page sizes to a sensible minimum', () => {
  assert.equal(totalPages([1, 2, 3], 0), 3)
  assert.deepEqual(pageItems([1, 2, 3], 1, 0), [1])
})
