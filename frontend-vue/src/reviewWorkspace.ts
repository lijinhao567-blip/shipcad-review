export type IssueEvidenceLike = {
  evidenceType?: string
  sourceId?: string
  sourceLabel?: string
  summary?: string
  payloadJson?: string
}

export type ReviewIssueLike = {
  id: string
  taskId: string
  ruleCode: string
  title: string
  description: string
  severity: string
  status: string
  layerName?: string
  entityRef?: string
  suggestion?: string
  assignee?: string
  evidences?: IssueEvidenceLike[]
}

export type IssueFilters = {
  severity: string
  status: string
  ruleCode: string
  evidenceType: string
  query: string
}

export type IssueFilterOptions = {
  severities: string[]
  statuses: string[]
  ruleCodes: string[]
  evidenceTypes: string[]
}

export type RemediationAction = {
  targetStatus: string
  label: string
  description: string
  tone: 'primary' | 'secondary'
}

export type ReportTaskLike = {
  id: string
  status: string
}

export type ReportLike = {
  id: string
  taskId: string
}

export type ReportActionState = {
  mode: 'unavailable' | 'restricted' | 'generate' | 'download'
  label: string
  detail: string
}

const EMPTY_FILTERS: IssueFilters = {
  severity: '',
  status: '',
  ruleCode: '',
  evidenceType: '',
  query: '',
}

export function filterTaskIssues<T extends ReviewIssueLike>(
  issues: T[],
  taskId: string,
  filters: Partial<IssueFilters> = EMPTY_FILTERS,
): T[] {
  if (!taskId) return []
  const activeFilters = { ...EMPTY_FILTERS, ...filters }
  const query = activeFilters.query.trim().toLocaleLowerCase()

  return issues.filter((issue) => {
    if (issue.taskId !== taskId) return false
    if (activeFilters.severity && issue.severity !== activeFilters.severity) return false
    if (activeFilters.status && issue.status !== activeFilters.status) return false
    if (activeFilters.ruleCode && issue.ruleCode !== activeFilters.ruleCode) return false
    if (
      activeFilters.evidenceType
      && !issue.evidences?.some((evidence) => evidence.evidenceType === activeFilters.evidenceType)
    ) {
      return false
    }
    if (!query) return true

    const searchable = [
      issue.title,
      issue.description,
      issue.suggestion,
      issue.ruleCode,
      issue.layerName,
      issue.entityRef,
      issue.assignee,
      ...(issue.evidences ?? []).flatMap((evidence) => [
        evidence.evidenceType,
        evidence.sourceId,
        evidence.sourceLabel,
        evidence.summary,
      ]),
    ]
      .filter(Boolean)
      .join(' ')
      .toLocaleLowerCase()

    return searchable.includes(query)
  })
}

export function totalPages(items: readonly unknown[], pageSize: number): number {
  return Math.max(1, Math.ceil(items.length / Math.max(1, pageSize)))
}

export function pageItems<T>(items: T[], page: number, pageSize: number): T[] {
  const safePageSize = Math.max(1, pageSize)
  const safePage = Math.max(1, page)
  return items.slice((safePage - 1) * safePageSize, safePage * safePageSize)
}

export function buildIssueFilterOptions(issues: ReviewIssueLike[]): IssueFilterOptions {
  return {
    severities: uniqueSorted(issues.map((issue) => issue.severity)),
    statuses: uniqueSorted(issues.map((issue) => issue.status)),
    ruleCodes: uniqueSorted(issues.map((issue) => issue.ruleCode)),
    evidenceTypes: uniqueSorted(
      issues.flatMap((issue) => issue.evidences?.map((evidence) => evidence.evidenceType ?? '') ?? []),
    ),
  }
}

export function buildRemediationActions(
  status: string,
  canRemediate: boolean,
  canReviewDecide: boolean,
): RemediationAction[] {
  if (!canRemediate) return []

  if (status === 'OPEN') {
    return [
      {
        targetStatus: 'IN_PROGRESS',
        label: '开始整改',
        description: '接收问题并进入整改中',
        tone: 'primary',
      },
    ]
  }
  if (status === 'IN_PROGRESS') {
    return [
      {
        targetStatus: 'READY_FOR_REVIEW',
        label: '提交复核',
        description: '整改完成，交由审图人员复核',
        tone: 'primary',
      },
      {
        targetStatus: 'OPEN',
        label: '退回待处理',
        description: '撤回当前整改状态',
        tone: 'secondary',
      },
    ]
  }
  if (status === 'READY_FOR_REVIEW' && canReviewDecide) {
    return [
      {
        targetStatus: 'CLOSED',
        label: '复核通过并关闭',
        description: '确认整改有效并关闭问题',
        tone: 'primary',
      },
      {
        targetStatus: 'IN_PROGRESS',
        label: '复核退回',
        description: '整改不充分，退回继续处理',
        tone: 'secondary',
      },
    ]
  }
  if (status === 'CLOSED' && canReviewDecide) {
    return [
      {
        targetStatus: 'OPEN',
        label: '重新打开',
        description: '发现新证据或整改失效',
        tone: 'secondary',
      },
    ]
  }
  return []
}

export function buildReportActionState(
  task: ReportTaskLike | null | undefined,
  report: ReportLike | null | undefined,
  canGenerate: boolean,
): ReportActionState {
  if (!task) {
    return {
      mode: 'unavailable',
      label: '暂无可用任务',
      detail: '选择并完成一个审查任务后才能生成报告。',
    }
  }
  if (report?.taskId === task.id) {
    return {
      mode: 'download',
      label: '下载审查报告',
      detail: '当前任务报告已生成，可下载或进入报告页查看。',
    }
  }
  if (task.status !== 'FINISHED') {
    return {
      mode: 'unavailable',
      label: '等待审查完成',
      detail: '任务完成并生成问题结果后才能生成报告。',
    }
  }
  if (!canGenerate) {
    return {
      mode: 'restricted',
      label: '需要审图权限',
      detail: '请由审图专家或管理员生成该任务的报告。',
    }
  }
  return {
    mode: 'generate',
    label: '生成审查报告',
    detail: '汇总规则命中、证据、问题状态和解析摘要。',
  }
}

function uniqueSorted(values: Array<string | undefined>): string[] {
  return [...new Set(values.filter((value): value is string => Boolean(value)))].sort((left, right) => left.localeCompare(right))
}
