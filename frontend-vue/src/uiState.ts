export type ProjectLike = {
  id: string
  name: string
  shipNo?: string
  owner?: string
}

export type DrawingLike = {
  id: string
  projectId: string
  drawingNo: string
  title?: string
  discipline?: string
}

export type VersionLike = {
  id: string
  drawingId: string
  versionNo: string
  fileName?: string
  parseStatus?: string
}

export type ReviewTaskStepLike = {
  id: string
  stepCode: string
  stepName: string
  status: string
}

export type ReviewTaskLike = {
  id: string
  versionId: string
  status: string
  stage: string | null
  issueCount: number
  errorMessage: string | null
  steps?: ReviewTaskStepLike[]
}

export type ContextCard = {
  key: 'project' | 'drawing' | 'version' | 'task'
  label: string
  primary: string
  secondary: string
  meta: string
  tone: 'ready' | 'empty' | 'running' | 'failed'
}

export type ProjectTreeVersion<TVersion extends VersionLike = VersionLike> = TVersion & {
  label: string
  meta: string
  state: 'selected' | 'normal' | 'failed'
}

export type ProjectTreeDrawing<TDrawing extends DrawingLike = DrawingLike, TVersion extends VersionLike = VersionLike> = TDrawing & {
  label: string
  meta: string
  state: 'selected' | 'normal'
  versions: ProjectTreeVersion<TVersion>[]
}

export type ProjectTreeNode<TProject extends ProjectLike = ProjectLike, TDrawing extends DrawingLike = DrawingLike, TVersion extends VersionLike = VersionLike> = TProject & {
  label: string
  meta: string
  state: 'selected' | 'normal'
  children: ProjectTreeDrawing<TDrawing, TVersion>[]
}

export type ReviewTaskStatus = {
  tone: 'idle' | 'queued' | 'running' | 'success' | 'failed'
  stageLabel: string
  progressText: string
  nextText: string
  errorText: string
}

export function shortCode(value?: string): string {
  if (!value) return '-'
  return value.length > 12 ? value.slice(0, 12) : value
}

export function parseStatusLabel(status?: string): string {
  const labels: Record<string, string> = {
    PENDING: '待解析',
    SUCCESS: '解析成功',
    FAILED: '解析失败',
  }
  return status ? labels[status] ?? status : '未解析'
}

export function taskStageLabel(task?: Pick<ReviewTaskLike, 'status' | 'stage'> | null): string {
  if (!task) return '待发起'
  const labels: Record<string, string> = {
    QUEUED: '排队中',
    PENDING: '排队中',
    RUNNING: '执行中',
    PARSING: 'CAD解析',
    RENDERING: '生成渲染图',
    VISION_DETECTING: '视觉识别',
    OCR_RECOGNIZING: 'OCR识别',
    RULE_REVIEWING: '规则审查',
    FINISHED: '已完成',
    FAILED: '失败',
  }
  const stage = task.stage || task.status
  return labels[stage] ?? stage
}

export function stepStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    RUNNING: '进行中',
    SUCCESS: '成功',
    SKIPPED: '跳过',
    FAILED: '失败',
  }
  return labels[status] ?? status
}

export function resolveDrawingSelection<T extends Pick<DrawingLike, 'id' | 'projectId'>>(
  drawings: T[],
  projectId: string | undefined,
  selectedDrawingId: string | undefined,
): T | undefined {
  const scoped = projectId ? drawings.filter((drawing) => drawing.projectId === projectId) : drawings
  return scoped.find((drawing) => drawing.id === selectedDrawingId) ?? scoped[0]
}

export function resolveVersionSelection<T extends Pick<VersionLike, 'id' | 'drawingId'>>(
  versions: T[],
  drawingId: string | undefined,
  preferredVersionIds: Array<string | undefined>,
): T | undefined {
  const scoped = drawingId ? versions.filter((version) => version.drawingId === drawingId) : versions
  for (const versionId of preferredVersionIds) {
    const selected = scoped.find((version) => version.id === versionId)
    if (selected) return selected
  }
  return scoped[0]
}

export function buildProjectTree<
  TProject extends ProjectLike,
  TDrawing extends DrawingLike,
  TVersion extends VersionLike,
>(
  projects: TProject[],
  drawings: TDrawing[],
  versions: TVersion[],
  selected: { projectId?: string; drawingId?: string; versionId?: string },
): ProjectTreeNode<TProject, TDrawing, TVersion>[] {
  return projects.map((project) => {
    const children: ProjectTreeDrawing<TDrawing, TVersion>[] = drawings
      .filter((drawing) => drawing.projectId === project.id)
      .map((drawing) => {
        const nestedVersions: ProjectTreeVersion<TVersion>[] = versions
          .filter((version) => version.drawingId === drawing.id)
          .map((version) => ({
            ...version,
            label: version.versionNo || shortCode(version.id),
            meta: `${parseStatusLabel(version.parseStatus)} / ${version.fileName || '未记录文件名'}`,
            state: version.id === selected.versionId
              ? 'selected'
              : version.parseStatus === 'FAILED' ? 'failed' : 'normal',
          }))
        return {
          ...drawing,
          label: `${drawing.drawingNo} ${drawing.title || ''}`.trim(),
          meta: `${drawing.discipline || '-'} / ${nestedVersions.length} 个版本`,
          state: drawing.id === selected.drawingId ? 'selected' : 'normal',
          versions: nestedVersions,
        }
      })

    return {
      ...project,
      label: project.name,
      meta: `${project.shipNo || '未填船号'} / ${children.length} 张图纸`,
      state: project.id === selected.projectId ? 'selected' : 'normal',
      children,
    }
  })
}

export function buildReviewTaskStatus(task?: ReviewTaskLike | null): ReviewTaskStatus {
  if (!task) {
    return {
      tone: 'idle',
      stageLabel: '待发起',
      progressText: '还没有选择或创建审查任务',
      nextText: '选择版本后发起审查',
      errorText: '',
    }
  }

  const steps = task.steps ?? []
  const successCount = steps.filter((step) => step.status === 'SUCCESS').length
  const skippedCount = steps.filter((step) => step.status === 'SKIPPED').length
  const runningStep = steps.find((step) => step.status === 'RUNNING')
  const failedStep = steps.find((step) => step.status === 'FAILED')
  const stageLabel = taskStageLabel(task)
  const progressText = steps.length
    ? `${successCount}/${steps.length} 步骤完成${skippedCount ? `，${skippedCount} 步跳过` : ''}`
    : task.status === 'FINISHED'
      ? '审查已完成'
      : '等待任务步骤写入'

  if (task.status === 'FAILED') {
    return {
      tone: 'failed',
      stageLabel,
      progressText,
      nextText: '检查失败原因后可重试',
      errorText: task.errorMessage || failedStep?.stepCode || '',
    }
  }
  if (task.status === 'FINISHED') {
    return {
      tone: 'success',
      stageLabel,
      progressText,
      nextText: task.issueCount ? '查看问题并进入整改闭环' : '可生成报告或上传新版本',
      errorText: '',
    }
  }
  if (task.status === 'PENDING' || task.stage === 'QUEUED') {
    return {
      tone: 'queued',
      stageLabel,
      progressText,
      nextText: '等待后台执行',
      errorText: '',
    }
  }
  return {
    tone: 'running',
    stageLabel,
    progressText,
    nextText: runningStep ? `当前：${runningStep.stepName}` : `当前：${stageLabel}`,
    errorText: '',
  }
}

export function buildContextCards(input: {
  project?: ProjectLike | null
  drawing?: DrawingLike | null
  version?: VersionLike | null
  task?: ReviewTaskLike | null
}): ContextCard[] {
  const taskStatus = buildReviewTaskStatus(input.task)
  return [
    {
      key: 'project',
      label: '当前项目',
      primary: shortCode(input.project?.id),
      secondary: input.project?.name ?? '未选择项目',
      meta: input.project ? `船号 ${input.project.shipNo || '-'} / 业主 ${input.project.owner || '-'}` : '创建或选择项目后，图纸会归属到这里',
      tone: input.project ? 'ready' : 'empty',
    },
    {
      key: 'drawing',
      label: '当前图纸',
      primary: input.drawing?.drawingNo ?? '-',
      secondary: input.drawing?.title ?? '未选择图纸',
      meta: input.drawing ? `${input.drawing.discipline || '-'} / 项目 ${shortCode(input.drawing.projectId)} / 记录 ${shortCode(input.drawing.id)}` : '创建图纸后才能上传版本',
      tone: input.drawing ? 'ready' : 'empty',
    },
    {
      key: 'version',
      label: '当前版本',
      primary: input.version?.versionNo ?? '-',
      secondary: input.version ? `${parseStatusLabel(input.version.parseStatus)} / ${input.version.fileName || '未记录文件名'}` : '未上传版本',
      meta: input.version ? `版本号 ${shortCode(input.version.id)} / 图纸 ${shortCode(input.version.drawingId)}` : '上传 DXF/DWG 后才能发起审查',
      tone: input.version?.parseStatus === 'FAILED' ? 'failed' : input.version ? 'ready' : 'empty',
    },
    {
      key: 'task',
      label: '当前任务',
      primary: taskStatus.stageLabel,
      secondary: input.task ? `${input.task.issueCount} 个问题` : '未发起审查',
      meta: input.task ? `任务 ${shortCode(input.task.id)} / ${taskStatus.progressText}` : taskStatus.nextText,
      tone: taskStatus.tone === 'failed' ? 'failed' : taskStatus.tone === 'running' || taskStatus.tone === 'queued' ? 'running' : input.task ? 'ready' : 'empty',
    },
  ]
}
