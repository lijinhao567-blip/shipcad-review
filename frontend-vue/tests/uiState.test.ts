import assert from 'node:assert/strict'
import test from 'node:test'

import {
  buildProjectTree,
  buildContextCards,
  buildReviewTaskStatus,
  resolveDrawingSelection,
  resolveVersionSelection,
} from '../src/uiState.ts'

test('context cards expose identifiers and current selections', () => {
  const cards = buildContextCards({
    project: {
      id: 'project_1234567890abcdef',
      name: 'A22 Ship Review',
      shipNo: 'S-2026-001',
      owner: 'Design Office',
    },
    drawing: {
      id: 'drawing_abcdef1234567890',
      projectId: 'project_1234567890abcdef',
      drawingNo: 'A22-SEC-001',
      title: 'Bulkhead Plan',
      discipline: 'Hull',
    },
    version: {
      id: 'version_9876543210abcdef',
      drawingId: 'drawing_abcdef1234567890',
      versionNo: 'V2',
      fileName: 'bulkhead-v2.dxf',
      parseStatus: 'SUCCESS',
    },
    task: {
      id: 'task_aaaabbbbccccdddd',
      versionId: 'version_9876543210abcdef',
      status: 'RUNNING',
      stage: 'RULE_REVIEWING',
      issueCount: 3,
      errorMessage: null,
      steps: [],
    },
  })

  assert.equal(cards[0].label, '当前项目')
  assert.equal(cards[0].primary, 'project_1234')
  assert.equal(cards[0].secondary, 'A22 Ship Review')
  assert.match(cards[1].meta, /项目 project_1234/)
  assert.equal(cards[2].primary, 'V2')
  assert.equal(cards[2].secondary, '解析成功 / bulkhead-v2.dxf')
  assert.equal(cards[3].primary, '规则审查')
  assert.equal(cards[3].secondary, '3 个问题')
})

test('review task status summarizes progress and next action', () => {
  const status = buildReviewTaskStatus({
    id: 'task_running',
    versionId: 'version_1',
    status: 'RUNNING',
    stage: 'RULE_REVIEWING',
    issueCount: 2,
    errorMessage: null,
    steps: [
      { id: 's1', stepCode: 'PARSE', stepName: 'CAD解析', status: 'SUCCESS' },
      { id: 's2', stepCode: 'RENDER', stepName: '生成渲染图', status: 'SKIPPED' },
      { id: 's3', stepCode: 'RULES', stepName: '规则审查', status: 'RUNNING' },
      { id: 's4', stepCode: 'VISION', stepName: '视觉识别', status: 'SKIPPED' },
    ],
  })

  assert.equal(status.tone, 'running')
  assert.equal(status.stageLabel, '规则审查')
  assert.equal(status.progressText, '1/4 步骤完成，2 步跳过')
  assert.equal(status.nextText, '当前：规则审查')
})

test('failed review task status keeps the retry cue visible', () => {
  const status = buildReviewTaskStatus({
    id: 'task_failed',
    versionId: 'version_1',
    status: 'FAILED',
    stage: 'FAILED',
    issueCount: 0,
    errorMessage: 'CAD_DXF_INVALID',
    steps: [
      { id: 's1', stepCode: 'PARSE', stepName: 'CAD解析', status: 'FAILED' },
    ],
  })

  assert.equal(status.tone, 'failed')
  assert.equal(status.stageLabel, '失败')
  assert.equal(status.nextText, '检查失败原因后可重试')
  assert.equal(status.errorText, 'CAD_DXF_INVALID')
})

test('drawing selection never escapes the current project', () => {
  const drawings = [
    { id: 'drawing_a', projectId: 'project_a', drawingNo: 'A-001' },
    { id: 'drawing_b', projectId: 'project_b', drawingNo: 'B-001' },
  ]

  assert.equal(resolveDrawingSelection(drawings, 'project_a', 'drawing_b')?.id, 'drawing_a')
  assert.equal(resolveDrawingSelection(drawings, 'project_c', 'drawing_b'), undefined)
})

test('version selection never escapes the current drawing', () => {
  const versions = [
    { id: 'version_a1', drawingId: 'drawing_a', versionNo: 'V1' },
    { id: 'version_b1', drawingId: 'drawing_b', versionNo: 'V1' },
  ]

  assert.equal(resolveVersionSelection(versions, 'drawing_a', ['version_b1'])?.id, 'version_a1')
  assert.equal(resolveVersionSelection(versions, 'drawing_c', ['version_b1']), undefined)
})

test('project tree nests drawings and versions without cross-scope leakage', () => {
  const tree = buildProjectTree(
    [
      { id: 'project_a', name: 'A22', shipNo: 'S-001' },
      { id: 'project_b', name: 'B15', shipNo: 'S-002' },
    ],
    [
      { id: 'drawing_a1', projectId: 'project_a', drawingNo: 'A-001', title: 'Hull' },
      { id: 'drawing_b1', projectId: 'project_b', drawingNo: 'B-001', title: 'Pipe' },
    ],
    [
      { id: 'version_a1', drawingId: 'drawing_a1', versionNo: 'V1', parseStatus: 'SUCCESS' },
      { id: 'version_b1', drawingId: 'drawing_b1', versionNo: 'V1', parseStatus: 'FAILED' },
      { id: 'version_orphan', drawingId: 'missing', versionNo: 'V9', parseStatus: 'SUCCESS' },
    ],
    { projectId: 'project_a', drawingId: 'drawing_a1', versionId: 'version_a1' },
  )

  assert.equal(tree.length, 2)
  assert.equal(tree[0].state, 'selected')
  assert.equal(tree[0].children[0].state, 'selected')
  assert.deepEqual(tree[0].children[0].versions.map((version) => version.id), ['version_a1'])
  assert.deepEqual(tree[1].children[0].versions.map((version) => version.id), ['version_b1'])
})
