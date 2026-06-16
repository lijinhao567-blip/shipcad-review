import assert from 'node:assert/strict'
import test from 'node:test'

import {
  buildKnowledgeGraphElements,
  buildKnowledgeGraphReadiness,
  filterKnowledgeGraphNodes,
  summarizeKnowledgeCoverage,
} from '../src/knowledgeGraph.ts'

test('knowledge graph elements map backend nodes and edges to cytoscape data', () => {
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
  assert.equal(elements[0].classes, 'kg-node kg-clause')
  assert.equal(elements[2].data.source, 'rule:LAYER_NAME_STANDARD')
  assert.equal(elements[2].data.target, 'clause:BASIS_LAYER')
  assert.equal(elements[2].classes, 'kg-edge kg-based-on')
})

test('knowledge graph coverage summary keeps demo metrics compact', () => {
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
    '规则 19 / 条款 15 / 问题 3 / 证据 12 / 覆盖率 100%',
  )
})

test('knowledge graph node filter keeps clause and evidence lookup focused for demo', () => {
  const nodes = filterKnowledgeGraphNodes([
    {
      id: 'clause:BASIS_OCR_TEXT_EVIDENCE',
      type: 'CLAUSE',
      label: 'BASIS_OCR_TEXT_EVIDENCE',
      detail: 'OCR文字证据审查依据',
      metrics: { tags: 'ocr,text,evidence', issueCount: 1 },
    },
    {
      id: 'rule:LAYER_NAME_STANDARD',
      type: 'RULE',
      label: 'LAYER_NAME_STANDARD',
      detail: '图层命名规范检查',
      metrics: { tags: 'cad,layer', issueCount: 0 },
    },
  ], 'ocr')

  assert.equal(nodes.length, 1)
  assert.equal(nodes[0].id, 'clause:BASIS_OCR_TEXT_EVIDENCE')
})

test('knowledge graph readiness summarizes demo gaps without hiding them', () => {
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
    qualityNotes: ['1条规则缺少有效知识依据', '当前还没有命中问题，导入演示样例后图谱更完整'],
  })

  assert.equal(readiness.tone, 'warning')
  assert.match(readiness.summary, /规则依据覆盖率 89%/)
  assert.deepEqual(readiness.gaps, ['1条规则缺少有效知识依据', '当前还没有命中问题，导入演示样例后图谱更完整'])
})
