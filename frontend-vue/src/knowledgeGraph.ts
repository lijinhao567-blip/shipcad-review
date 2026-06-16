import type { KnowledgeGraphResponse } from './api'

type KnowledgeGraphNode = KnowledgeGraphResponse['nodes'][number]

export type CytoscapeElement = {
  data: {
    id: string
    label?: string
    source?: string
    target?: string
    relation?: string
    type?: string
    detail?: string
  }
  classes?: string
}

export type KnowledgeGraphReadiness = {
  tone: 'ready' | 'warning' | 'empty'
  summary: string
  gaps: string[]
}

const TYPE_LABELS: Record<string, string> = {
  RULE: '规则',
  CLAUSE: '知识条款',
  ISSUE: '问题',
  EVIDENCE_TYPE: '证据类型',
}

export function buildKnowledgeGraphElements(graph: KnowledgeGraphResponse | null, query = ''): CytoscapeElement[] {
  if (!graph) return []
  const visibleNodes = filterKnowledgeGraphNodes(graph.nodes, query)
  const visibleIds = new Set(visibleNodes.map((node) => node.id))
  const nodeElements = visibleNodes.map((node) => ({
    data: {
      id: node.id,
      label: `${TYPE_LABELS[node.type] ?? node.type}\n${node.label}`,
      type: node.type,
      detail: node.detail,
    },
    classes: `kg-node kg-${node.type.toLowerCase().replace(/_/g, '-')}`,
  }))
  const edgeElements = graph.edges
    .filter((edge) => visibleIds.has(edge.from) && visibleIds.has(edge.to))
    .map((edge, index) => ({
      data: {
        id: `edge:${index}:${edge.from}:${edge.relation}:${edge.to}`,
        source: edge.from,
        target: edge.to,
        relation: edge.relation,
        label: edge.label || edge.relation,
      },
      classes: `kg-edge kg-${edge.relation.toLowerCase().replace(/_/g, '-')}`,
    }))
  return [...nodeElements, ...edgeElements]
}

export function summarizeKnowledgeCoverage(graph: KnowledgeGraphResponse | null): string {
  if (!graph) return '尚未加载知识图谱'
  return `规则 ${graph.ruleCount} / 条款 ${graph.clauseCount} / 问题 ${graph.issueCount} / 证据 ${graph.evidenceCount} / 覆盖率 ${graph.ruleCoveragePercent}%`
}

export function filterKnowledgeGraphNodes(nodes: KnowledgeGraphNode[], query: string): KnowledgeGraphNode[] {
  const normalized = query.trim().toLowerCase()
  if (!normalized) return nodes
  return nodes.filter((node) => {
    const metricText = Object.values(node.metrics ?? {}).map((value) => String(value)).join(' ')
    return [
      node.id,
      node.type,
      node.label,
      node.detail,
      metricText,
    ].join(' ').toLowerCase().includes(normalized)
  })
}

export function buildKnowledgeGraphReadiness(graph: KnowledgeGraphResponse | null): KnowledgeGraphReadiness {
  if (!graph) {
    return {
      tone: 'empty',
      summary: '尚未加载知识图谱',
      gaps: ['点击刷新图谱后再进行知识依据讲解'],
    }
  }

  const gaps = [...(graph.qualityNotes ?? [])]
  if ((graph.rulesWithoutClause?.length ?? 0) > 0 && !gaps.some((gap) => gap.includes('规则缺少有效知识依据'))) {
    gaps.unshift(`${graph.rulesWithoutClause.length}条规则缺少有效知识依据`)
  }
  if ((graph.clausesWithoutRule?.length ?? 0) > 0 && !gaps.some((gap) => gap.includes('条款尚未绑定'))) {
    gaps.push(`${graph.clausesWithoutRule.length}条知识条款尚未绑定审查规则`)
  }

  const tone: KnowledgeGraphReadiness['tone'] = graph.nodes.length === 0
    ? 'empty'
    : gaps.some((gap) => gap.includes('缺少') || gap.includes('尚未') || gap.includes('没有'))
      ? 'warning'
      : 'ready'
  const summary = tone === 'ready'
    ? `知识条款库可用于演示，规则依据覆盖率 ${graph.ruleCoveragePercent}%`
    : `知识条款库存在待补齐项，规则依据覆盖率 ${graph.ruleCoveragePercent}%`

  return { tone, summary, gaps }
}
