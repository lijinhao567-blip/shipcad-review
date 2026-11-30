import assert from 'node:assert/strict'
import test from 'node:test'

import {
  buildKnowledgeGraphElements,
  buildKnowledgeGraphReadiness,
  filterKnowledgeGraphNodes,
  formatKnowledgeMetricText,
  summarizeKnowledgeCoverage,
} from '../src/knowledgeGraph.ts'

test('knowledge graph elements map rule and clause nodes to cytoscape data', () => {
  const elements = buildKnowledgeGraphElements({
    nodes: [
      { id: 'clause:BASIS_LAYER', type: 'CLAUSE', label: 'BASIS_LAYER', detail: '图层依据', metrics: {} },
      { id: 'rule:LAYER_NAME_STANDARD', type: 'RULE', label: 'LAYER_NAME_STANDARD', detail: '图层命名检查', metrics: {} },
    ],
    edges: [
      { from: 'rule:LAYER_NAME_STANDARD', to: 'clause:BASIS_LAYER', relation: 'BASED_ON', label: '依据' },
    ],
    ruleCount: 1,
    clauseCount: 1,
    issueCount: 0,
    evidenceCount: 0,
    evidenceTypes: [],
    ruleCoveragePercent: 100,
    rulesWithoutClause: [],
    clausesWithoutRule: [],
    qualityNotes: [],
  })

  assert.equal(elements.length, 3)
  assert.equal(elements[0].data.id, 'clause:BASIS_LAYER')
  assert.match(elements[0].data.label ?? '', /图层依据/)
  assert.equal(elements[0].classes, 'kg-node kg-clause')
  assert.equal(elements[2].data.source, 'rule:LAYER_NAME_STANDARD')
  assert.equal(elements[2].data.target, 'clause:BASIS_LAYER')
  assert.equal(elements[2].classes, 'kg-edge kg-based-on')
})

test('knowledge graph elements keep the canvas focused on rules and clauses', () => {
  const elements = buildKnowledgeGraphElements({
    nodes: [
      { id: 'clause:BASIS_LAYER', type: 'CLAUSE', label: 'BASIS_LAYER', detail: '图层依据', metrics: {} },
      { id: 'rule:LAYER_NAME_STANDARD', type: 'RULE', label: 'LAYER_NAME_STANDARD', detail: '图层命名检查', metrics: {} },
      { id: 'issue:issue_1', type: 'ISSUE', label: 'LAYER_NAME_STANDARD', detail: '运行时问题', metrics: {} },
      { id: 'evidenceType:OCR_TEXT', type: 'EVIDENCE_TYPE', label: 'OCR_TEXT', detail: '运行时证据', metrics: {} },
    ],
    edges: [
      { from: 'rule:LAYER_NAME_STANDARD', to: 'clause:BASIS_LAYER', relation: 'BASED_ON', label: '依据' },
      { from: 'issue:issue_1', to: 'rule:LAYER_NAME_STANDARD', relation: 'TRIGGERED_BY', label: '命中' },
      { from: 'issue:issue_1', to: 'evidenceType:OCR_TEXT', relation: 'SUPPORTED_BY', label: '支撑' },
    ],
    ruleCount: 1,
    clauseCount: 1,
    issueCount: 1,
    evidenceCount: 1,
    evidenceTypes: ['OCR_TEXT'],
    ruleCoveragePercent: 100,
    rulesWithoutClause: [],
    clausesWithoutRule: [],
    qualityNotes: [],
  })

  assert.deepEqual(elements.map((element) => element.data.id), [
    'clause:BASIS_LAYER',
    'rule:LAYER_NAME_STANDARD',
    'edge:0:rule:LAYER_NAME_STANDARD:BASED_ON:clause:BASIS_LAYER',
  ])
})

test('knowledge graph coverage summary keeps basis metrics compact', () => {
  assert.equal(summarizeKnowledgeCoverage(null), '尚未加载知识图谱')
  assert.equal(
    summarizeKnowledgeCoverage({
      nodes: [],
      edges: [],
      ruleCount: 19,
      clauseCount: 15,
      issueCount: 3,
      evidenceCount: 12,
      evidenceTypes: ['CAD_ENTITY', 'KNOWLEDGE_CLAUSE'],
      ruleCoveragePercent: 100,
      rulesWithoutClause: [],
      clausesWithoutRule: [],
      qualityNotes: [],
    }),
    '规则 19 / 条款 15 / 依据覆盖率 100%',
  )
})

test('knowledge graph node filter keeps rule and clause lookup focused', () => {
  const nodes = filterKnowledgeGraphNodes([
    {
      id: 'clause:BASIS_OCR_TEXT_EVIDENCE',
      type: 'CLAUSE',
      label: 'BASIS_OCR_TEXT_EVIDENCE',
      detail: 'OCR文字审查依据',
      metrics: { tags: 'ocr,text,evidence', ruleCount: 1 },
    },
    {
      id: 'rule:LAYER_NAME_STANDARD',
      type: 'RULE',
      label: 'LAYER_NAME_STANDARD',
      detail: '图层命名规范检查',
      metrics: { tags: 'cad,layer' },
    },
    {
      id: 'evidenceType:OCR_TEXT',
      type: 'EVIDENCE_TYPE',
      label: 'OCR_TEXT',
      detail: '运行时证据',
      metrics: {},
    },
  ], 'ocr')

  assert.equal(nodes.length, 1)
  assert.equal(nodes[0].id, 'clause:BASIS_OCR_TEXT_EVIDENCE')
})

test('knowledge graph readiness summarizes basis gaps without hiding them', () => {
  const readiness = buildKnowledgeGraphReadiness({
    nodes: [
      {
        id: 'rule:UNBOUND_RULE',
        type: 'RULE',
        label: 'UNBOUND_RULE',
        detail: '未绑定依据规则',
        metrics: {},
      },
    ],
    edges: [],
    ruleCount: 18,
    clauseCount: 16,
    issueCount: 0,
    evidenceCount: 0,
    evidenceTypes: [],
    ruleCoveragePercent: 89,
    rulesWithoutClause: ['UNBOUND_RULE'],
    clausesWithoutRule: [],
    qualityNotes: ['1条规则缺少有效知识依据'],
  })

  assert.equal(readiness.tone, 'warning')
  assert.match(readiness.summary, /规则依据覆盖率 89%/)
  assert.deepEqual(readiness.gaps, ['1条规则缺少有效知识依据'])
})

test('knowledge graph readiness avoids demo-oriented wording', () => {
  const readiness = buildKnowledgeGraphReadiness({
    nodes: [
      {
        id: 'rule:LAYER_NAME_STANDARD',
        type: 'RULE',
        label: 'LAYER_NAME_STANDARD',
        detail: '图层命名规范检查',
        metrics: {},
      },
    ],
    edges: [],
    ruleCount: 1,
    clauseCount: 1,
    issueCount: 0,
    evidenceCount: 0,
    evidenceTypes: [],
    ruleCoveragePercent: 100,
    rulesWithoutClause: [],
    clausesWithoutRule: [],
    qualityNotes: [],
  })

  assert.equal(readiness.tone, 'ready')
  assert.doesNotMatch(readiness.summary, /演示/)
  assert.match(readiness.summary, /规则依据覆盖率 100%/)
})

test('knowledge graph metric text translates common backend fields', () => {
  assert.equal(
    formatKnowledgeMetricText({
      issueCount: 3,
      enabled: true,
      severity: 'HIGH',
      clauseCode: 'BASIS_TITLE_TRACEABILITY',
    }),
    '命中次数：3 / 启用状态：是 / 严重等级：高风险 / 条款编码：BASIS_TITLE_TRACEABILITY',
  )
})
