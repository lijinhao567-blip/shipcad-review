import type { MainTab } from './navigation'

export type DesignTone = 'neutral' | 'brand' | 'info' | 'success' | 'warning' | 'danger'

export type ComponentBaseline = {
  name: string
  className: string
  description: string
}

export type PageChrome = {
  eyebrow: string
  title: string
  detail: string
  tone: DesignTone
}

export const DESIGN_REGISTER = {
  register: 'product',
  surface: 'professional-review-console',
  density: 8,
  motion: 2,
  variance: 4,
  accent: 'teal',
} as const

export const COMPONENT_BASELINES: ComponentBaseline[] = [
  {
    name: 'AppShell',
    className: 'shell',
    description: 'Two-column application frame with persistent navigation and a task-focused content region.',
  },
  {
    name: 'UiPanel',
    className: 'ui-panel',
    description: 'Default grouped surface for forms, tables, summaries and contextual actions.',
  },
  {
    name: 'UiMetric',
    className: 'ui-metric',
    description: 'Compact KPI cell with tabular number treatment and optional semantic tone.',
  },
  {
    name: 'UiStatusChip',
    className: 'ui-status-chip',
    description: 'Small inline state marker for workflow, system health, account and issue states.',
  },
  {
    name: 'UiTableShell',
    className: 'ui-table-shell',
    description: 'Scrollable, dense table frame with stable borders and non-overflowing text.',
  },
  {
    name: 'UiEmptyState',
    className: 'ui-empty-state',
    description: 'Compact empty state with one clear explanation and one next action when available.',
  },
]

export const PAGE_CHROME: Record<MainTab, PageChrome> = {
  dashboard: {
    eyebrow: 'Overview',
    title: '统计看板',
    detail: '集中查看项目、图纸、版本、审查任务和未关闭问题的总体运行情况。',
    tone: 'brand',
  },
  projects: {
    eyebrow: 'Workspace',
    title: '项目与图纸',
    detail: '维护项目、图纸、版本上传与当前审查上下文。',
    tone: 'info',
  },
  issues: {
    eyebrow: 'Review',
    title: '问题闭环',
    detail: '跟踪审查任务、DXF 预览、问题定位、证据来源与整改记录。',
    tone: 'warning',
  },
  reports: {
    eyebrow: 'Reports',
    title: '报告与对比',
    detail: '生成审查报告，并对比不同版本中的文本、图层、块和风险提示。',
    tone: 'success',
  },
  knowledge: {
    eyebrow: 'Knowledge',
    title: '知识图谱',
    detail: '查看规则、条款、问题和证据类型之间的审查依据关系。',
    tone: 'brand',
  },
  users: {
    eyebrow: 'Access',
    title: '账号与用户',
    detail: '管理当前账号、安全密码、用户角色、项目成员和会话状态。',
    tone: 'neutral',
  },
  audit: {
    eyebrow: 'Audit',
    title: '审计日志',
    detail: '追踪项目、图纸、版本、任务、问题、报告和权限相关操作。',
    tone: 'danger',
  },
  status: {
    eyebrow: 'Health',
    title: '系统状态',
    detail: '检查后端、数据库、队列、对象存储、OpenAPI 和 Worker 连通性。',
    tone: 'info',
  },
}

const TONE_CLASS: Record<DesignTone, string> = {
  neutral: 'tone-neutral',
  brand: 'tone-brand',
  info: 'tone-info',
  success: 'tone-success',
  warning: 'tone-warning',
  danger: 'tone-danger',
}

export function toneClass(tone: DesignTone | string | null | undefined): string {
  return TONE_CLASS[normalizeTone(tone)]
}

export function normalizeTone(tone: DesignTone | string | null | undefined): DesignTone {
  if (tone === 'brand' || tone === 'info' || tone === 'success' || tone === 'warning' || tone === 'danger') return tone
  return 'neutral'
}

export function pageChromeFor(tab: MainTab): PageChrome {
  return PAGE_CHROME[tab]
}

export function statusTone(status: string | null | undefined): DesignTone {
  const value = (status ?? '').toUpperCase()
  if (['FINISHED', 'SUCCESS', 'OK', 'READY', 'ENABLED', 'CLOSED'].includes(value)) return 'success'
  if (['RUNNING', 'PROCESSING', 'QUEUED', 'PENDING', 'IN_PROGRESS'].includes(value)) return 'info'
  if (['SKIPPED', 'DEGRADED', 'WARNING', 'WARN'].includes(value)) return 'warning'
  if (['FAILED', 'ERROR', 'DOWN', 'DISABLED', 'OPEN'].includes(value)) return 'danger'
  return 'neutral'
}
