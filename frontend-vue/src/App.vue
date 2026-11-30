<script setup lang="ts">
import {
  Activity,
  BadgeAlert,
  ChevronRight,
  FileBarChart,
  FilePlus2,
  FileUp,
  FileText,
  FolderKanban,
  FolderPlus,
  LayoutDashboard,
  Network,
  PanelRight,
  RefreshCcw,
  Search,
  ShieldCheck,
  ShipWheel,
  SquareMousePointer,
  UsersRound,
} from '@lucide/vue'
import cytoscape, { type Core } from 'cytoscape'
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, reactive, ref, watch, type Component } from 'vue'
import { api, type AccessProfile, type AuditLogPage, type Dashboard, type DemoImportResponse, type Drawing, type DrawingVersion, type HealthComponent, type KnowledgeGraphResponse, type ManagedUser, type ParsedEntity, type Project, type ProjectMember, type RemediationRecord, type ReportDocument, type ReviewEvidence, type ReviewIssue, type ReviewRule, type ReviewTask, type ReviewTaskStep, type SystemHealth, type UserView, type VersionCompareResponse } from './api'
import {
  buildProjectTree,
  buildContextCards,
  buildReviewTaskStatus,
  parseStatusLabel as uiParseStatusLabel,
  resolveDrawingSelection,
  resolveVersionSelection,
  stepStatusLabel as uiStepStatusLabel,
  taskStageLabel as uiTaskStageLabel,
  type ContextCard,
} from './uiState'
import {
  buildIssueFilterOptions,
  buildRemediationActions,
  filterTaskIssues,
  pageItems,
  totalPages,
} from './reviewWorkspace'
import {
  buildKnowledgeGraphElements,
  filterKnowledgeGraphNodes,
  formatKnowledgeGraphLabel,
  formatKnowledgeMetricText,
  summarizeKnowledgeCoverage,
} from './knowledgeGraph'
import { formatVisionEvidence, summarizeVisionEvidenceSet } from './visionEvidence'
import { type MainTab, visibleNavItems } from './navigation'
import { type AuthSurface, resolveAfterLoginTarget, shouldShowReviewFlow } from './authUi'
import AuthLoginPage from './components/auth/AuthLoginPage.vue'
import AppShell from './components/layout/AppShell.vue'
import ReviewFlow from './components/review/ReviewFlow.vue'
import PageHeader from './components/ui/PageHeader.vue'
import UiMetric from './components/ui/UiMetric.vue'
import UiSectionHeader from './components/ui/UiSectionHeader.vue'

const DxfViewerPreview = defineAsyncComponent(() => import('./components/DxfViewerPreview.vue'))
const DxfCanvasDiagnostics = defineAsyncComponent(() => import('./components/DxfCanvas.vue'))

const tab = ref<MainTab>('dashboard')
const surface = ref<AuthSurface>('dashboard')
const loginReturnTab = ref<MainTab>('dashboard')
const authLoading = ref(false)
const loginState = reactive({ username: '', password: '', label: '未登录' })
const authenticated = ref(Boolean(api.token))
const currentUser = ref<UserView | null>(null)
const permissions = ref<string[]>([])
const sessionExpiresAt = ref('')
const projectForm = reactive({ name: 'A22船舶审图试点', shipNo: 'S-2026-001', owner: '设计院审图组', description: 'DXF优先的AI辅助审图试点项目' })
const drawingForm = reactive({ projectId: '', drawingNo: 'A22-SEC-001', title: '船体分段结构图', discipline: '船体结构' })
const uploadForm = reactive({ drawingId: '', versionNo: 'V1', file: null as File | null })
const reviewOptions = reactive({ autoVision: false, autoOcr: false, forceRender: false, visionConfidence: 0.25, ocrConfidence: 0.5 })
const selectedReviewVersion = ref('')
const selectedTask = ref('')
const selectedTaskDetailId = ref('')
const previewVersionId = ref('')
const previewFileUrl = ref('')
const previewFileError = ref('')
const selectedIssueId = ref('')
const issueFilters = reactive({ severity: '', status: '', ruleCode: '', evidenceType: '', query: '' })
const issueWorkspaceTab = ref<'overview' | 'queue' | 'locate' | 'yolo' | 'ocr'>('overview')
const taskQueuePage = ref(1)
const issueListPage = ref(1)
const showCanvasDiagnostics = ref(false)
const visionForm = reactive({ file: null as File | null, confidence: 0.25 })
const visionDetecting = ref(false)
const visionMessage = ref('')
const ocrForm = reactive({ file: null as File | null, confidence: 0.5 })
const ocrRecognizing = ref(false)
const ocrMessage = ref('')
const compare = reactive({ leftId: '', rightId: '' })
const compareResult = ref<VersionCompareResponse | null>(null)
const compareMessage = ref('')
const remediationForm = reactive({ status: 'IN_PROGRESS', assignee: '', note: '', reportId: '' })
const remediationRecords = ref<RemediationRecord[]>([])
const remediationMessage = ref('')
const remediationLoading = ref(false)
const projectInspectorTab = ref<'detail' | 'create' | 'members'>('detail')
const projectCreateMode = ref<'project' | 'drawing' | 'version'>('project')
const projectCommandPanel = ref<'' | 'switch' | 'project' | 'drawing' | 'version' | 'members'>('')
const projectPickerSearch = reactive({ project: '', drawing: '', version: '' })
const projectPickerPage = reactive({ project: 1, drawing: 1, version: 1 })
const reportDocument = ref<ReportDocument | null>(null)
const reportContent = ref('')
const reportActionMessage = ref('')
const systemHealth = ref<SystemHealth | null>(null)
const healthLoading = ref(false)
const healthMessage = ref('')
const auditFilters = reactive({ actor: '', action: '', targetType: '' })
const auditPage = ref<AuditLogPage | null>(null)
const auditLoading = ref(false)
const auditMessage = ref('')
const managedUsers = ref<ManagedUser[]>([])
const selectedManagedUserId = ref('')
const userCreateForm = reactive({ username: '', displayName: '', role: 'VIEWER', password: '', enabled: true })
const userEditForm = reactive({ displayName: '', role: 'VIEWER', enabled: true })
const resetPasswordForm = reactive({ newPassword: '' })
const changePasswordForm = reactive({ currentPassword: '', newPassword: '', confirmPassword: '' })
const userManagementMessage = ref('')
const accountMessage = ref('')
const userManagementLoading = ref(false)
const projectMembers = ref<ProjectMember[]>([])
const selectedProjectMemberUserId = ref('')
const projectMemberMessage = ref('')
const projectMemberLoading = ref(false)
let previewFileRequestId = 0
let previewFileVersionId = ''

type ReportBlock =
  | { type: 'paragraph'; text: string }
  | { type: 'list'; items: string[] }
  | { type: 'table'; headers: string[]; rows: string[][] }
  | { type: 'subheading'; text: string }

type ReportSection = {
  title: string
  level: number
  blocks: ReportBlock[]
  rawLines: string[]
}

type HealthItem = {
  key: string
  name: string
  status: string
  required: boolean
  detail: string
  endpoint: string
}

type EvidenceGroup = {
  type: string
  label: string
  items: string[]
}

type WorkflowStep = {
  key: string
  label: string
  detail: string
  state: 'done' | 'current' | 'blocked'
  disabled: boolean
}

const fallbackReviewRules: ReviewRule[] = [
  { id: 'LAYER_NAME_STANDARD', code: 'LAYER_NAME_STANDARD', name: '图层命名规范检查', description: '', severity: 'MEDIUM', enabled: true, knowledgeClauseCode: null },
  { id: 'EMPTY_LAYER_CHECK', code: 'EMPTY_LAYER_CHECK', name: '空图层检查', description: '', severity: 'LOW', enabled: true, knowledgeClauseCode: null },
  { id: 'TITLE_BLOCK_REQUIRED', code: 'TITLE_BLOCK_REQUIRED', name: '标题栏检查', description: '', severity: 'HIGH', enabled: true, knowledgeClauseCode: null },
  { id: 'VERSION_FORMAT', code: 'VERSION_FORMAT', name: '版次格式检查', description: '', severity: 'MEDIUM', enabled: true, knowledgeClauseCode: null },
  { id: 'TEXT_PLACEHOLDER', code: 'TEXT_PLACEHOLDER', name: '占位文本检查', description: '', severity: 'MEDIUM', enabled: true, knowledgeClauseCode: null },
  { id: 'ENTITY_DENSITY', code: 'ENTITY_DENSITY', name: '实体数量异常检查', description: '', severity: 'HIGH', enabled: true, knowledgeClauseCode: null },
  { id: 'TITLE_ATTRIBUTE_REQUIRED', code: 'TITLE_ATTRIBUTE_REQUIRED', name: '标题栏属性完整性检查', description: '', severity: 'HIGH', enabled: true, knowledgeClauseCode: null },
  { id: 'TITLE_DRAWING_NO_FORMAT', code: 'TITLE_DRAWING_NO_FORMAT', name: '标题栏图号格式检查', description: '', severity: 'MEDIUM', enabled: true, knowledgeClauseCode: null },
  { id: 'VERSION_TITLE_CONSISTENCY', code: 'VERSION_TITLE_CONSISTENCY', name: '标题栏版次一致性检查', description: '', severity: 'MEDIUM', enabled: true, knowledgeClauseCode: null },
  { id: 'REVISION_RECORD_CHANGE_REQUIRED', code: 'REVISION_RECORD_CHANGE_REQUIRED', name: '版本变更修订记录完整性检查', description: '', severity: 'MEDIUM', enabled: true, knowledgeClauseCode: null },
  { id: 'DIMENSION_REQUIRED', code: 'DIMENSION_REQUIRED', name: '尺寸标注存在性检查', description: '', severity: 'MEDIUM', enabled: true, knowledgeClauseCode: null },
  { id: 'DIMENSION_LAYER_STANDARD', code: 'DIMENSION_LAYER_STANDARD', name: '尺寸标注图层规范检查', description: '', severity: 'MEDIUM', enabled: true, knowledgeClauseCode: null },
  { id: 'TEXT_LAYER_STANDARD', code: 'TEXT_LAYER_STANDARD', name: '文字标注图层规范检查', description: '', severity: 'MEDIUM', enabled: true, knowledgeClauseCode: null },
  { id: 'SYMBOL_LAYER_STANDARD', code: 'SYMBOL_LAYER_STANDARD', name: '符号块图层规范检查', description: '', severity: 'MEDIUM', enabled: true, knowledgeClauseCode: null },
  { id: 'WELD_SYMBOL_CODE_REQUIRED', code: 'WELD_SYMBOL_CODE_REQUIRED', name: '焊接符号编码完整性检查', description: '', severity: 'MEDIUM', enabled: true, knowledgeClauseCode: null },
  { id: 'SECTION_MARK_ID_REQUIRED', code: 'SECTION_MARK_ID_REQUIRED', name: '剖面标记编号完整性检查', description: '', severity: 'MEDIUM', enabled: true, knowledgeClauseCode: null },
  { id: 'OCR_PLACEHOLDER_TEXT', code: 'OCR_PLACEHOLDER_TEXT', name: 'OCR占位文本检查', description: '', severity: 'MEDIUM', enabled: true, knowledgeClauseCode: null },
  { id: 'YOLO_TITLE_BLOCK_CAD_MISSING', code: 'YOLO_TITLE_BLOCK_CAD_MISSING', name: '视觉标题栏与CAD解析交叉校验', description: '', severity: 'MEDIUM', enabled: true, knowledgeClauseCode: null },
  { id: 'PENETRATION_REINFORCEMENT_REQUIRED', code: 'PENETRATION_REINFORCEMENT_REQUIRED', name: '管路穿舱开孔加强证据检查', description: '', severity: 'MEDIUM', enabled: true, knowledgeClauseCode: null },
]

const dashboard = ref<Dashboard | null>(null)
const reviewRules = ref<ReviewRule[]>([])
const projects = ref<Project[]>([])
const drawings = ref<Drawing[]>([])
const versions = ref<DrawingVersion[]>([])
const tasks = ref<ReviewTask[]>([])
const issues = ref<ReviewIssue[]>([])
const entities = ref<ParsedEntity[]>([])
const versionEvidences = ref<ReviewEvidence[]>([])
const loading = ref(false)
const demoImporting = ref(false)
const demoImportMessage = ref('')
const multimodalDemoRunning = ref(false)
const multimodalDemoMessage = ref('')
const knowledgeGraph = ref<KnowledgeGraphResponse | null>(null)
const knowledgeLoading = ref(false)
const knowledgeMessage = ref('')
const knowledgeSearch = ref('')
const knowledgeGraphCanvas = ref<HTMLDivElement | null>(null)
let knowledgeCy: Core | null = null
const selectedManagedUser = computed(() => managedUsers.value.find((user) => user.id === selectedManagedUserId.value))
const availableProjectMemberUsers = computed(() => {
  const assigned = new Set(projectMembers.value.map((member) => member.userId))
  return managedUsers.value.filter((user) => user.enabled && !assigned.has(user.id))
})
const roleLabel = computed(() => {
  return currentUser.value ? roleName(currentUser.value.role) : '未登录'
})

function can(permission: string): boolean {
  return permissions.value.includes(permission)
}

function applyAccessProfile(profile: AccessProfile) {
  currentUser.value = profile.user
  permissions.value = profile.permissions ?? []
  sessionExpiresAt.value = profile.sessionExpiresAt ?? ''
  authenticated.value = true
  loginState.username = profile.user.username
  loginState.password = ''
  loginState.label = `已登录：${profile.user.displayName}`
  surface.value = resolveAfterLoginTarget(surface.value, loginReturnTab.value)
}

function clearSession() {
  api.clearToken()
  authenticated.value = false
  currentUser.value = null
  permissions.value = []
  sessionExpiresAt.value = ''
  auditPage.value = null
  managedUsers.value = []
  projectMembers.value = []
  selectedProjectMemberUserId.value = ''
  loginState.password = ''
  loginState.label = '未登录'
}

function roleName(role: string): string {
  const labels: Record<string, string> = {
    ADMIN: '系统管理员',
    REVIEW_EXPERT: '审图专家',
    DESIGN_ENGINEER: '设计工程师',
    VIEWER: '只读访客'
  }
  return labels[role] ?? role
}

const selectedProject = computed(() => projects.value.find((item) => item.id === drawingForm.projectId) ?? projects.value[0])
const selectedProjectDrawings = computed(() => selectedProject.value ? drawings.value.filter((item) => item.projectId === selectedProject.value?.id) : drawings.value)
const selectedDrawing = computed(() => resolveDrawingSelection(drawings.value, selectedProject.value?.id, uploadForm.drawingId))
const selectedDrawingVersions = computed(() => selectedDrawing.value ? versions.value.filter((item) => item.drawingId === selectedDrawing.value?.id) : versions.value)
const currentVersion = computed(() => resolveVersionSelection(
  versions.value,
  selectedDrawing.value?.id,
  [selectedReviewVersion.value, previewVersionId.value],
))
const previewIssues = computed(() => issues.value.filter((issue) => (
  issue.taskId === selectedTaskDetailId.value
  && (!previewVersionId.value || issue.versionId === previewVersionId.value)
)))
const previewVersion = computed(() => versions.value.find((item) => item.id === previewVersionId.value))
const isDxfPreview = computed(() => previewVersion.value?.fileName.toLowerCase().endsWith('.dxf') ?? false)
const entityById = computed(() => new Map(entities.value.map((entity) => [entity.id, entity])))
const selectedIssue = computed(() => issues.value.find((issue) => issue.id === selectedIssueId.value))
const selectedIssueRecords = computed(() => remediationRecords.value.filter((record) => record.issueId === selectedIssueId.value))
const selectedIssueReportRef = computed(() => {
  if (!selectedIssue.value || reportDocument.value?.taskId !== selectedIssue.value.taskId) return ''
  return reportDocument.value.id
})
const previewVisionEvidences = computed(() => versionEvidences.value.filter((evidence) => evidence.evidenceType === 'YOLO_SYMBOL'))
const previewVisionSummary = computed(() => summarizeVisionEvidenceSet(previewVisionEvidences.value))
const previewOcrEvidences = computed(() => versionEvidences.value.filter((evidence) => evidence.evidenceType === 'OCR_TEXT'))
const selectedReportTask = computed(() => tasks.value.find((task) => task.id === selectedTask.value))
const selectedReportVersion = computed(() => versions.value.find((version) => version.id === selectedReportTask.value?.versionId))
const selectedReportIssues = computed(() => issues.value.filter((issue) => issue.taskId === selectedTask.value))
const selectedTaskDetail = computed(() => tasks.value.find((task) => task.id === selectedTaskDetailId.value))
const selectedTaskDetailIssues = computed(() => issues.value.filter((issue) => issue.taskId === selectedTaskDetailId.value))
const filteredTaskIssues = computed(() => filterTaskIssues(issues.value, selectedTaskDetailId.value, issueFilters))
const taskQueuePageSize = 8
const taskQueueTotalPages = computed(() => totalPages(tasks.value, taskQueuePageSize))
const pagedTasks = computed(() => pageItems(tasks.value, taskQueuePage.value, taskQueuePageSize))
const issueListPageSize = 6
const issueListTotalPages = computed(() => totalPages(filteredTaskIssues.value, issueListPageSize))
const pagedFilteredTaskIssues = computed(() => pageItems(filteredTaskIssues.value, issueListPage.value, issueListPageSize))
const issueWorkspaceContext = computed(() => {
  const task = selectedTaskDetail.value
  return {
    version: task ? taskVersionLabel(task) : (currentVersion.value ? versionLabel(currentVersion.value) : '未选择版本'),
    task: task ? taskLabel(task) : '未选择任务',
    issueSummary: task ? `${selectedTaskDetailIssues.value.length}项问题 / ${selectedTaskDetailOpenIssueCount.value}项未关闭` : '等待审查任务',
  }
})
const issueFilterOptions = computed(() => buildIssueFilterOptions(selectedTaskDetailIssues.value))
const selectedTaskDetailOpenIssueCount = computed(() => selectedTaskDetailIssues.value.filter((issue) => issue.status !== 'CLOSED').length)
const selectedTaskDetailEvidenceCount = computed(() => selectedTaskDetailIssues.value.reduce((sum, issue) => sum + (issue.evidences?.length ?? 0), 0))
const selectedIssueActions = computed(() => buildRemediationActions(
  selectedIssue.value?.status ?? '',
  can('ISSUE_REMEDIATE'),
  can('ISSUE_REVIEW_DECIDE'),
))
const selectedIssueEvidenceLabels = computed(() => {
  const types = selectedIssue.value?.evidences?.map((evidence) => evidence.evidenceType).filter(Boolean) ?? []
  return [...new Set(types)].map(evidenceTypeLabel)
})
const contextCards = computed(() => buildContextCards({
  project: selectedProject.value,
  drawing: selectedDrawing.value,
  version: currentVersion.value,
  task: selectedTaskDetail.value,
}))
const projectTree = computed(() => buildProjectTree(projects.value, drawings.value, versions.value, {
  projectId: selectedProject.value?.id,
  drawingId: selectedDrawing.value?.id,
  versionId: currentVersion.value?.id,
}))
const projectWorkbenchTitle = computed(() => {
  if (currentVersion.value) return `${selectedDrawing.value?.drawingNo ?? '图纸'} / ${currentVersion.value.versionNo}`
  if (selectedDrawing.value) return `${selectedDrawing.value.drawingNo} / 待上传版本`
  if (selectedProject.value) return `${selectedProject.value.name} / 待创建图纸`
  return '选择或创建项目后开始'
})
const projectWorkbenchMeta = computed(() => {
  const version = currentVersion.value
  if (version) return `${version.fileName || '未记录文件名'} / ${parseStatusLabel(version.parseStatus)} / 实体 ${parseSummary(version).entityCount ?? 0}`
  if (selectedDrawing.value) return `${selectedDrawing.value.title || '-'} / ${selectedDrawing.value.discipline || '-'}`
  if (selectedProject.value) return `${selectedProject.value.shipNo || '未填船号'} / ${selectedProject.value.owner || '未填写业主'}`
  return '项目 - 图纸 - CAD 版本会在左侧树中形成层级。'
})
const projectPickerPageSize = 8
const filteredProjectOptions = computed(() => {
  const query = projectPickerSearch.project.trim().toLowerCase()
  return projects.value.filter((project) => !query || projectOptionLabel(project).toLowerCase().includes(query))
})
const filteredDrawingOptions = computed(() => {
  const query = projectPickerSearch.drawing.trim().toLowerCase()
  return selectedProjectDrawings.value.filter((drawing) => !query || drawingOptionLabel(drawing).toLowerCase().includes(query))
})
const filteredVersionOptions = computed(() => {
  const query = projectPickerSearch.version.trim().toLowerCase()
  return selectedDrawingVersions.value.filter((version) => !query || versionLabel(version).toLowerCase().includes(query))
})
const projectPickerTotalPages = computed(() => ({
  project: Math.max(1, Math.ceil(filteredProjectOptions.value.length / projectPickerPageSize)),
  drawing: Math.max(1, Math.ceil(filteredDrawingOptions.value.length / projectPickerPageSize)),
  version: Math.max(1, Math.ceil(filteredVersionOptions.value.length / projectPickerPageSize)),
}))
const pagedProjectOptions = computed(() => pageItems(filteredProjectOptions.value, projectPickerPage.project, projectPickerPageSize))
const pagedDrawingOptions = computed(() => pageItems(filteredDrawingOptions.value, projectPickerPage.drawing, projectPickerPageSize))
const pagedVersionOptions = computed(() => pageItems(filteredVersionOptions.value, projectPickerPage.version, projectPickerPageSize))
const currentTaskStatus = computed(() => buildReviewTaskStatus(selectedTaskDetail.value))
const taskStatusById = computed(() => new Map(tasks.value.map((task) => [task.id, buildReviewTaskStatus(task)])))
const reportCandidateTask = computed(() => {
  if (selectedReportTask.value?.status === 'FINISHED') return selectedReportTask.value
  return tasks.value.find((task) => task.status === 'FINISHED')
})
const systemHealthItems = computed(() => {
  const health = systemHealth.value
  if (!health) return []
  return [
    {
      key: 'backend',
      name: '后端 API',
      status: health.status || 'unknown',
      required: true,
      detail: `健康检查时间：${formatTime(health.time)}`,
      endpoint: '/api/health'
    },
    healthItem('database', '数据库', health.database, true),
    healthItem('queue', '审查任务队列', health.queue, true),
    healthItem('storage', '对象存储', health.storage, true),
    healthItem('openapi', 'OpenAPI 文档', health.openapi, true),
    healthItem('cad', 'CAD Worker', health.workers?.cad, true),
    healthItem('vision', 'Vision Worker', health.workers?.vision, false),
    healthItem('ocr', 'OCR Worker', health.workers?.ocr, false)
  ]
})
const workflowSteps = computed<WorkflowStep[]>(() => {
  const systemReady = Boolean(systemHealth.value)
  const projectReady = Boolean(selectedProject.value && selectedDrawing.value)
  const versionReady = Boolean(currentVersion.value)
  const reviewReady = Boolean(selectedTaskDetail.value)
  const taskComplete = selectedTaskDetail.value?.status === 'FINISHED'
  const issueReady = reviewReady && (taskComplete || selectedTaskDetail.value?.status === 'FAILED')
  const reportReady = Boolean(reportContent.value)
  const reportCanGenerate = Boolean(reportCandidateTask.value && can('REPORT_GENERATE'))
  return [
    {
      key: 'status',
      label: '系统',
      detail: systemHealth.value ? healthStatusLabel(systemHealth.value.status) : '待检查',
      state: systemReady ? 'done' : 'current',
      disabled: false
    },
    {
      key: 'login',
      label: '登录',
      detail: authenticated.value ? `${roleLabel.value} / ${currentUser.value?.displayName ?? currentUser.value?.username ?? '已登录'}` : '点击右上角登录',
      state: authenticated.value ? 'done' : 'current',
      disabled: false
    },
    {
      key: 'project',
      label: '项目图纸',
      detail: projectReady ? `${selectedProject.value?.name} / ${selectedDrawing.value?.drawingNo}` : '待创建',
      state: projectReady ? 'done' : authenticated.value ? 'current' : 'blocked',
      disabled: !authenticated.value
    },
    {
      key: 'version',
      label: '版本',
      detail: currentVersion.value ? `${currentVersion.value.versionNo} / ${currentVersion.value.parseStatus}` : '待上传',
      state: versionReady ? 'done' : projectReady ? 'current' : 'blocked',
      disabled: !projectReady
    },
    {
      key: 'review',
      label: '审查',
      detail: selectedTaskDetail.value ? `${taskStageLabel(selectedTaskDetail.value)} / ${selectedTaskDetail.value.issueCount}项` : '待发起',
      state: reviewReady ? 'done' : versionReady ? 'current' : 'blocked',
      disabled: !versionReady
    },
    {
      key: 'issues',
      label: '问题',
      detail: issueReady ? `${selectedTaskDetailIssues.value.length}项 / ${selectedTaskDetailOpenIssueCount.value}未关闭` : '待生成',
      state: issueReady ? 'done' : reviewReady ? 'current' : 'blocked',
      disabled: !reviewReady
    },
    {
      key: 'reports',
      label: '报告',
      detail: reportReady ? '已生成' : reportCanGenerate ? '可生成' : reportCandidateTask.value ? '待审图专家生成' : '待任务',
      state: reportReady ? 'done' : reportCanGenerate ? 'current' : 'blocked',
      disabled: !reportCandidateTask.value && !reportReady
    }
  ]
})
const reportSections = computed(() => parseReportSections(reportContent.value))
const reportTitle = computed(() => reportSections.value.find((section) => section.level === 1)?.title ?? '审查报告')
const reportBodySections = computed(() => reportSections.value.filter((section) => section.level === 2))
const reportSummary = computed(() => selectedReportVersion.value ? parseSummary(selectedReportVersion.value) : {})
const reportEntityEvidenceCount = computed(() => selectedReportIssues.value.filter((issue) => issue.entityRef).length)
const reportLayerEvidenceCount = computed(() => selectedReportIssues.value.filter((issue) => !issue.entityRef && issue.layerName).length)
const reportStructuredEvidenceCount = computed(() => selectedReportIssues.value.reduce((sum, issue) => sum + (issue.evidences?.length ?? 0), 0))
const reportHighIssueCount = computed(() => selectedReportIssues.value.filter((issue) => issue.severity === 'HIGH').length)
const compareTextChangeCount = computed(() => (compareResult.value?.addedTexts.length ?? 0) + (compareResult.value?.removedTexts.length ?? 0))
const compareLayerChangeCount = computed(() => (compareResult.value?.addedLayers.length ?? 0) + (compareResult.value?.removedLayers.length ?? 0))
const compareBlockChangeCount = computed(() => (compareResult.value?.addedBlocks.length ?? 0) + (compareResult.value?.removedBlocks.length ?? 0))
const compareRiskCount = computed(() => compareResult.value?.riskHints.length ?? 0)
const knowledgeGraphNodes = computed(() => knowledgeGraph.value?.nodes ?? [])
const filteredKnowledgeGraphNodes = computed(() => filterKnowledgeGraphNodes(knowledgeGraphNodes.value, knowledgeSearch.value))
const knowledgeNodePage = ref(1)
const knowledgeNodePageSize = 8
const knowledgeNodeTotalPages = computed(() => Math.max(1, Math.ceil(filteredKnowledgeGraphNodes.value.length / knowledgeNodePageSize)))
const pagedKnowledgeGraphNodes = computed(() => {
  const page = Math.min(Math.max(1, knowledgeNodePage.value), knowledgeNodeTotalPages.value)
  return filteredKnowledgeGraphNodes.value.slice((page - 1) * knowledgeNodePageSize, page * knowledgeNodePageSize)
})
const knowledgeGraphEdges = computed(() => {
  const visibleIds = new Set(filteredKnowledgeGraphNodes.value.map((node) => node.id))
  return (knowledgeGraph.value?.edges ?? []).filter((edge) => visibleIds.has(edge.from) && visibleIds.has(edge.to))
})
const knowledgeGraphElements = computed(() => buildKnowledgeGraphElements(knowledgeGraph.value, knowledgeSearch.value))
const knowledgeCoverageText = computed(() => summarizeKnowledgeCoverage(knowledgeGraph.value))
const knowledgeNodeTypeCounts = computed(() => filteredKnowledgeGraphNodes.value.reduce<Record<string, number>>((counts, node) => {
  counts[node.type] = (counts[node.type] ?? 0) + 1
  return counts
}, {}))
const knowledgeRuleCoverageText = computed(() => `${knowledgeGraph.value?.ruleCoveragePercent ?? 0}%`)
const navIconComponents: Record<string, Component> = {
  'activity': Activity,
  'badge-alert': BadgeAlert,
  'file-bar-chart': FileBarChart,
  'folder-kanban': FolderKanban,
  'layout-dashboard': LayoutDashboard,
  'network': Network,
  'shield-check': ShieldCheck,
  'users-round': UsersRound,
}
const visibleNavigation = computed(() => visibleNavItems(authenticated.value, can))
const activeNavItem = computed(() => visibleNavigation.value.find((item) => item.key === tab.value))
const pageChrome = computed(() => {
  const issueCount = selectedTaskDetailIssues.value.length
  const projectLabel = selectedProject.value?.name ?? '未选择项目'
  const drawingLabel = selectedDrawing.value?.drawingNo ?? '未选择图纸'
  const versionLabelText = currentVersion.value?.versionNo ?? '未选择版本'
  const labels: Record<MainTab, { eyebrow: string; title: string; detail: string }> = {
    dashboard: {
      eyebrow: 'Overview',
      title: '统计看板',
      detail: `项目 ${dashboard.value?.projectCount ?? 0} 个，未关闭问题 ${dashboard.value?.openIssueCount ?? 0} 项`,
    },
    projects: {
      eyebrow: 'Project archive',
      title: '项目与图纸',
      detail: `${projectLabel} / ${drawingLabel} / ${versionLabelText}`,
    },
    issues: {
      eyebrow: 'Review workspace',
      title: '问题闭环',
      detail: selectedTaskDetail.value ? `${taskStageLabel(selectedTaskDetail.value)} / ${issueCount} 项问题` : '选择版本后发起审查任务',
    },
    reports: {
      eyebrow: 'Reports',
      title: '报告与对比',
      detail: selectedReportTask.value ? taskLabel(selectedReportTask.value) : '生成审查报告并对比版本差异',
    },
    knowledge: {
      eyebrow: 'Knowledge graph',
      title: '知识图谱',
      detail: knowledgeGraph.value ? knowledgeCoverageText.value : '规则与知识条款关系',
    },
    users: {
      eyebrow: 'Access control',
      title: '账号与用户',
      detail: currentUser.value ? `${roleName(currentUser.value.role)} / ${currentUser.value.username}` : '管理账号、角色与项目成员',
    },
    audit: {
      eyebrow: 'Audit trail',
      title: '审计日志',
      detail: `${auditPage.value?.total ?? 0} 条关键操作记录`,
    },
    status: {
      eyebrow: 'Runtime health',
      title: '系统状态',
      detail: systemHealth.value ? healthStatusLabel(systemHealth.value.status) : '检查后端、队列、存储和 Worker',
    },
  }
  return labels[tab.value]
})

function versionLabel(version: DrawingVersion): string {
  const drawing = drawings.value.find((item) => item.id === version.drawingId)
  const drawingNo = drawing?.drawingNo ?? '图纸'
  const fileName = version.fileName ? ` / ${version.fileName}` : ''
  return `${drawingNo} ${version.versionNo} / ${parseStatusLabel(version.parseStatus)} / 版本号 ${shortId(version.id)}${fileName}`
}

function projectOptionLabel(project: Project): string {
  const shipNo = project.shipNo || '未填船号'
  return `${project.name} / 项目号 ${shortId(project.id)} / 船号 ${shipNo}`
}

function drawingOptionLabel(drawing: Drawing): string {
  const project = projects.value.find((item) => item.id === drawing.projectId)
  return `${drawing.drawingNo} ${drawing.title} / 项目 ${shortId(drawing.projectId)} / 记录号 ${shortId(drawing.id)}${project ? ` / ${project.name}` : ''}`
}

function parseStatusLabel(status: string): string {
  return uiParseStatusLabel(status)
}

function parseSummary(version: DrawingVersion): Record<string, unknown> {
  try {
    return JSON.parse(version.parseSummaryJson || '{}')
  } catch {
    return {}
  }
}

function summaryNumber(key: string): number {
  const value = reportSummary.value[key]
  return typeof value === 'number' ? value : 0
}

function signedNumber(value: number): string {
  return value > 0 ? `+${value}` : `${value}`
}

function compareListText(items: string[]): string {
  return items.length ? items.join('、') : '无'
}

function healthItem(key: string, name: string, component: HealthComponent | undefined, required: boolean): HealthItem {
  const status = component?.status || 'unknown'
  return {
    key,
    name: component?.name || name,
    status,
    required: component?.required ?? required,
    detail: healthDetail(component),
    endpoint: component?.baseUrl || component?.url || '-'
  }
}

function healthDetail(component: HealthComponent | undefined): string {
  if (!component) return '尚未返回该组件状态'
  if (component.error) return `错误：${component.error}`
  const parts = []
  if (component.statusCode) parts.push(`health HTTP ${component.statusCode}`)
  if (component.capabilitiesStatusCode) parts.push(`capabilities HTTP ${component.capabilitiesStatusCode}`)
  const capabilities = compactValue(component.capabilities)
  const health = compactValue(component.health)
  if (capabilities) parts.push(`能力：${capabilities}`)
  else if (health) parts.push(`状态：${health}`)
  else {
    const componentSummary = compactValue(component)
    if (componentSummary) parts.push(`状态：${componentSummary}`)
  }
  return parts.join('；') || '状态已返回，暂无更多细节'
}

function compactValue(value: unknown): string {
  if (value == null) return ''
  if (typeof value === 'string') return shorten(value)
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  if (Array.isArray(value)) return shorten(value.map((item) => compactValue(item)).filter(Boolean).join(', '))
  if (typeof value === 'object') {
    const record = value as Record<string, unknown>
    const preferredKeys = ['status', 'mode', 'bucket', 'endpoint', 'root', 'cacheRoot', 'queuedCount', 'processingCount', 'localQueuedCount', 'activeCount', 'workerRunning', 'engine', 'engineAvailable', 'modelConfigured', 'modelPath', 'commandAvailable', 'formats', 'version']
    const preferred = preferredKeys
      .filter((key) => record[key] != null)
      .map((key) => `${key}=${compactValue(record[key])}`)
    if (preferred.length) return shorten(preferred.join('，'))
    return shorten(JSON.stringify(record))
  }
  return shorten(String(value))
}

function shorten(value: string, length = 160): string {
  return value.length > length ? `${value.slice(0, length)}...` : value
}

function healthStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    ok: '正常',
    degraded: '部分可用',
    down: '不可用',
    unknown: '未知'
  }
  return labels[status] ?? status
}

function healthStatusClass(status: string): string {
  const normalized = ['ok', 'degraded', 'down'].includes(status) ? status : 'unknown'
  return `health-card ${normalized}`
}

function formatTime(value?: string | null): string {
  if (!value) return '-'
  const time = new Date(value)
  return Number.isNaN(time.getTime()) ? value : time.toLocaleString()
}

function parseReportSections(markdown: string): ReportSection[] {
  const sections: Array<ReportSection & { pendingLines: string[] }> = []
  let current: (ReportSection & { pendingLines: string[] }) | null = null
  for (const line of markdown.split(/\r?\n/)) {
    const heading = /^(#{1,2})\s+(.+)$/.exec(line)
    if (heading) {
      current = { title: heading[2].trim(), level: heading[1].length, rawLines: [], pendingLines: [], blocks: [] }
      sections.push(current)
      continue
    }
    if (current) {
      current.rawLines.push(line)
      current.pendingLines.push(line)
    }
  }
  return sections.map((section) => ({
    title: section.title,
    level: section.level,
    rawLines: section.rawLines,
    blocks: parseReportBlocks(section.pendingLines)
  }))
}

function parseReportBlocks(lines: string[]): ReportBlock[] {
  const blocks: ReportBlock[] = []
  let index = 0
  while (index < lines.length) {
    const line = lines[index]
    if (!line.trim()) {
      index += 1
      continue
    }
    if (line.startsWith('### ')) {
      blocks.push({ type: 'subheading', text: line.replace(/^###\s+/, '').trim() })
      index += 1
      continue
    }
    if (line.trim().startsWith('|')) {
      const tableLines: string[] = []
      while (index < lines.length && lines[index].trim().startsWith('|')) {
        tableLines.push(lines[index])
        index += 1
      }
      const table = parseReportTable(tableLines)
      if (table) blocks.push(table)
      continue
    }
    if (line.trim().startsWith('- ')) {
      const items: string[] = []
      while (index < lines.length && lines[index].trim().startsWith('- ')) {
        items.push(formatReportText(lines[index].trim().slice(2)))
        index += 1
      }
      blocks.push({ type: 'list', items })
      continue
    }
    const paragraph: string[] = []
    while (
      index < lines.length
      && lines[index].trim()
      && !lines[index].startsWith('### ')
      && !lines[index].trim().startsWith('|')
      && !lines[index].trim().startsWith('- ')
    ) {
      paragraph.push(lines[index].trim())
      index += 1
    }
    blocks.push({ type: 'paragraph', text: formatReportText(paragraph.join(' ')) })
  }
  return blocks
}

function parseReportTable(lines: string[]): ReportBlock | null {
  if (lines.length < 2) return null
  const headers = splitMarkdownRow(lines[0])
  const rows = lines.slice(isTableDivider(lines[1]) ? 2 : 1).map(splitMarkdownRow)
  return { type: 'table', headers, rows }
}

function splitMarkdownRow(line: string): string[] {
  let value = line.trim()
  if (value.startsWith('|')) value = value.slice(1)
  if (value.endsWith('|')) value = value.slice(0, -1)
  const cells: string[] = []
  let current = ''
  let escaped = false
  for (const char of value) {
    if (char === '|' && !escaped) {
      cells.push(formatReportText(current.trim()))
      current = ''
      continue
    }
    if (char === '\\' && !escaped) {
      escaped = true
      current += char
      continue
    }
    escaped = false
    current += char
  }
  cells.push(formatReportText(current.trim()))
  return cells
}

function isTableDivider(line: string): boolean {
  return /^\|?[\s:-]+\|[\s|:-]*$/.test(line.trim())
}

function formatReportText(value: string): string {
  return value.replace(/\\\|/g, '|').replace(/<br\s*\/?>/gi, '\n')
}

function taskLabel(task: ReviewTask): string {
  return `任务 ${shortId(task.id)} / ${taskStageLabel(task)} / ${task.issueCount}个问题 / ${taskVersionLabel(task)}`
}

function issueStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    OPEN: '待处理',
    IN_PROGRESS: '整改中',
    READY_FOR_REVIEW: '待复核',
    CLOSED: '已关闭'
  }
  return labels[status] ?? status
}

function issueSeverityLabel(severity: string): string {
  const labels: Record<string, string> = {
    HIGH: '高风险',
    MEDIUM: '中风险',
    LOW: '低风险',
    INFO: '提示'
  }
  return labels[severity] ?? severity
}

function remediationActionLabel(action: string): string {
  const labels: Record<string, string> = {
    START_REMEDIATION: '开始整改',
    SUBMIT_FOR_REVIEW: '提交复核',
    CLOSE: '关闭问题',
    REOPEN: '重新打开',
    MARK_OPEN: '标记待处理',
    ASSIGN: '指派经办人',
    COMMENT: '补充说明',
    UPDATE: '更新'
  }
  return labels[action] ?? action
}

function taskVersionLabel(task: ReviewTask): string {
  const version = versions.value.find((item) => item.id === task.versionId)
  return version ? versionLabel(version) : task.versionId
}

function taskAutomationLabel(task: ReviewTask): string {
  const modes = []
  if (task.autoVision) modes.push('视觉')
  if (task.autoOcr) modes.push('OCR')
  if (!modes.length) return '自动证据：未启用'
  const render = task.forceRender ? ' / 强制重渲染' : ''
  return `自动证据：${modes.join('+')}${render}`
}

function taskStageLabel(task: ReviewTask): string {
  return uiTaskStageLabel(task)
}

function stepStatusLabel(status: string): string {
  return uiStepStatusLabel(status)
}

function taskStatusModel(task: ReviewTask) {
  return taskStatusById.value.get(task.id) ?? buildReviewTaskStatus(task)
}

function taskStepClass(step: ReviewTaskStep): string {
  return `task-step ${step.status.toLowerCase()}`
}

function taskProgressPercent(task?: ReviewTask | null): number {
  if (!task) return 0
  const steps = task.steps ?? []
  if (!steps.length) return task.status === 'FINISHED' ? 100 : task.status === 'FAILED' ? 100 : 8
  const completed = steps.filter((step) => step.status === 'SUCCESS' || step.status === 'SKIPPED').length
  const runningCredit = steps.some((step) => step.status === 'RUNNING') ? 0.5 : 0
  return Math.min(100, Math.max(8, Math.round(((completed + runningCredit) / steps.length) * 100)))
}

function workflowStepClass(step: WorkflowStep): string {
  return `workflow-step ${step.state}`
}

function contextCardClass(card: ContextCard): string {
  return `context-card ${card.tone}`
}

function taskStatusPanelClass(): string {
  return `task-status-panel review-status-console ${currentTaskStatus.value.tone}`
}

function navigateTo(item: MainTab) {
  tab.value = item
  surface.value = item
  if (item === 'knowledge') refreshKnowledgeGraph()
}

function openLoginSurface() {
  if (surface.value !== 'login') loginReturnTab.value = tab.value
  surface.value = 'login'
  if (!authenticated.value) loginState.label = '请输入账号和密码登录'
}

function leaveLoginSurface() {
  surface.value = resolveAfterLoginTarget(surface.value, loginReturnTab.value)
  if (!authenticated.value) loginState.label = '未登录'
}

function openAccountSurface() {
  if (!authenticated.value) {
    openLoginSurface()
    return
  }
  navigateTo('users')
}

function activateContextCard(key: ContextCard['key']) {
  if (key === 'task') {
    navigateTo('issues')
    return
  }
  navigateTo('projects')
}

function activateWorkflowStep(key: string) {
  if (key === 'status') {
    navigateTo('status')
    return
  }
  if (key === 'login') {
    openLoginSurface()
    return
  }
  if (key === 'project' || key === 'version') {
    navigateTo('projects')
    return
  }
  if (key === 'review' || key === 'issues') {
    if (currentVersion.value) {
      selectedReviewVersion.value = currentVersion.value.id
      previewVersionId.value = currentVersion.value.id
    }
    navigateTo('issues')
    return
  }
  if (key === 'reports') {
    if (reportCandidateTask.value) selectedTask.value = reportCandidateTask.value.id
    navigateTo('reports')
  }
}

function setProjectInspectorTab(tabName: 'detail' | 'create' | 'members') {
  projectInspectorTab.value = tabName
}

function setProjectCreateMode(mode: 'project' | 'drawing' | 'version') {
  projectCreateMode.value = mode
  projectInspectorTab.value = 'create'
  projectCommandPanel.value = mode
}

function syncProjectSelection() {
  if (selectedProject.value && !drawingForm.projectId) {
    drawingForm.projectId = selectedProject.value.id
  }
  if (selectedDrawing.value) {
    uploadForm.drawingId = selectedDrawing.value.id
  }
  if (currentVersion.value) {
    selectedReviewVersion.value = currentVersion.value.id
    previewVersionId.value = currentVersion.value.id
  }
}

function openProjectCommand(panel: typeof projectCommandPanel.value) {
  projectCommandPanel.value = projectCommandPanel.value === panel ? '' : panel
  if (panel === 'drawing' && selectedProject.value) drawingForm.projectId = selectedProject.value.id
  if (panel === 'version' && selectedDrawing.value) uploadForm.drawingId = selectedDrawing.value.id
  if (panel === 'members') refreshProjectMembers()
}

function closeProjectCommand() {
  projectCommandPanel.value = ''
}

function setPickerPage(kind: 'project' | 'drawing' | 'version', delta: number) {
  const total = projectPickerTotalPages.value[kind]
  projectPickerPage[kind] = Math.min(total, Math.max(1, projectPickerPage[kind] + delta))
}

function confirmProjectSwitch() {
  if (currentVersion.value) {
    selectedReviewVersion.value = currentVersion.value.id
    previewVersionId.value = currentVersion.value.id
  }
  closeProjectCommand()
}

function selectProject(project: Project) {
  drawingForm.projectId = project.id
  projectInspectorTab.value = 'detail'
  const drawing = drawings.value.find((item) => item.projectId === project.id)
  if (drawing) selectDrawing(drawing)
}

function selectDrawing(drawing: Drawing) {
  uploadForm.drawingId = drawing.id
  drawingForm.projectId = drawing.projectId
  projectInspectorTab.value = 'detail'
  const version = versions.value.find((item) => item.drawingId === drawing.id)
  if (version) selectVersion(version)
}

function selectVersion(version: DrawingVersion) {
  uploadForm.drawingId = version.drawingId
  selectedReviewVersion.value = version.id
  previewVersionId.value = version.id
  projectInspectorTab.value = 'detail'
  if (!compare.leftId) compare.leftId = version.id
}

function shortId(value?: string): string {
  if (!value) return '-'
  return value.length > 12 ? value.slice(0, 12) : value
}

async function refreshAll() {
  await refreshSystemHealth()
  if (!api.token) return
  loading.value = true
  try {
    const [d, p, dr, v, t, i, r] = await Promise.all([
      api.request<Dashboard>('/api/dashboard'),
      api.request<Project[]>('/api/projects'),
      api.request<Drawing[]>('/api/drawings'),
      api.request<DrawingVersion[]>('/api/versions'),
      api.request<ReviewTask[]>('/api/review-tasks'),
      api.request<ReviewIssue[]>('/api/issues'),
      api.request<ReviewRule[]>('/api/rules').catch(() => []),
    ])
    dashboard.value = d
    projects.value = p
    drawings.value = dr
    versions.value = v
    tasks.value = t
    issues.value = i
    reviewRules.value = r
    if (!drawingForm.projectId || !p.some((project) => project.id === drawingForm.projectId)) {
      drawingForm.projectId = p[0]?.id ?? ''
    }
    const availableDrawings = dr.filter((drawing) => !drawingForm.projectId || drawing.projectId === drawingForm.projectId)
    if (!uploadForm.drawingId || !dr.some((drawing) => drawing.id === uploadForm.drawingId)) {
      uploadForm.drawingId = availableDrawings[0]?.id ?? dr[0]?.id ?? ''
    }
    const availableVersions = v.filter((version) => !uploadForm.drawingId || version.drawingId === uploadForm.drawingId)
    if (!selectedReviewVersion.value || !v.some((version) => version.id === selectedReviewVersion.value)) {
      selectedReviewVersion.value = availableVersions[0]?.id ?? v[0]?.id ?? ''
    }
    if (!previewVersionId.value || !v.some((version) => version.id === previewVersionId.value)) {
      previewVersionId.value = selectedReviewVersion.value || availableVersions[0]?.id || v[0]?.id || ''
    }
    if (!selectedTask.value || !t.some((task) => task.id === selectedTask.value)) {
      selectedTask.value = t[0]?.id ?? ''
    }
    if (!selectedTaskDetailId.value || !t.some((task) => task.id === selectedTaskDetailId.value)) {
      selectedTaskDetailId.value = selectedTask.value || t[0]?.id || ''
    }
    const comparableVersions = availableVersions.length ? availableVersions : v
    if (!compare.leftId || !comparableVersions.some((version) => version.id === compare.leftId)) {
      compare.leftId = comparableVersions[0]?.id ?? ''
    }
    if (!compare.rightId || !comparableVersions.some((version) => version.id === compare.rightId)) {
      compare.rightId = comparableVersions[1]?.id ?? comparableVersions[0]?.id ?? ''
    }
    if (compare.leftId === compare.rightId && comparableVersions.length > 1) {
      compare.rightId = comparableVersions.find((version) => version.id !== compare.leftId)?.id ?? compare.rightId
    }
    dashboardRulePage.value = 1
    await refreshPreview()
  } finally {
    loading.value = false
  }
}

function delay(ms: number) {
  return new Promise((resolve) => window.setTimeout(resolve, ms))
}

async function waitForTask(taskId: string) {
  for (let index = 0; index < 40; index += 1) {
    await delay(1200)
    await refreshAll()
    const task = tasks.value.find((item) => item.id === taskId)
    if (task?.status === 'FINISHED' || task?.status === 'FAILED') return
  }
}

async function refreshEntities() {
  if (!previewVersionId.value || !api.token) {
    entities.value = []
    return
  }
  entities.value = await api.request<ParsedEntity[]>(`/api/versions/${previewVersionId.value}/entities`)
}

async function refreshVersionEvidences() {
  if (!previewVersionId.value || !api.token) {
    versionEvidences.value = []
    return
  }
  const [vision, ocr] = await Promise.all([
    api.request<ReviewEvidence[]>(`/api/versions/${previewVersionId.value}/evidences?type=YOLO_SYMBOL`),
    api.request<ReviewEvidence[]>(`/api/versions/${previewVersionId.value}/evidences?type=OCR_TEXT`)
  ])
  versionEvidences.value = [...vision, ...ocr]
}

function messageOf(value: unknown): string {
  return value instanceof Error ? value.message : String(value)
}

async function refreshSystemHealth() {
  healthLoading.value = true
  healthMessage.value = ''
  try {
    systemHealth.value = await api.request<SystemHealth>('/api/health')
  } catch (reason) {
    healthMessage.value = `系统状态获取失败：${messageOf(reason)}`
  } finally {
    healthLoading.value = false
  }
}

async function refreshAudit(page = auditPage.value?.page ?? 0) {
  if (!can('AUDIT_VIEW')) {
    auditPage.value = null
    return
  }
  const params = new URLSearchParams({
    page: String(Math.max(0, page)),
    size: '50'
  })
  if (auditFilters.actor.trim()) params.set('actor', auditFilters.actor.trim())
  if (auditFilters.action.trim()) params.set('action', auditFilters.action.trim())
  if (auditFilters.targetType.trim()) params.set('targetType', auditFilters.targetType.trim())
  auditLoading.value = true
  auditMessage.value = ''
  try {
    auditPage.value = await api.request<AuditLogPage>(`/api/audit-logs?${params.toString()}`)
  } catch (reason) {
    auditMessage.value = `审计日志获取失败：${messageOf(reason)}`
  } finally {
    auditLoading.value = false
  }
}

async function refreshManagedUsers() {
  if (!can('USER_MANAGE')) {
    managedUsers.value = []
    return
  }
  userManagementLoading.value = true
  userManagementMessage.value = ''
  try {
    managedUsers.value = await api.request<ManagedUser[]>('/api/users')
    if (!selectedManagedUserId.value || !managedUsers.value.some((user) => user.id === selectedManagedUserId.value)) {
      selectedManagedUserId.value = managedUsers.value[0]?.id ?? ''
    }
    const selected = managedUsers.value.find((user) => user.id === selectedManagedUserId.value)
    if (selected) fillManagedUserForm(selected)
  } catch (reason) {
    userManagementMessage.value = `用户列表获取失败：${messageOf(reason)}`
  } finally {
    userManagementLoading.value = false
  }
}

async function refreshProjectMembers() {
  if (!can('PROJECT_MEMBER_MANAGE') || !selectedProject.value) {
    projectMembers.value = []
    selectedProjectMemberUserId.value = ''
    return
  }
  projectMemberLoading.value = true
  projectMemberMessage.value = ''
  try {
    projectMembers.value = await api.request<ProjectMember[]>(`/api/projects/${selectedProject.value.id}/members`)
    if (!availableProjectMemberUsers.value.some((user) => user.id === selectedProjectMemberUserId.value)) {
      selectedProjectMemberUserId.value = availableProjectMemberUsers.value[0]?.id ?? ''
    }
  } catch (reason) {
    projectMemberMessage.value = `项目成员获取失败：${messageOf(reason)}`
  } finally {
    projectMemberLoading.value = false
  }
}

async function addProjectMember() {
  if (!selectedProject.value || !selectedProjectMemberUserId.value) return
  projectMemberLoading.value = true
  projectMemberMessage.value = ''
  try {
    const added = await api.request<ProjectMember>(`/api/projects/${selectedProject.value.id}/members`, {
      method: 'POST',
      body: JSON.stringify({ userId: selectedProjectMemberUserId.value })
    })
    await refreshProjectMembers()
    projectMemberMessage.value = `已将 ${added.displayName} 加入当前项目`
  } catch (reason) {
    projectMemberMessage.value = `添加项目成员失败：${messageOf(reason)}`
  } finally {
    projectMemberLoading.value = false
  }
}

async function removeProjectMember(member: ProjectMember) {
  if (!selectedProject.value) return
  projectMemberLoading.value = true
  projectMemberMessage.value = ''
  try {
    await api.request(`/api/projects/${selectedProject.value.id}/members/${member.userId}`, {
      method: 'DELETE'
    })
    await refreshProjectMembers()
    projectMemberMessage.value = `已移除项目成员：${member.displayName}`
  } catch (reason) {
    projectMemberMessage.value = `移除项目成员失败：${messageOf(reason)}`
  } finally {
    projectMemberLoading.value = false
  }
}

function fillManagedUserForm(user: ManagedUser) {
  selectedManagedUserId.value = user.id
  userEditForm.displayName = user.displayName
  userEditForm.role = user.role
  userEditForm.enabled = user.enabled
  resetPasswordForm.newPassword = ''
  userManagementMessage.value = ''
}

async function createManagedUser() {
  userManagementLoading.value = true
  userManagementMessage.value = ''
  try {
    const created = await api.request<ManagedUser>('/api/users', {
      method: 'POST',
      body: JSON.stringify(userCreateForm)
    })
    userCreateForm.username = ''
    userCreateForm.displayName = ''
    userCreateForm.password = ''
    userCreateForm.role = 'VIEWER'
    userCreateForm.enabled = true
    await refreshManagedUsers()
    fillManagedUserForm(created)
    userManagementMessage.value = `已创建用户：${created.username}`
  } catch (reason) {
    userManagementMessage.value = `创建用户失败：${messageOf(reason)}`
  } finally {
    userManagementLoading.value = false
  }
}

async function updateManagedUser() {
  if (!selectedManagedUser.value) return
  userManagementLoading.value = true
  userManagementMessage.value = ''
  try {
    const updated = await api.request<ManagedUser>(`/api/users/${selectedManagedUser.value.id}`, {
      method: 'PATCH',
      body: JSON.stringify(userEditForm)
    })
    await refreshManagedUsers()
    fillManagedUserForm(updated)
    userManagementMessage.value = `已更新用户：${updated.username}`
  } catch (reason) {
    userManagementMessage.value = `更新用户失败：${messageOf(reason)}`
  } finally {
    userManagementLoading.value = false
  }
}

async function resetManagedPassword() {
  if (!selectedManagedUser.value) return
  userManagementLoading.value = true
  userManagementMessage.value = ''
  try {
    await api.request(`/api/users/${selectedManagedUser.value.id}/reset-password`, {
      method: 'POST',
      body: JSON.stringify({ newPassword: resetPasswordForm.newPassword })
    })
    resetPasswordForm.newPassword = ''
    await refreshManagedUsers()
    userManagementMessage.value = `已重置 ${selectedManagedUser.value.username} 的密码，并撤销其现有会话`
  } catch (reason) {
    userManagementMessage.value = `重置密码失败：${messageOf(reason)}`
  } finally {
    userManagementLoading.value = false
  }
}

async function changeOwnPassword() {
  accountMessage.value = ''
  if (changePasswordForm.newPassword !== changePasswordForm.confirmPassword) {
    accountMessage.value = '两次输入的新密码不一致'
    return
  }
  try {
    await api.request('/api/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({
        currentPassword: changePasswordForm.currentPassword,
        newPassword: changePasswordForm.newPassword
      })
    })
    changePasswordForm.currentPassword = ''
    changePasswordForm.newPassword = ''
    changePasswordForm.confirmPassword = ''
    clearSession()
    loginState.label = '密码已修改，请使用新密码重新登录'
    accountMessage.value = '密码已修改，所有会话已撤销，请使用新密码重新登录'
    tab.value = 'dashboard'
    surface.value = 'dashboard'
    loginReturnTab.value = 'dashboard'
  } catch (reason) {
    accountMessage.value = `修改密码失败：${messageOf(reason)}`
  }
}

function auditDetail(detailJson: string): string {
  if (!detailJson) return '-'
  try {
    return JSON.stringify(JSON.parse(detailJson))
  } catch {
    return detailJson
  }
}

function releasePreviewFileUrl() {
  if (previewFileUrl.value) URL.revokeObjectURL(previewFileUrl.value)
  previewFileUrl.value = ''
  previewFileVersionId = ''
}

async function refreshPreviewFile(force = false) {
  const requestId = ++previewFileRequestId
  const version = previewVersion.value
  if (!force && version && previewFileUrl.value && previewFileVersionId === version.id) return
  releasePreviewFileUrl()
  previewFileError.value = ''
  if (!previewVersionId.value || !api.token || !version) return
  if (!isDxfPreview.value) {
    previewFileError.value = '正式预览当前仅支持DXF；DWG需要先通过LibreDWG/ODA转换生成DXF预览文件。'
    return
  }
  try {
    const blob = await api.blob(`/api/versions/${previewVersionId.value}/file`)
    if (requestId !== previewFileRequestId) return
    previewFileUrl.value = URL.createObjectURL(blob)
    previewFileVersionId = version.id
  } catch (reason) {
    if (requestId !== previewFileRequestId) return
    previewFileError.value = messageOf(reason)
  }
}

async function refreshPreview(resetDiagnostics = false) {
  if (resetDiagnostics) showCanvasDiagnostics.value = false
  await Promise.all([refreshEntities(), refreshPreviewFile(resetDiagnostics), refreshVersionEvidences()])
}

async function login() {
  authLoading.value = true
  try {
    const result = await api.login(loginState.username, loginState.password)
    applyAccessProfile({ user: result.user, permissions: result.permissions, sessionExpiresAt: result.expiresAt })
    await refreshAll()
  } catch (reason) {
    clearSession()
    loginState.label = `登录失败：${messageOf(reason)}`
  } finally {
    authLoading.value = false
  }
}

async function logout() {
  try {
    await api.request('/api/auth/logout', { method: 'POST' })
  } catch {
    // Local cleanup still applies when the session is already expired.
  }
  clearSession()
  dashboard.value = null
  projects.value = []
  drawings.value = []
  versions.value = []
  tasks.value = []
  issues.value = []
  entities.value = []
  versionEvidences.value = []
  releasePreviewFileUrl()
  tab.value = 'dashboard'
  surface.value = 'dashboard'
  loginReturnTab.value = 'dashboard'
}

async function createProject() {
  const project = await api.request<Project>('/api/projects', { method: 'POST', body: JSON.stringify(projectForm) })
  drawingForm.projectId = project.id
  await refreshAll()
}

async function createDrawing() {
  const drawing = await api.request<Drawing>('/api/drawings', { method: 'POST', body: JSON.stringify(drawingForm) })
  uploadForm.drawingId = drawing.id
  await refreshAll()
}

async function uploadVersion() {
  if (!uploadForm.file) throw new Error('请选择DXF或DWG文件')
  const body = new FormData()
  body.set('drawingId', uploadForm.drawingId)
  body.set('versionNo', uploadForm.versionNo)
  body.set('file', uploadForm.file)
  const version = await api.request<DrawingVersion>('/api/versions/upload', { method: 'POST', body })
  previewVersionId.value = version.id
  selectedReviewVersion.value = version.id
  compare.leftId ||= version.id
  await refreshAll()
}

async function runReview() {
  const task = await api.request<ReviewTask>('/api/review-tasks', {
    method: 'POST',
    body: JSON.stringify({
      versionId: selectedReviewVersion.value,
      autoVision: reviewOptions.autoVision,
      autoOcr: reviewOptions.autoOcr,
      forceRender: reviewOptions.forceRender,
      visionConfidence: Number(reviewOptions.visionConfidence),
      ocrConfidence: Number(reviewOptions.ocrConfidence)
    })
  })
  selectedTask.value = task.id
  selectedTaskDetailId.value = task.id
  previewVersionId.value = selectedReviewVersion.value
  tab.value = 'issues'
  await refreshAll()
  await waitForTask(task.id)
}

async function importDemoSample() {
  demoImporting.value = true
  demoImportMessage.value = '正在创建演示项目、图纸、两个版本和审查任务...'
  try {
    const result = await api.request<DemoImportResponse>('/api/demo/import-sample', { method: 'POST' })
    drawingForm.projectId = result.project.id
    uploadForm.drawingId = result.drawing.id
    selectedReviewVersion.value = result.leftVersion.id
    previewVersionId.value = result.leftVersion.id
    selectedTask.value = result.leftTask.id
    selectedTaskDetailId.value = result.leftTask.id
    compare.leftId = result.leftVersion.id
    compare.rightId = result.rightVersion.id
    compareResult.value = null
    compareMessage.value = ''
    tab.value = 'issues'
    demoImportMessage.value = `${result.message} 正在等待审查任务完成...`
    await refreshAll()
    await waitForTask(result.leftTask.id)
    await waitForTask(result.rightTask.id)
    selectedReviewVersion.value = result.leftVersion.id
    previewVersionId.value = result.leftVersion.id
    selectedTask.value = result.leftTask.id
    selectedTaskDetailId.value = result.leftTask.id
    compare.leftId = result.leftVersion.id
    compare.rightId = result.rightVersion.id
    await refreshAll()
    await refreshKnowledgeGraph()
    demoImportMessage.value = '演示样例导入完成：可查看问题定位、生成报告，并在“报告与对比”中执行版本对比。'
  } catch (reason) {
    demoImportMessage.value = `演示样例导入失败：${messageOf(reason)}`
  } finally {
    demoImporting.value = false
  }
}

async function runMultimodalDemoReview() {
  const versionId = selectedReviewVersion.value || currentVersion.value?.id || ''
  if (!versionId) {
    multimodalDemoMessage.value = '请先导入演示样例或选择一个图纸版本'
    return
  }
  multimodalDemoRunning.value = true
  multimodalDemoMessage.value = '正在发起自动 Vision/OCR 多模态审查任务...'
  try {
    const task = await api.request<ReviewTask>('/api/review-tasks', {
      method: 'POST',
      body: JSON.stringify({
        versionId,
        autoVision: true,
        autoOcr: true,
        forceRender: false,
        visionConfidence: Number(reviewOptions.visionConfidence),
        ocrConfidence: Number(reviewOptions.ocrConfidence)
      })
    })
    selectedReviewVersion.value = versionId
    selectedTask.value = task.id
    selectedTaskDetailId.value = task.id
    previewVersionId.value = versionId
    tab.value = 'issues'
    await refreshAll()
    await waitForTask(task.id)
    await refreshKnowledgeGraph()
    const finished = tasks.value.find((item) => item.id === task.id)
    if (finished?.status === 'FINISHED') {
      multimodalDemoMessage.value = '多模态审查完成：任务步骤中可查看 RENDER、VISION、OCR、RULES，问题详情可查看 YOLO/OCR/知识条款证据。'
    } else {
      multimodalDemoMessage.value = `多模态审查未完成：${finished?.errorMessage || finished?.status || '未知状态'}`
    }
  } catch (reason) {
    multimodalDemoMessage.value = `多模态审查启动失败：${messageOf(reason)}`
  } finally {
    multimodalDemoRunning.value = false
  }
}

async function refreshKnowledgeGraph() {
  if (!api.token) {
    knowledgeGraph.value = null
    return
  }
  knowledgeLoading.value = true
  knowledgeMessage.value = ''
  try {
    knowledgeGraph.value = await api.request<KnowledgeGraphResponse>('/api/knowledge-clauses/graph')
  } catch (reason) {
    knowledgeMessage.value = `知识图谱加载失败：${messageOf(reason)}`
  } finally {
    knowledgeLoading.value = false
  }
}

async function runVisionDetection() {
  if (!previewVersionId.value) {
    visionMessage.value = '请选择图纸版本'
    return
  }
  if (!visionForm.file) {
    visionMessage.value = '请选择PNG或JPG图片'
    return
  }
  const confidence = Number(visionForm.confidence)
  if (!Number.isFinite(confidence) || confidence <= 0 || confidence > 1) {
    visionMessage.value = '置信度必须在0到1之间'
    return
  }
  const body = new FormData()
  body.set('file', visionForm.file)
  visionDetecting.value = true
  visionMessage.value = ''
  try {
    const generated = await api.request<ReviewEvidence[]>(`/api/versions/${previewVersionId.value}/vision-detect?confidence=${confidence}`, { method: 'POST', body })
    await refreshVersionEvidences()
    visionMessage.value = `视觉检测完成：生成 ${generated.length} 条 YOLO_SYMBOL 证据`
  } catch (reason) {
    visionMessage.value = `视觉检测失败：${messageOf(reason)}`
  } finally {
    visionDetecting.value = false
  }
}

async function runVisionDetectionRendered() {
  if (!previewVersionId.value) {
    visionMessage.value = '请选择图纸版本'
    return
  }
  const confidence = Number(visionForm.confidence)
  if (!Number.isFinite(confidence) || confidence <= 0 || confidence > 1) {
    visionMessage.value = '置信度必须在0到1之间'
    return
  }
  visionDetecting.value = true
  visionMessage.value = ''
  try {
    const generated = await api.request<ReviewEvidence[]>(`/api/versions/${previewVersionId.value}/vision-detect-rendered?confidence=${confidence}`, { method: 'POST' })
    await refreshVersionEvidences()
    visionMessage.value = `基于版本渲染图的视觉检测完成：生成 ${generated.length} 条 YOLO_SYMBOL 证据`
  } catch (reason) {
    visionMessage.value = `基于版本渲染图的视觉检测失败：${messageOf(reason)}`
  } finally {
    visionDetecting.value = false
  }
}

async function runOcrRecognition() {
  if (!previewVersionId.value) {
    ocrMessage.value = '请选择图纸版本'
    return
  }
  if (!ocrForm.file) {
    ocrMessage.value = '请选择PNG或JPG图片'
    return
  }
  const confidence = Number(ocrForm.confidence)
  if (!Number.isFinite(confidence) || confidence < 0 || confidence > 1) {
    ocrMessage.value = '置信度必须在0到1之间'
    return
  }
  const body = new FormData()
  body.set('file', ocrForm.file)
  ocrRecognizing.value = true
  ocrMessage.value = ''
  try {
    const generated = await api.request<ReviewEvidence[]>(`/api/versions/${previewVersionId.value}/ocr-recognize?confidence=${confidence}`, { method: 'POST', body })
    await refreshVersionEvidences()
    ocrMessage.value = `OCR识别完成：生成 ${generated.length} 条 OCR_TEXT 证据`
  } catch (reason) {
    ocrMessage.value = `OCR识别失败：${messageOf(reason)}`
  } finally {
    ocrRecognizing.value = false
  }
}

async function runOcrRecognitionRendered() {
  if (!previewVersionId.value) {
    ocrMessage.value = '请选择图纸版本'
    return
  }
  const confidence = Number(ocrForm.confidence)
  if (!Number.isFinite(confidence) || confidence < 0 || confidence > 1) {
    ocrMessage.value = '置信度必须在0到1之间'
    return
  }
  ocrRecognizing.value = true
  ocrMessage.value = ''
  try {
    const generated = await api.request<ReviewEvidence[]>(`/api/versions/${previewVersionId.value}/ocr-recognize-rendered?confidence=${confidence}`, { method: 'POST' })
    await refreshVersionEvidences()
    ocrMessage.value = `基于版本渲染图的OCR识别完成：生成 ${generated.length} 条 OCR_TEXT 证据`
  } catch (reason) {
    ocrMessage.value = `基于版本渲染图的OCR识别失败：${messageOf(reason)}`
  } finally {
    ocrRecognizing.value = false
  }
}

async function retryTask(task: ReviewTask) {
  const created = await api.request<ReviewTask>(`/api/review-tasks/${task.id}/retry`, { method: 'POST' })
  selectedTask.value = created.id
  selectedTaskDetailId.value = created.id
  previewVersionId.value = created.versionId
  await refreshAll()
  await waitForTask(created.id)
}

async function refreshIssueRemediations(issueId = selectedIssueId.value) {
  if (!issueId) {
    remediationRecords.value = []
    return
  }
  remediationRecords.value = await api.request<RemediationRecord[]>(`/api/issues/${issueId}/remediations`)
}

async function updateIssue(issue: ReviewIssue, status: string, note?: string) {
  await api.request(`/api/issues/${issue.id}`, {
    method: 'PATCH',
    body: JSON.stringify({
      status,
      assignee: remediationForm.assignee || issue.assignee || '',
      note: note ?? remediationForm.note,
      reportId: selectedIssueReportRef.value || remediationForm.reportId || ''
    })
  })
  await refreshAll()
  await refreshIssueRemediations(issue.id)
}

async function applyIssueWorkflow(status: string) {
  if (!selectedIssue.value) {
    remediationMessage.value = '请先选择一个问题'
    return
  }
  remediationLoading.value = true
  remediationMessage.value = ''
  try {
    await updateIssue(selectedIssue.value, status)
    remediationForm.status = status
    remediationForm.note = ''
    remediationMessage.value = `已记录：${issueStatusLabel(status)}`
  } catch (reason) {
    remediationMessage.value = `整改记录失败：${messageOf(reason)}`
  } finally {
    remediationLoading.value = false
  }
}

async function createReport() {
  if (!selectedTask.value) {
    reportActionMessage.value = '请先选择一个已完成的审查任务'
    return
  }
  try {
    const report = await api.request<ReportDocument>('/api/reports', { method: 'POST', body: JSON.stringify({ taskId: selectedTask.value }) })
    reportDocument.value = report
    reportContent.value = report.content
    reportActionMessage.value = ''
    tab.value = 'reports'
    await refreshAll()
  } catch (reason) {
    reportActionMessage.value = `报告生成失败：${messageOf(reason)}`
  }
}

async function createReportForActiveTask() {
  if (!selectedTaskDetail.value) {
    reportActionMessage.value = '当前没有可生成报告的审查任务'
    return
  }
  selectedTask.value = selectedTaskDetail.value.id
  await createReport()
}

function openActiveTaskReport() {
  if (selectedTaskDetail.value) selectedTask.value = selectedTaskDetail.value.id
  tab.value = 'reports'
}

async function compareVersions() {
  compareMessage.value = ''
  if (!compare.leftId || !compare.rightId) {
    compareMessage.value = '请选择两个版本'
    return
  }
  try {
    compareResult.value = await api.request<VersionCompareResponse>(`/api/versions/compare?leftId=${compare.leftId}&rightId=${compare.rightId}`)
    compareMessage.value = '版本对比完成'
    reportActionMessage.value = ''
  } catch (reason) {
    compareMessage.value = `版本对比失败：${messageOf(reason)}`
  }
}

async function copyReport() {
  if (!reportContent.value) return
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(reportContent.value)
    } else if (!copyReportWithTextarea(reportContent.value)) {
      throw new Error('当前浏览器不允许写入剪贴板')
    }
    reportActionMessage.value = '报告 Markdown 已复制'
  } catch (reason) {
    if (copyReportWithTextarea(reportContent.value)) {
      reportActionMessage.value = '报告 Markdown 已复制'
      return
    }
    reportActionMessage.value = `复制失败：${messageOf(reason)}`
  }
}

async function downloadReport() {
  if (!reportDocument.value?.id) {
    reportActionMessage.value = '请先生成报告'
    return
  }
  try {
    const result = await api.download(`/api/reports/${reportDocument.value.id}/download`)
    const name = result.fileName ?? `${reportDocument.value.id}.md`
    saveBlob(result.blob, name)
    reportActionMessage.value = `已从服务端下载 ${name}`
  } catch (reason) {
    reportActionMessage.value = `下载失败：${messageOf(reason)}`
  }
}

function saveBlob(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = name
  anchor.click()
  URL.revokeObjectURL(url)
}

function copyReportWithTextarea(value: string): boolean {
  const textarea = document.createElement('textarea')
  textarea.value = value
  textarea.setAttribute('readonly', 'true')
  textarea.style.position = 'fixed'
  textarea.style.left = '-9999px'
  document.body.appendChild(textarea)
  textarea.select()
  const copied = document.execCommand('copy')
  document.body.removeChild(textarea)
  return copied
}

function selectIssue(issue: ReviewIssue) {
  selectedIssueId.value = issue.id
  previewVersionId.value = issue.versionId
  remediationForm.status = issue.status === 'CLOSED' ? 'OPEN' : issue.status || 'IN_PROGRESS'
  remediationForm.assignee = issue.assignee || ''
  remediationForm.note = ''
  remediationForm.reportId = selectedIssueReportRef.value
  remediationMessage.value = ''
  refreshIssueRemediations(issue.id).catch((reason) => {
    remediationMessage.value = `整改时间线加载失败：${messageOf(reason)}`
  })
}

function resetIssueFilters() {
  issueFilters.severity = ''
  issueFilters.status = ''
  issueFilters.ruleCode = ''
  issueFilters.evidenceType = ''
  issueFilters.query = ''
}

function selectTaskDetail(task: ReviewTask) {
  selectedTaskDetailId.value = task.id
  selectedTask.value = task.id
  previewVersionId.value = task.versionId
}

function coordinateLabel(entity: ParsedEntity): string {
  if (entity.x == null || entity.y == null) return ''
  return ` / 坐标 ${entity.x.toFixed(1)}, ${entity.y.toFixed(1)}`
}

function issueEvidence(issue: ReviewIssue): string {
  const entity = issue.entityRef ? entityById.value.get(issue.entityRef) : undefined
  if (entity) {
    const text = entity.textValue ? ` / 内容 ${entity.textValue}` : ''
    return `图元定位：${entity.entityType} / 图层 ${entity.layerName || '-'}${coordinateLabel(entity)}${text}`
  }
  if (issue.entityRef) {
    return `图元定位：${issue.entityRef}（切换到对应版本后加载详细图元）`
  }
  if (issue.layerName) {
    return `图层定位：${issue.layerName}`
  }
  return '版本级问题：需要结合图纸版本或审查任务上下文确认'
}

function groupedEvidence(issue: ReviewIssue): EvidenceGroup[] {
  if (!issue.evidences?.length) {
    return [{ type: 'LOCATION', label: '定位证据', items: [issueEvidence(issue)] }]
  }
  const order = ['CAD_ENTITY', 'CAD_LAYER', 'CAD_SUMMARY', 'RULE_RESULT', 'KNOWLEDGE_CLAUSE', 'YOLO_SYMBOL', 'OCR_TEXT']
  const groups = new Map<string, string[]>()
  for (const evidence of issue.evidences) {
    const type = evidence.evidenceType || 'UNKNOWN'
    const items = groups.get(type) ?? []
    items.push(formatEvidence(evidence))
    groups.set(type, items)
  }
  return [...groups.entries()]
    .sort(([left], [right]) => orderIndex(order, left) - orderIndex(order, right))
    .map(([type, items]) => ({ type, label: evidenceTypeLabel(type), items }))
}

function orderIndex(order: string[], value: string): number {
  const index = order.indexOf(value)
  return index === -1 ? order.length : index
}

function taskStepDetail(step: ReviewTaskStep): string {
  if (!step.detailJson) return ''
  try {
    return compactValue(JSON.parse(step.detailJson))
  } catch {
    return shorten(step.detailJson)
  }
}

function formatEvidence(evidence: ReviewEvidence): string {
  if (evidence.evidenceType === 'YOLO_SYMBOL') {
    return formatVisionEvidence(evidence)
  }
  const source = evidence.sourceId || evidence.sourceLabel || '-'
  const sourceEvidenceId = sourceEvidenceIdOf(evidence)
  const summary = evidence.summary || evidence.payloadJson || '-'
  const location = evidenceLocationLabel(evidence)
  if (sourceEvidenceId) return `${evidenceTypeLabel(evidence.evidenceType)} / ${source} / sourceEvidenceId=${sourceEvidenceId}${location}: ${summary}`
  return `${evidenceTypeLabel(evidence.evidenceType)} / ${source}${location}: ${summary}`
}

function evidenceLocationLabel(evidence: ReviewEvidence): string {
  const location = evidence.location
  if (!location) return ''
  if (location.coordinateSpace === 'CAD_MODEL') {
    const handle = location.cadHandle ? ` / handle=${location.cadHandle}` : ''
    const bounds = location.bounds
      ? ` / CAD范围=(${formatCoordinate(location.bounds.minX)}, ${formatCoordinate(location.bounds.minY)})-(${formatCoordinate(location.bounds.maxX)}, ${formatCoordinate(location.bounds.maxY)})`
      : ''
    return ` / CAD定位${handle}${bounds}`
  }
  if (location.coordinateSpace === 'RASTER_IMAGE' && location.bounds) {
    const mapped = location.transform ? ' / 可映射CAD' : ''
    return ` / 像素框=(${formatCoordinate(location.bounds.minX)}, ${formatCoordinate(location.bounds.minY)})-(${formatCoordinate(location.bounds.maxX)}, ${formatCoordinate(location.bounds.maxY)})${mapped}`
  }
  return ` / 坐标系=${location.coordinateSpace}`
}

function formatCoordinate(value: number): string {
  return Number.isInteger(value) ? String(value) : value.toFixed(2)
}

function sourceEvidenceIdOf(evidence: ReviewEvidence): string {
  if (!evidence.payloadJson) return ''
  try {
    const payload = JSON.parse(evidence.payloadJson) as { sourceEvidenceId?: unknown }
    return typeof payload.sourceEvidenceId === 'string' ? payload.sourceEvidenceId : ''
  } catch {
    return ''
  }
}

function evidenceTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    RULE_RESULT: '规则命中',
    CAD_ENTITY: 'CAD图元',
    CAD_LAYER: 'CAD图层',
    CAD_SUMMARY: '解析摘要',
    KNOWLEDGE_CLAUSE: '依据条款',
    YOLO_SYMBOL: '视觉符号',
    OCR_TEXT: 'OCR文字'
  }
  return labels[type] ?? type
}

function graphTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    RULE: '规则',
    CLAUSE: '知识条款'
  }
  return labels[type] ?? type
}

function graphRelationLabel(relation: string): string {
  const labels: Record<string, string> = {
    BASED_ON: '依据'
  }
  return labels[relation] ?? relation
}

function graphNodeLabel(id: string): string {
  const node = knowledgeGraph.value?.nodes.find((item) => item.id === id)
  return node ? formatKnowledgeGraphLabel(node) : id
}

function graphNodeMetricsText(node: KnowledgeGraphResponse['nodes'][number]): string {
  return formatKnowledgeMetricText(node.metrics ?? {})
}

function renderKnowledgeGraph(): void {
  if (tab.value !== 'knowledge' || !knowledgeGraphCanvas.value || !knowledgeGraph.value) return
  knowledgeCy?.destroy()
  knowledgeCy = cytoscape({
    container: knowledgeGraphCanvas.value,
    elements: knowledgeGraphElements.value,
    layout: {
      name: 'cose',
      animate: false,
      padding: 42,
      randomize: false,
      nodeRepulsion: 8000,
      idealEdgeLength: 130,
      edgeElasticity: 120,
      nestingFactor: 1.2,
      gravity: 0.45,
      numIter: 1200,
    },
    style: [
      {
        selector: 'node',
        style: {
          'background-color': '#64748b',
          color: '#172033',
          label: 'data(label)',
          'font-size': '10px',
          'text-valign': 'center',
          'text-halign': 'center',
          'text-wrap': 'wrap',
          'text-max-width': '120px',
          width: '58px',
          height: '58px',
          'border-width': '2px',
          'border-color': '#ffffff',
        },
      },
      { selector: '.kg-clause', style: { 'background-color': '#0f766e', color: '#064e3b' } },
      { selector: '.kg-rule', style: { 'background-color': '#2563eb', color: '#1e3a8a' } },
      {
        selector: 'edge',
        style: {
          width: '2px',
          'line-color': '#94a3b8',
          'target-arrow-color': '#94a3b8',
          'target-arrow-shape': 'triangle',
          'curve-style': 'bezier',
          label: 'data(label)',
          'font-size': '9px',
          color: '#475467',
          'text-background-color': '#ffffff',
          'text-background-opacity': 0.85,
          'text-background-padding': '2px',
        },
      },
    ],
  })
  knowledgeCy.fit(undefined, 24)
}

function destroyKnowledgeGraph(): void {
  knowledgeCy?.destroy()
  knowledgeCy = null
}

function barRows(data: Record<string, number> = {}) {
  const max = Math.max(1, ...Object.values(data))
  return Object.entries(data).map(([key, value]) => ({ key, value, width: `${(value / max) * 100}%` }))
}

function dashboardSeverityLabel(severity: string): string {
  return issueSeverityLabel(severity)
}

function dashboardRuleLabel(ruleCode: string): string {
  const labels: Record<string, string> = {
    LAYER_NAME_STANDARD: '图层命名规范',
    EMPTY_LAYER_CHECK: '空图层检查',
    TITLE_BLOCK_REQUIRED: '标题栏完整性',
    VERSION_FORMAT: '版本号格式',
    TEXT_PLACEHOLDER: '占位文本检查',
    ENTITY_DENSITY: '实体密度异常',
    TITLE_ATTRIBUTE_REQUIRED: '标题属性必填',
    VERSION_TITLE_CONSISTENCY: '版本标题一致性',
    DIMENSION_REQUIRED: '尺寸标注完整性',
    DIMENSION_LAYER_STANDARD: '尺寸图层规范',
    OCR_PLACEHOLDER_TEXT: 'OCR占位文本',
    YOLO_TITLE_BLOCK_CAD_MISSING: '标题栏视觉缺失',
    PENETRATION_REINFORCEMENT_REQUIRED: '开孔补强要求',
    TEXT_LAYER_STANDARD: '文字图层规范',
    TITLE_DRAWING_NO_FORMAT: '图号格式检查'
  }
  return labels[ruleCode] ?? ruleCode.toLowerCase().split('_').filter(Boolean).map((part) => part[0]?.toUpperCase() + part.slice(1)).join(' ')
}

function dashboardRows(data: Record<string, number> = {}, labeler: (key: string) => string) {
  const max = Math.max(1, ...Object.values(data))
  return Object.entries(data)
    .sort((left, right) => right[1] - left[1])
    .map(([key, value]) => ({ key, label: labeler(key), value, width: `${(value / max) * 100}%` }))
}

const dashboardSeverityRows = computed(() => dashboardRows(dashboard.value?.issueCountBySeverity, dashboardSeverityLabel))
const dashboardRuleCatalog = computed(() => {
  const byCode = new Map(fallbackReviewRules.map((rule) => [rule.code, rule]))
  reviewRules.value.forEach((rule) => byCode.set(rule.code, rule))
  const issueCounts = dashboard.value?.issueCountByRule ?? {}
  const codes = new Set<string>([
    ...byCode.keys(),
    ...Object.keys(issueCounts),
  ])
  return [...codes]
    .sort((left, right) => {
      const leftCount = issueCounts[left] ?? 0
      const rightCount = issueCounts[right] ?? 0
      if (rightCount !== leftCount) return rightCount - leftCount
      const leftEnabled = byCode.get(left)?.enabled ?? true
      const rightEnabled = byCode.get(right)?.enabled ?? true
      if (leftEnabled !== rightEnabled) return Number(rightEnabled) - Number(leftEnabled)
      return dashboardRuleLabel(left).localeCompare(dashboardRuleLabel(right), 'zh-Hans-CN')
    })
    .map((code) => {
      const rule = byCode.get(code)
      return {
        key: code,
        label: rule?.name?.trim() || dashboardRuleLabel(code),
        code,
        value: issueCounts[code] ?? 0,
      }
    })
})
const dashboardRulePage = ref(1)
const dashboardRulePageSize = 8
const dashboardRuleTotalPages = computed(() => Math.max(1, Math.ceil(dashboardRuleCatalog.value.length / dashboardRulePageSize)))
const dashboardRulePageRows = computed(() => {
  const page = Math.min(Math.max(1, dashboardRulePage.value), dashboardRuleTotalPages.value)
  const rows = dashboardRuleCatalog.value.slice((page - 1) * dashboardRulePageSize, page * dashboardRulePageSize)
  return rows.map((row, index) => ({
    ...row,
    rank: (page - 1) * dashboardRulePageSize + index + 1,
    width: `${row.value / Math.max(1, dashboardRuleCatalog.value[0]?.value ?? 1) * 100}%`,
  }))
})
watch(dashboardRuleTotalPages, (totalPages) => {
  if (dashboardRulePage.value > totalPages) dashboardRulePage.value = totalPages
})
watch(taskQueueTotalPages, (totalPageCount) => {
  if (taskQueuePage.value > totalPageCount) taskQueuePage.value = totalPageCount
})
watch(issueListTotalPages, (totalPageCount) => {
  if (issueListPage.value > totalPageCount) issueListPage.value = totalPageCount
})
const dashboardIssueTotal = computed(() => dashboardSeverityRows.value.reduce((sum, row) => sum + row.value, 0))
const dashboardSeverityDonutStyle = computed(() => {
  const total = Math.max(1, dashboardIssueTotal.value)
  const colors: Record<string, string> = {
    HIGH: '#ef4444',
    MEDIUM: '#f59e0b',
    LOW: '#10b981',
    INFO: '#60a5fa'
  }
  let cursor = 0
  const slices = dashboardSeverityRows.value.map((row) => {
    const start = cursor
    cursor += (row.value / total) * 100
    return `${colors[row.key] ?? '#94a3b8'} ${start}% ${cursor}%`
  })
  return { background: `conic-gradient(${slices.length ? slices.join(', ') : '#e2e8f0 0 100%'})` }
})

watch(selectedTaskDetailId, (taskId, previousTaskId) => {
  if (taskId === previousTaskId) return
  selectedIssueId.value = ''
  remediationRecords.value = []
  remediationMessage.value = ''
  issueListPage.value = 1
  resetIssueFilters()
  const task = tasks.value.find((item) => item.id === taskId)
  if (!task) return
  selectedTask.value = task.id
  previewVersionId.value = task.versionId
})

watch(
  [
    () => issueFilters.severity,
    () => issueFilters.status,
    () => issueFilters.ruleCode,
    () => issueFilters.evidenceType,
    () => issueFilters.query
  ],
  () => {
    issueListPage.value = 1
    if (selectedIssueId.value && !filteredTaskIssues.value.some((issue) => issue.id === selectedIssueId.value)) {
      selectedIssueId.value = ''
      remediationRecords.value = []
      remediationMessage.value = ''
    }
  }
)

watch(previewVersionId, (versionId) => {
  if (selectedIssue.value && selectedIssue.value.versionId !== versionId) {
    selectedIssueId.value = ''
    remediationRecords.value = []
    remediationMessage.value = ''
  }
  visionMessage.value = ''
  ocrMessage.value = ''
  refreshPreview(true).catch((reason) => {
    previewFileError.value = messageOf(reason)
  })
})

watch(tab, (nextTab) => {
  if (nextTab === 'audit') {
    refreshAudit(0).catch(() => undefined)
  }
  if (nextTab === 'users') {
    refreshManagedUsers().catch(() => undefined)
  }
  if (nextTab === 'projects' && can('PROJECT_MEMBER_MANAGE')) {
    refreshManagedUsers().then(refreshProjectMembers).catch(() => undefined)
  }
  if (nextTab === 'knowledge') {
    requestAnimationFrame(renderKnowledgeGraph)
  } else {
    destroyKnowledgeGraph()
  }
})

watch(knowledgeGraphElements, () => {
  requestAnimationFrame(renderKnowledgeGraph)
})

watch([() => knowledgeSearch.value, knowledgeGraph], () => {
  knowledgeNodePage.value = 1
})

watch(knowledgeNodeTotalPages, (totalPages) => {
  if (knowledgeNodePage.value > totalPages) knowledgeNodePage.value = totalPages
})

watch(() => selectedProject.value?.id, () => {
  if (tab.value === 'projects' && can('PROJECT_MEMBER_MANAGE')) {
    refreshProjectMembers().catch(() => undefined)
  }
})

onBeforeUnmount(() => {
  releasePreviewFileUrl()
  destroyKnowledgeGraph()
})

onMounted(() => {
  refreshSystemHealth().catch(() => undefined)
  if (api.token) {
    api.request<AccessProfile>('/api/auth/me')
      .then((profile) => {
        applyAccessProfile(profile)
        return refreshAll()
      })
      .catch(() => clearSession())
  }
})
</script>

<template>
  <main v-if="surface === 'login'" class="auth-shell">
    <AuthLoginPage
      :username="loginState.username"
      :password="loginState.password"
      :message="loginState.label"
      :loading="authLoading"
      @login="login"
      @cancel="leaveLoginSurface"
      @update-username="loginState.username = $event"
      @update-password="loginState.password = $event"
    />
  </main>

  <AppShell
    v-else
    :nav-items="visibleNavigation"
    :active-tab="tab"
    :nav-icon-components="navIconComponents"
    @navigate="navigateTo"
  >
    <template #brand-icon>
      <ShipWheel :size="24" />
    </template>

    <PageHeader
      :eyebrow="pageChrome.eyebrow"
      :title="pageChrome.title"
      :detail="pageChrome.detail"
      :icon="activeNavItem ? navIconComponents[activeNavItem.icon] : LayoutDashboard"
      :loading="loading"
      :authenticated="authenticated"
      :role-label="roleLabel"
      :username="currentUser?.username"
      :display-name="currentUser?.displayName"
      @refresh="refreshAll"
      @login-click="openLoginSurface"
      @account-click="openAccountSurface"
      @logout="logout"
    >
      <template #status-icon>
        <Search :size="15" aria-hidden="true" />
      </template>
      <template #refresh-icon>
        <RefreshCcw :size="17" aria-hidden="true" />
      </template>
    </PageHeader>

    <ReviewFlow
      v-if="shouldShowReviewFlow(surface)"
      :workflow-steps="workflowSteps"
      @activate-workflow-step="activateWorkflowStep"
    />

      <section v-if="tab === 'status'">
        <div class="panel">
          <UiSectionHeader title="系统状态">
            <template #actions>
              <button type="button" :disabled="healthLoading" @click="refreshSystemHealth">{{ healthLoading ? '检查中' : '重新检查' }}</button>
            </template>
          </UiSectionHeader>
          <p class="hint">这里用于确认后端、数据库、审查任务队列、对象存储、OpenAPI 和 Worker 的真实连通性。Vision/OCR 是可选能力，未启动时会显示不可用，但不会阻断核心 CAD 审查链路。</p>
          <p v-if="healthMessage" class="error">{{ healthMessage }}</p>
          <div v-if="systemHealthItems.length" class="health-grid">
            <div v-for="item in systemHealthItems" :key="item.key" :class="healthStatusClass(item.status)">
              <div class="health-card-head">
                <strong>{{ item.name }}</strong>
                <span>{{ item.required ? '必需' : '可选' }}</span>
              </div>
              <b>{{ healthStatusLabel(item.status) }}</b>
              <p>{{ item.detail }}</p>
              <small>{{ item.endpoint }}</small>
            </div>
          </div>
          <div v-else class="empty-state">
            <strong>尚未获取系统状态</strong>
            <p>点击重新检查，确认开发链路是否已启动。</p>
          </div>
        </div>
      </section>

      <section v-if="tab === 'dashboard'">
        <div class="dashboard-board">
          <div class="kpis dashboard-kpis">
          <UiMetric label="项目" :value="dashboard?.projectCount ?? 0" tone="brand" meta="项目档案" />
          <UiMetric label="图纸" :value="dashboard?.drawingCount ?? 0" tone="info" meta="图纸记录" />
          <UiMetric label="版本" :value="dashboard?.versionCount ?? 0" tone="neutral" meta="CAD 上传" />
          <UiMetric label="任务" :value="dashboard?.taskCount ?? 0" tone="success" meta="审查流程" />
          <UiMetric label="未关闭问题" :value="dashboard?.openIssueCount ?? 0" tone="warning" meta="待闭环" />
          </div>
          <div class="dashboard-insight-grid">
            <div class="panel dashboard-severity-panel">
              <div class="dashboard-panel-head">
                <div>
                  <p class="eyebrow">严重分布</p>
                  <h2>问题等级概览</h2>
                </div>
                <span class="dashboard-total">共 {{ dashboardIssueTotal }} 项</span>
              </div>
              <div class="severity-ring">
                <div class="severity-donut" :style="dashboardSeverityDonutStyle">
                  <div class="severity-donut-hole">
                    <strong>{{ dashboardIssueTotal }}</strong>
                    <span>问题总数</span>
                  </div>
                </div>
                <div class="severity-legend">
                  <div v-for="row in dashboardSeverityRows" :key="row.key" class="severity-legend-row">
                    <span class="severity-legend-swatch" :class="`severity-${row.key.toLowerCase()}`"></span>
                    <strong>{{ row.label }}</strong>
                    <b>{{ row.value }}</b>
                  </div>
                </div>
              </div>
            </div>
            <div class="panel dashboard-rule-panel">
              <div class="dashboard-panel-head">
                <div>
                  <p class="eyebrow">规则命中</p>
                  <h2>高频规则排行</h2>
                </div>
                <span class="dashboard-total">第 {{ dashboardRulePage }} / {{ dashboardRuleTotalPages }} 页</span>
              </div>
              <div class="dashboard-rule-list">
                <div v-for="row in dashboardRulePageRows" :key="row.key" class="dashboard-rule-row">
                  <div class="dashboard-rule-label">
                    <strong>{{ row.rank }}</strong>
                    <div>
                      <strong>{{ row.label }}</strong>
                      <small>{{ row.code }}</small>
                    </div>
                  </div>
                  <div class="dashboard-rule-track"><i :style="{ width: row.width }"></i></div>
                  <b>{{ row.value }}次</b>
                </div>
              </div>
              <div class="dashboard-rule-pager">
                <button type="button" class="secondary" :disabled="dashboardRulePage <= 1" @click="dashboardRulePage -= 1">上一页</button>
                <span>共 {{ dashboardRuleCatalog.length }} 条规则</span>
                <button type="button" class="secondary" :disabled="dashboardRulePage >= dashboardRuleTotalPages" @click="dashboardRulePage += 1">下一页</button>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section v-if="tab === 'users' && authenticated">
        <div class="grid two">
          <div class="panel account-summary">
            <h2>当前账号</h2>
            <dl>
              <div><dt>用户名</dt><dd>{{ currentUser?.username }}</dd></div>
              <div><dt>显示名称</dt><dd>{{ currentUser?.displayName }}</dd></div>
              <div><dt>角色</dt><dd>{{ roleLabel }}</dd></div>
              <div><dt>会话到期</dt><dd>{{ formatTime(sessionExpiresAt) }}</dd></div>
            </dl>
            <p class="hint">注销、修改密码、管理员重置密码、停用账号或调整角色后，相关会话会立即失效。</p>
          </div>
          <form class="panel" @submit.prevent="changeOwnPassword">
            <h2>修改密码</h2>
            <label>当前密码<input v-model="changePasswordForm.currentPassword" type="password" autocomplete="current-password" /></label>
            <label>新密码<input v-model="changePasswordForm.newPassword" type="password" autocomplete="new-password" /></label>
            <label>确认新密码<input v-model="changePasswordForm.confirmPassword" type="password" autocomplete="new-password" /></label>
            <button>修改密码并退出所有会话</button>
            <p class="hint">新密码至少10个字符，并同时包含字母和数字。</p>
            <p v-if="accountMessage" class="hint">{{ accountMessage }}</p>
          </form>
        </div>

        <template v-if="can('USER_MANAGE')">
          <div class="grid two">
            <form class="panel" @submit.prevent="createManagedUser">
              <h2>创建用户</h2>
              <label>用户名<input v-model="userCreateForm.username" autocomplete="off" placeholder="3-50位字母、数字或._-" /></label>
              <label>显示名称<input v-model="userCreateForm.displayName" /></label>
              <label>角色
                <select v-model="userCreateForm.role">
                  <option value="ADMIN">系统管理员</option>
                  <option value="REVIEW_EXPERT">审图专家</option>
                  <option value="DESIGN_ENGINEER">设计工程师</option>
                  <option value="VIEWER">只读访客</option>
                </select>
              </label>
              <label>初始密码<input v-model="userCreateForm.password" type="password" autocomplete="new-password" /></label>
              <label class="check-row"><input v-model="userCreateForm.enabled" type="checkbox" /> 创建后启用</label>
              <button :disabled="userManagementLoading">创建用户</button>
            </form>

            <div class="panel">
              <h2>编辑用户</h2>
              <template v-if="selectedManagedUser">
                <p class="selected-user-title">{{ selectedManagedUser.username }} / {{ roleName(selectedManagedUser.role) }}</p>
                <form @submit.prevent="updateManagedUser">
                  <label>显示名称<input v-model="userEditForm.displayName" /></label>
                  <label>角色
                    <select v-model="userEditForm.role">
                      <option value="ADMIN">系统管理员</option>
                      <option value="REVIEW_EXPERT">审图专家</option>
                      <option value="DESIGN_ENGINEER">设计工程师</option>
                      <option value="VIEWER">只读访客</option>
                    </select>
                  </label>
                  <label class="check-row"><input v-model="userEditForm.enabled" type="checkbox" /> 账号启用</label>
                  <button :disabled="userManagementLoading">保存用户</button>
                </form>
                <form class="password-reset-form" @submit.prevent="resetManagedPassword">
                  <label>重置密码<input v-model="resetPasswordForm.newPassword" type="password" autocomplete="new-password" /></label>
                  <button class="secondary" :disabled="userManagementLoading">重置并撤销其会话</button>
                </form>
              </template>
              <div v-else class="empty-state">
                <strong>请选择一个用户</strong>
                <p>从下方列表选择需要管理的账号。</p>
              </div>
            </div>
          </div>

          <div class="panel">
            <div class="section-title">
              <h2>用户列表</h2>
              <button type="button" class="secondary" :disabled="userManagementLoading" @click="refreshManagedUsers">刷新</button>
            </div>
            <p v-if="userManagementMessage" class="hint">{{ userManagementMessage }}</p>
            <div class="report-table-wrap">
              <table class="report-table user-table">
                <thead>
                  <tr><th>用户</th><th>角色</th><th>状态</th><th>最后登录</th><th>密码更新时间</th><th>操作</th></tr>
                </thead>
                <tbody>
                  <tr v-if="!managedUsers.length"><td colspan="6">暂无用户</td></tr>
                  <tr v-for="managedUser in managedUsers" :key="managedUser.id" :class="{ selected: selectedManagedUserId === managedUser.id }">
                    <td><strong>{{ managedUser.displayName }}</strong><br /><small>{{ managedUser.username }}</small></td>
                    <td>{{ roleName(managedUser.role) }}</td>
                    <td><span :class="managedUser.enabled ? 'status-enabled' : 'status-disabled'">{{ managedUser.enabled ? '启用' : '停用' }}</span></td>
                    <td>{{ formatTime(managedUser.lastLoginAt) }}</td>
                    <td>{{ formatTime(managedUser.passwordChangedAt) }}</td>
                    <td><button type="button" class="secondary" @click="fillManagedUserForm(managedUser)">管理</button></td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </template>
      </section>

      <section v-if="tab === 'audit' && can('AUDIT_VIEW')">
        <div class="panel">
          <div class="section-title">
            <div>
              <h2>审计日志</h2>
              <p class="hint">记录项目、图纸、版本、审查、整改、报告以及越权拒绝等关键操作。</p>
            </div>
            <strong>{{ auditPage?.total ?? 0 }} 条</strong>
          </div>
          <form class="audit-filters" @submit.prevent="refreshAudit(0)">
            <label>操作人<input v-model="auditFilters.actor" placeholder="例如 admin" /></label>
            <label>动作<input v-model="auditFilters.action" placeholder="例如 REVIEW_QUEUED" /></label>
            <label>对象类型<input v-model="auditFilters.targetType" placeholder="例如 task" /></label>
            <button :disabled="auditLoading">{{ auditLoading ? '查询中' : '查询' }}</button>
          </form>
          <p v-if="auditMessage" class="error">{{ auditMessage }}</p>
          <div class="report-table-wrap audit-table-wrap">
            <table class="report-table audit-table">
              <thead>
                <tr><th>时间</th><th>操作人</th><th>动作</th><th>对象</th><th>详情</th></tr>
              </thead>
              <tbody>
                <tr v-if="!auditPage?.items.length"><td colspan="5">暂无匹配的审计记录</td></tr>
                <tr v-for="log in auditPage?.items ?? []" :key="log.id">
                  <td>{{ formatTime(log.createdAt) }}</td>
                  <td>{{ log.actor }}</td>
                  <td><strong>{{ log.action }}</strong></td>
                  <td>{{ log.targetType }} / {{ shortId(log.targetId) }}</td>
                  <td><code>{{ auditDetail(log.detailJson) }}</code></td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="audit-pagination">
            <button type="button" class="secondary" :disabled="auditLoading || !auditPage || auditPage.page <= 0" @click="refreshAudit((auditPage?.page ?? 0) - 1)">上一页</button>
            <span>第 {{ (auditPage?.page ?? 0) + 1 }} / {{ Math.max(1, auditPage?.totalPages ?? 1) }} 页</span>
            <button type="button" class="secondary" :disabled="auditLoading || !auditPage || auditPage.page + 1 >= auditPage.totalPages" @click="refreshAudit((auditPage?.page ?? 0) + 1)">下一页</button>
          </div>
        </div>
      </section>

      <section v-if="tab === 'projects'">
        <div class="project-workbench project-workbench-flat">
          <div class="project-workbench-shell panel">
            <div class="project-toolbar project-ribbon">
              <div class="toolbar-group">
                <button type="button" class="toolbar-button" :disabled="!can('PROJECT_WRITE')" @click="openProjectCommand('project')">
                  <FolderPlus :size="16" aria-hidden="true" />
                  <span>创建项目</span>
                </button>
                <button type="button" class="toolbar-button" :disabled="!can('PROJECT_WRITE') || !selectedProject" @click="openProjectCommand('drawing')">
                  <FilePlus2 :size="16" aria-hidden="true" />
                  <span>创建图纸</span>
                </button>
                <button type="button" class="toolbar-button" :disabled="!can('VERSION_UPLOAD') || !selectedDrawing" @click="openProjectCommand('version')">
                  <FileUp :size="16" aria-hidden="true" />
                  <span>创建版本</span>
                </button>
                <button type="button" class="toolbar-button" @click="openProjectCommand('switch')">
                  <SquareMousePointer :size="16" aria-hidden="true" />
                  <span>切换目标</span>
                </button>
                <button v-if="can('PROJECT_MEMBER_MANAGE')" type="button" class="toolbar-button" :disabled="!selectedProject" @click="openProjectCommand('members')">
                  <UsersRound :size="16" aria-hidden="true" />
                  <span>管理成员</span>
                </button>
              </div>
              <div class="toolbar-group toolbar-group-secondary">
                <button type="button" class="toolbar-button ghost" @click="refreshAll">
                  <RefreshCcw :size="16" aria-hidden="true" />
                  <span>刷新</span>
                </button>
              </div>
            </div>

            <div v-if="projectCommandPanel" class="project-command-menu">
            <div class="command-menu-head">
              <div>
                <h2>{{ projectCommandPanel === 'switch' ? '切换项目 / 图纸 / 版本' : projectCommandPanel === 'members' ? '项目成员' : '创建' }}</h2>
                <p class="hint">{{ projectCommandPanel === 'switch' ? '通过搜索和分页快速定位目标，不再占用画布空间。' : '操作完成后仍回到 CAD 画布。' }}</p>
              </div>
              <button type="button" class="secondary compact-action" @click="closeProjectCommand">关闭</button>
            </div>

            <div v-if="projectCommandPanel === 'switch'" class="switch-picker-grid">
              <div class="picker-column">
                <label>选择项目<input v-model="projectPickerSearch.project" placeholder="搜索项目、船号" @input="projectPickerPage.project = 1" /></label>
                <select v-model="drawingForm.projectId" size="8">
                  <option v-for="project in pagedProjectOptions" :key="project.id" :value="project.id">{{ projectOptionLabel(project) }}</option>
                </select>
                <div class="picker-pager">
                  <button type="button" class="secondary" :disabled="projectPickerPage.project <= 1" @click="setPickerPage('project', -1)">上一页</button>
                  <span>{{ projectPickerPage.project }} / {{ projectPickerTotalPages.project }}</span>
                  <button type="button" class="secondary" :disabled="projectPickerPage.project >= projectPickerTotalPages.project" @click="setPickerPage('project', 1)">下一页</button>
                </div>
              </div>
              <div class="picker-column">
                <label>选择图纸<input v-model="projectPickerSearch.drawing" placeholder="搜索图号、图名" @input="projectPickerPage.drawing = 1" /></label>
                <select v-model="uploadForm.drawingId" size="8">
                  <option v-for="drawing in pagedDrawingOptions" :key="drawing.id" :value="drawing.id">{{ drawingOptionLabel(drawing) }}</option>
                </select>
                <div class="picker-pager">
                  <button type="button" class="secondary" :disabled="projectPickerPage.drawing <= 1" @click="setPickerPage('drawing', -1)">上一页</button>
                  <span>{{ projectPickerPage.drawing }} / {{ projectPickerTotalPages.drawing }}</span>
                  <button type="button" class="secondary" :disabled="projectPickerPage.drawing >= projectPickerTotalPages.drawing" @click="setPickerPage('drawing', 1)">下一页</button>
                </div>
              </div>
              <div class="picker-column">
                <label>选择版本<input v-model="projectPickerSearch.version" placeholder="搜索版本、文件名" @input="projectPickerPage.version = 1" /></label>
                <select v-model="selectedReviewVersion" size="8">
                  <option v-for="version in pagedVersionOptions" :key="version.id" :value="version.id">{{ versionLabel(version) }}</option>
                </select>
                <div class="picker-pager">
                  <button type="button" class="secondary" :disabled="projectPickerPage.version <= 1" @click="setPickerPage('version', -1)">上一页</button>
                  <span>{{ projectPickerPage.version }} / {{ projectPickerTotalPages.version }}</span>
                  <button type="button" class="secondary" :disabled="projectPickerPage.version >= projectPickerTotalPages.version" @click="setPickerPage('version', 1)">下一页</button>
                </div>
              </div>
              <div class="command-menu-actions">
                <button type="button" :disabled="!selectedReviewVersion" @click="confirmProjectSwitch">确认切换</button>
              </div>
            </div>

            <form v-else-if="projectCommandPanel === 'project' && can('PROJECT_WRITE')" class="stack-form command-form" @submit.prevent="createProject">
              <label>项目名称<input v-model="projectForm.name" /></label>
              <label>船号<input v-model="projectForm.shipNo" /></label>
              <label>业主<input v-model="projectForm.owner" /></label>
              <label>说明<textarea v-model="projectForm.description"></textarea></label>
              <button>创建项目</button>
            </form>

            <form v-else-if="projectCommandPanel === 'drawing' && can('PROJECT_WRITE')" class="stack-form command-form" @submit.prevent="createDrawing">
              <label>所属项目<select v-model="drawingForm.projectId"><option v-for="p in projects" :key="p.id" :value="p.id">{{ projectOptionLabel(p) }}</option></select></label>
              <label>图号<input v-model="drawingForm.drawingNo" /></label>
              <label>图名<input v-model="drawingForm.title" /></label>
              <label>专业<input v-model="drawingForm.discipline" /></label>
              <button :disabled="!selectedProject">创建图纸</button>
            </form>

            <form v-else-if="projectCommandPanel === 'version' && can('VERSION_UPLOAD')" class="stack-form command-form" @submit.prevent="uploadVersion">
              <label>所属图纸<select v-model="uploadForm.drawingId"><option v-for="d in selectedProjectDrawings" :key="d.id" :value="d.id">{{ drawingOptionLabel(d) }}</option></select></label>
              <label>版本号<input v-model="uploadForm.versionNo" /></label>
              <label>CAD 文件<input type="file" accept=".dxf,.dwg" @change="uploadForm.file = ($event.target as HTMLInputElement).files?.[0] ?? null" /></label>
              <button :disabled="!selectedDrawing || !uploadForm.file">上传版本</button>
            </form>

            <div v-else-if="projectCommandPanel === 'members' && can('PROJECT_MEMBER_MANAGE')" class="member-panel command-member-panel">
              <form class="project-member-add" @submit.prevent="addProjectMember">
                <label>添加用户
                  <select v-model="selectedProjectMemberUserId" :disabled="projectMemberLoading || !selectedProject">
                    <option value="">请选择用户</option>
                    <option v-for="user in availableProjectMemberUsers" :key="user.id" :value="user.id">
                      {{ user.displayName }} / {{ user.username }} / {{ roleName(user.role) }}
                    </option>
                  </select>
                </label>
                <button :disabled="projectMemberLoading || !selectedProjectMemberUserId">加入项目</button>
              </form>
              <p v-if="projectMemberMessage" class="hint">{{ projectMemberMessage }}</p>
              <div class="report-table-wrap">
                <table class="report-table project-member-table">
                  <thead>
                    <tr><th>成员</th><th>角色</th><th>状态</th><th>操作</th></tr>
                  </thead>
                  <tbody>
                    <tr v-if="!projectMembers.length"><td colspan="4">当前项目尚未分配成员</td></tr>
                    <tr v-for="member in projectMembers" :key="member.id">
                      <td><strong>{{ member.displayName }}</strong><br /><small>{{ member.username }}</small></td>
                      <td>{{ roleName(member.role) }}</td>
                      <td><span :class="member.enabled ? 'status-enabled' : 'status-disabled'">{{ member.enabled ? '启用' : '停用' }}</span></td>
                      <td><button type="button" class="secondary" :disabled="projectMemberLoading" @click="removeProjectMember(member)">移除</button></td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <div v-else class="empty-state">
              <strong>当前操作不可用</strong>
              <p>请确认已选择项目、图纸，或当前账号拥有对应权限。</p>
            </div>
          </div>

            <section class="project-canvas project-canvas-full">
            <div class="canvas-head canvas-head-stacked">
              <div>
                <p class="eyebrow">CAD 画布</p>
                <h2>{{ projectWorkbenchTitle }}</h2>
                <p class="hint">{{ projectWorkbenchMeta }}</p>
                <div class="canvas-context-strip">
                  <span>当前项目：<strong>{{ selectedProject ? selectedProject.name : '未选择项目' }}</strong></span>
                  <span>当前图纸：<strong>{{ selectedDrawing ? drawingOptionLabel(selectedDrawing) : '未选择图纸' }}</strong></span>
                  <span>当前版本：<strong>{{ currentVersion ? versionLabel(currentVersion) : '未选择版本' }}</strong></span>
                </div>
              </div>
            </div>
            <div class="canvas-body">
              <DxfViewerPreview
                v-if="previewFileUrl && isDxfPreview"
                :file-url="previewFileUrl"
                :issues="previewIssues"
                :entities="entities"
                :selected-issue-id="selectedIssueId"
                @load-failed="previewFileError = $event"
              />
              <div v-else class="canvas-empty canvas-empty-wide">
                <strong>{{ previewFileError || '等待当前版本渲染' }}</strong>
                <p>通过顶部“切换”选择项目、图纸和版本后，这里显示正式 DXF 预览。预览失败时会显示错误，不自动切到 Canvas 诊断。</p>
                <div class="canvas-empty-actions">
                  <button type="button" class="secondary" @click="showCanvasDiagnostics = !showCanvasDiagnostics">
                    {{ showCanvasDiagnostics ? '关闭 Canvas 诊断' : '打开 Canvas 诊断' }}
                  </button>
                  <button type="button" class="secondary" @click="openProjectCommand('switch')">切换目标</button>
                </div>
              </div>
              <div v-if="showCanvasDiagnostics" class="canvas-diagnostics">
                <div class="diagnostic-title">
                  <strong>Canvas 诊断视图</strong>
                  <span>仅用于比对解析实体，不作为正式预览兜底。</span>
                </div>
                <DxfCanvasDiagnostics :entities="entities" :issues="previewIssues" :selected-issue-id="selectedIssueId" />
              </div>
            </div>
            </section>
          </div>
        </div>
      </section>

      <section v-if="tab === 'issues'" class="issues-workbench">
        <div class="issue-workbench-shell">
          <div class="issue-workbench-head">
            <div>
              <p class="eyebrow">Review console</p>
              <h2>审查任务工作台</h2>
            </div>
          </div>
          <div class="issue-workspace-tabs" role="tablist" aria-label="问题闭环工作台">
            <button type="button" :class="{ active: issueWorkspaceTab === 'overview' }" @click="issueWorkspaceTab = 'overview'">任务总览</button>
            <button type="button" :class="{ active: issueWorkspaceTab === 'queue' }" @click="issueWorkspaceTab = 'queue'">任务队列</button>
            <button type="button" :class="{ active: issueWorkspaceTab === 'locate' }" @click="issueWorkspaceTab = 'locate'">审图定位</button>
            <button type="button" :class="{ active: issueWorkspaceTab === 'yolo' }" @click="issueWorkspaceTab = 'yolo'">YOLO检测</button>
            <button type="button" :class="{ active: issueWorkspaceTab === 'ocr' }" @click="issueWorkspaceTab = 'ocr'">OCR检测</button>
          </div>
          <div class="issue-workbench-body">

        <div v-if="issueWorkspaceTab === 'overview'" class="review-overview-grid">
          <form v-if="can('REVIEW_EXECUTE')" class="panel review-task-form review-launch-panel" @submit.prevent="runReview">
            <div class="section-title">
              <div>
                <p class="eyebrow">Launch</p>
                <h2>发起审查任务</h2>
              </div>
              <button>发起审查</button>
            </div>
            <div class="review-task-grid compact">
              <label>版本<select v-model="selectedReviewVersion"><option v-for="v in selectedDrawingVersions" :key="v.id" :value="v.id">{{ versionLabel(v) }}</option></select></label>
              <label>视觉置信度<input v-model.number="reviewOptions.visionConfidence" type="number" min="0.01" max="1" step="0.01" /></label>
              <label>OCR置信度<input v-model.number="reviewOptions.ocrConfidence" type="number" min="0" max="1" step="0.01" /></label>
            </div>
            <div class="review-option-toggles">
              <label class="check-row"><input v-model="reviewOptions.autoVision" type="checkbox" /> 自动视觉证据</label>
              <label class="check-row"><input v-model="reviewOptions.autoOcr" type="checkbox" /> 自动OCR证据</label>
              <label class="check-row"><input v-model="reviewOptions.forceRender" type="checkbox" /> 强制重渲染</label>
            </div>
          </form>
          <div v-else class="panel access-note review-launch-panel">
            <strong>审查任务由审图专家发起</strong>
            <span>你仍可查看任务、问题与证据；设计工程师可进入整改流程。</span>
          </div>

          <div :class="taskStatusPanelClass()">
            <div class="section-title">
              <div>
                <p class="eyebrow">Task status</p>
                <h2>当前审查任务</h2>
              </div>
              <strong>{{ selectedTaskDetail ? shortId(selectedTaskDetail.id) : '未选择' }}</strong>
            </div>
            <div class="task-progress-track" :style="{ '--task-progress': `${taskProgressPercent(selectedTaskDetail)}%` }">
              <div class="task-progress-head">
                <span>{{ currentTaskStatus.stageLabel }}</span>
                <strong>{{ taskProgressPercent(selectedTaskDetail) }}%</strong>
              </div>
              <div class="task-progress-bar" aria-hidden="true"><span></span></div>
              <p>{{ currentTaskStatus.progressText }}</p>
            </div>
            <div class="task-status-metrics">
              <div><span>问题</span><strong>{{ selectedTaskDetail ? selectedTaskDetail.issueCount : 0 }}</strong></div>
              <div><span>未关闭</span><strong>{{ selectedTaskDetail ? selectedTaskDetailOpenIssueCount : 0 }}</strong></div>
              <div><span>证据</span><strong>{{ selectedTaskDetail ? selectedTaskDetailEvidenceCount : 0 }}</strong></div>
            </div>
            <div v-if="selectedTaskDetail?.steps?.length" class="task-status-steps compact">
              <span v-for="step in selectedTaskDetail.steps" :key="step.id" :class="taskStepClass(step)">
                <b>{{ step.stepName }}</b>
                <small>{{ stepStatusLabel(step.status) }}</small>
              </span>
            </div>
            <p v-if="currentTaskStatus.errorText" class="error">{{ currentTaskStatus.errorText }}</p>
          </div>

          <div v-if="selectedTaskDetail" class="panel task-detail-panel review-detail-panel">
            <div class="section-title">
              <div>
                <p class="eyebrow">Detail</p>
                <h2>审查任务详情</h2>
              </div>
              <select v-model="selectedTaskDetailId">
                <option v-for="task in tasks" :key="task.id" :value="task.id">{{ taskLabel(task) }}</option>
              </select>
            </div>
            <div class="task-detail-grid">
              <div><span>状态</span><strong>{{ selectedTaskDetail.status }}</strong></div>
              <div><span>阶段</span><strong>{{ taskStageLabel(selectedTaskDetail) }}</strong></div>
              <div><span>版本</span><strong>{{ taskVersionLabel(selectedTaskDetail) }}</strong></div>
              <div><span>问题数</span><strong>{{ selectedTaskDetail.issueCount }}</strong></div>
              <div><span>证据数</span><strong>{{ selectedTaskDetailEvidenceCount }}</strong></div>
              <div><span>自动证据</span><strong>{{ taskAutomationLabel(selectedTaskDetail) }}</strong></div>
            </div>
            <p v-if="selectedTaskDetail.errorMessage" class="error">{{ selectedTaskDetail.errorMessage }}</p>
            <div v-if="selectedTaskDetail.steps?.length" class="task-step-detail-list">
              <div v-for="step in selectedTaskDetail.steps" :key="step.id" :class="taskStepClass(step)">
                <div class="task-step-title">
                  <strong>{{ step.stepName }}</strong>
                  <span>{{ stepStatusLabel(step.status) }}</span>
                </div>
                <p>{{ step.message || step.stepCode }}</p>
                <small>开始：{{ formatTime(step.startedAt) }} / 结束：{{ formatTime(step.finishedAt) }}</small>
                <code v-if="taskStepDetail(step)">{{ taskStepDetail(step) }}</code>
              </div>
            </div>
            <div v-else class="empty-state">
              <strong>暂无步骤记录</strong>
              <p>任务尚未进入后台执行，或旧任务没有生成步骤明细。</p>
            </div>
          </div>
          <div v-else class="panel empty-state review-detail-panel">
            <strong>尚未选择审查任务</strong>
            <p>发起任务或从任务队列中选择一条任务后，这里会展示状态、证据和步骤明细。</p>
          </div>
        </div>

        <div v-if="issueWorkspaceTab === 'queue'" class="panel review-queue-panel">
          <div class="section-title">
            <div>
              <p class="eyebrow">Queue</p>
              <h2>审查任务队列</h2>
            </div>
            <span class="dashboard-total">第 {{ taskQueuePage }} / {{ taskQueueTotalPages }} 页</span>
          </div>
          <div class="review-queue-scroll">
            <div v-for="task in pagedTasks" :key="task.id" class="task-row" :class="{ selected: selectedTaskDetailId === task.id }">
              <div class="task-main">
                <strong>{{ taskLabel(task) }}</strong>
                <p>阶段：{{ taskStageLabel(task) }} / 进度：{{ taskStatusModel(task).progressText }} / 下一步：{{ taskStatusModel(task).nextText }}</p>
                <p>版本：{{ taskVersionLabel(task) }} / {{ taskAutomationLabel(task) }}</p>
                <p v-if="task.errorMessage" class="error">{{ task.errorMessage }}</p>
                <div v-if="task.steps?.length" class="task-steps">
                  <span v-for="step in task.steps" :key="step.id" :class="taskStepClass(step)" :title="step.message || step.stepCode">
                    <b>{{ step.stepName }}</b>
                    <small>{{ stepStatusLabel(step.status) }}</small>
                  </span>
                </div>
              </div>
              <div class="task-actions">
                <button type="button" class="secondary" @click="selectTaskDetail(task); issueWorkspaceTab = 'overview'">详情</button>
                <button type="button" class="secondary" @click="selectTaskDetail(task); issueWorkspaceTab = 'locate'">定位</button>
                <button v-if="task.status === 'FAILED' && can('REVIEW_EXECUTE')" @click="retryTask(task)">重试</button>
              </div>
            </div>
            <div v-if="!tasks.length" class="empty-state">
              <strong>暂无审查任务</strong>
              <p>选择 CAD 版本并发起审查后，任务会进入队列。</p>
            </div>
          </div>
          <div class="review-pager">
            <button type="button" class="secondary" :disabled="taskQueuePage <= 1" @click="taskQueuePage -= 1">上一页</button>
            <span>共 {{ tasks.length }} 条任务</span>
            <button type="button" class="secondary" :disabled="taskQueuePage >= taskQueueTotalPages" @click="taskQueuePage += 1">下一页</button>
          </div>
        </div>

        <div v-if="issueWorkspaceTab === 'locate'" class="panel review-locate-shell">
          <div class="section-title">
            <div>
              <p class="eyebrow">Locate</p>
              <h2>DXF正式预览与问题定位</h2>
            </div>
            <select v-model="previewVersionId"><option v-for="v in versions" :key="v.id" :value="v.id">{{ versionLabel(v) }}</option></select>
          </div>
          <div class="review-locate-grid">
            <div class="preview-panel review-locate-preview">
              <div v-if="selectedIssue" class="location-summary issue-focus-summary">
                <div class="issue-focus-head">
                  <div>
                    <span>当前定位问题</span>
                    <strong>{{ selectedIssue.title }}</strong>
                  </div>
                  <div class="issue-focus-badges">
                    <b :class="`severity-${selectedIssue.severity.toLowerCase()}`">{{ issueSeverityLabel(selectedIssue.severity) }}</b>
                    <b>{{ issueStatusLabel(selectedIssue.status) }}</b>
                  </div>
                </div>
                <p>{{ selectedIssue.ruleCode }} / {{ issueEvidence(selectedIssue) }}</p>
                <div class="issue-evidence-sources">
                  <span v-for="label in selectedIssueEvidenceLabels" :key="label">{{ label }}</span>
                  <span v-if="!selectedIssueEvidenceLabels.length">定位证据</span>
                </div>
                <small>dxf-viewer 正在显示该问题所属版本；可定位证据会在正式预览中高亮。</small>
              </div>
              <div class="review-canvas-stage">
                <DxfViewerPreview
                  v-if="previewFileUrl && isDxfPreview"
                  :file-url="previewFileUrl"
                  :issues="previewIssues"
                  :entities="entities"
                  :selected-issue-id="selectedIssueId"
                  @load-failed="previewFileError = $event"
                />
                <div v-else class="preview-state">
                  <strong>{{ previewFileError || '正在准备DXF正式预览文件' }}</strong>
                  <p>正式链路不会自动切换到Canvas；若这里失败，请优先修复dxf-viewer、文件服务或DXF兼容性问题。</p>
                </div>
                <div class="preview-actions">
                  <button type="button" class="secondary" @click="showCanvasDiagnostics = !showCanvasDiagnostics">
                    {{ showCanvasDiagnostics ? '关闭Canvas诊断' : '打开Canvas诊断' }}
                  </button>
                </div>
                <div v-if="showCanvasDiagnostics" class="canvas-diagnostics">
                  <div class="diagnostic-title">
                    <strong>Canvas诊断视图</strong>
                    <span>仅用于比对解析实体，不作为正式预览兜底。</span>
                  </div>
                  <DxfCanvasDiagnostics :entities="entities" :issues="previewIssues" :selected-issue-id="selectedIssueId" />
                </div>
                <p class="hint review-canvas-hint">正式预览使用dxf-viewer；问题图层会在右侧图层列表中标记。Canvas只用于人工诊断解析实体。</p>
              </div>
            </div>

            <aside class="review-locate-issues">
              <div class="section-title issue-list-title">
                <div>
                  <h2>问题清单</h2>
                  <span>显示 {{ filteredTaskIssues.length }} / {{ selectedTaskDetailIssues.length }} 项</span>
                </div>
                <button type="button" class="secondary" :disabled="!selectedTaskDetailIssues.length" @click="resetIssueFilters">重置筛选</button>
              </div>
              <div class="issue-filters">
                <label class="issue-search">搜索
                  <input v-model.trim="issueFilters.query" type="search" placeholder="标题、规则、图层、实体或证据内容" />
                </label>
                <label>风险
                  <select v-model="issueFilters.severity">
                    <option value="">全部风险</option>
                    <option v-for="severity in issueFilterOptions.severities" :key="severity" :value="severity">{{ issueSeverityLabel(severity) }}</option>
                  </select>
                </label>
                <label>状态
                  <select v-model="issueFilters.status">
                    <option value="">全部状态</option>
                    <option v-for="status in issueFilterOptions.statuses" :key="status" :value="status">{{ issueStatusLabel(status) }}</option>
                  </select>
                </label>
                <label>规则
                  <select v-model="issueFilters.ruleCode">
                    <option value="">全部规则</option>
                    <option v-for="ruleCode in issueFilterOptions.ruleCodes" :key="ruleCode" :value="ruleCode">{{ ruleCode }}</option>
                  </select>
                </label>
                <label>证据来源
                  <select v-model="issueFilters.evidenceType">
                    <option value="">全部证据</option>
                    <option v-for="type in issueFilterOptions.evidenceTypes" :key="type" :value="type">{{ evidenceTypeLabel(type) }}</option>
                  </select>
                </label>
              </div>

              <div class="review-issue-scroll">
                <div v-if="selectedIssue" class="remediation-panel">
                  <div class="remediation-head">
                    <div>
                      <strong>{{ selectedIssue.title }}</strong>
                      <p>{{ selectedIssue.ruleCode }} / {{ selectedIssue.severity }} / {{ issueStatusLabel(selectedIssue.status) }}</p>
                    </div>
                    <span>{{ shortId(selectedIssue.id) }}</span>
                  </div>
                  <div v-if="can('ISSUE_REMEDIATE')" class="remediation-form">
                    <label>经办人<input v-model="remediationForm.assignee" placeholder="例如：设计工程师A" /></label>
                    <label>报告引用<input v-model="remediationForm.reportId" :placeholder="selectedIssueReportRef || '可选：先生成报告后自动引用'" /></label>
                    <label class="remediation-note">整改/复核说明<textarea v-model="remediationForm.note" placeholder="记录整改措施、复核意见、关闭依据或重新打开原因"></textarea></label>
                  </div>
                  <div v-if="can('ISSUE_REMEDIATE')" class="actions remediation-actions">
                    <button
                      v-for="action in selectedIssueActions"
                      :key="action.targetStatus"
                      type="button"
                      :class="{ secondary: action.tone === 'secondary' }"
                      :disabled="remediationLoading"
                      :title="action.description"
                      @click="applyIssueWorkflow(action.targetStatus)"
                    >
                      {{ action.label }}
                    </button>
                  </div>
                  <p v-if="!can('ISSUE_REMEDIATE')" class="hint">当前角色可查看整改时间线，但不能修改问题状态。</p>
                  <p v-else-if="!selectedIssueActions.length" class="hint">
                    {{ selectedIssue.status === 'READY_FOR_REVIEW' ? '该问题正在等待审图专家复核。' : '当前状态没有可执行的整改动作。' }}
                  </p>
                  <p v-if="remediationMessage" class="hint">{{ remediationMessage }}</p>
                  <div class="remediation-timeline">
                    <strong>整改时间线</strong>
                    <div v-if="!selectedIssueRecords.length" class="timeline-empty">暂无整改记录</div>
                    <div v-for="record in selectedIssueRecords" :key="record.id" class="timeline-row">
                      <div>
                        <b>{{ remediationActionLabel(record.action) }}</b>
                        <span>{{ formatTime(record.createdAt) }} / {{ record.operator || '-' }}</span>
                      </div>
                      <p>{{ issueStatusLabel(record.fromStatus) }} → {{ issueStatusLabel(record.toStatus) }} / 经办人 {{ record.assignee || '-' }}</p>
                      <p v-if="record.reportId">报告引用：{{ shortId(record.reportId) }}</p>
                      <p v-if="record.note">{{ record.note }}</p>
                    </div>
                  </div>
                </div>
                <div class="issue-stack-title">问题列表</div>
                <div
                  v-for="issue in pagedFilteredTaskIssues"
                  :key="issue.id"
                  class="issue"
                  :class="[issue.severity, { selected: selectedIssueId === issue.id }]"
                  :data-issue-id="issue.id"
                  :data-version-id="issue.versionId"
                  :data-rule-code="issue.ruleCode"
                  @click="selectIssue(issue)"
                >
                  <strong>{{ issue.title }}</strong>
                  <p>{{ issue.ruleCode }} / {{ issueSeverityLabel(issue.severity) }} / {{ issueStatusLabel(issue.status) }} / 图层 {{ issue.layerName || '-' }}</p>
                  <p class="evidence">{{ issueEvidence(issue) }}</p>
                  <div class="evidence-groups">
                    <div v-for="group in groupedEvidence(issue)" :key="group.type" class="evidence-group">
                      <strong>{{ group.label }}</strong>
                      <ul>
                        <li v-for="item in group.items" :key="item">{{ item }}</li>
                      </ul>
                    </div>
                  </div>
                  <p>{{ issue.description }}</p>
                  <p>建议：{{ issue.suggestion }}</p>
                  <div v-if="issue.aiExplanation" class="ai-explanation">
                    <strong>AI辅助解释</strong>
                    <p>{{ issue.aiExplanation.summary }}</p>
                    <p>{{ issue.aiExplanation.reason }}</p>
                    <p>{{ issue.aiExplanation.basis }}</p>
                    <p>{{ issue.aiExplanation.recommendation }}</p>
                    <p>{{ issue.aiExplanation.reviewFocus }}</p>
                  </div>
                  <div class="actions">
                    <button type="button" @click.stop="selectIssue(issue)">{{ can('ISSUE_REMEDIATE') ? '处理' : '查看' }}</button>
                  </div>
                </div>
                <div v-if="selectedTaskDetailIssues.length && !filteredTaskIssues.length" class="empty-state">
                  <strong>没有符合筛选条件的问题</strong>
                  <p>调整风险、状态、规则、证据来源或搜索词，或重置全部筛选。</p>
                </div>
                <div v-else-if="!selectedTaskDetailIssues.length" class="empty-state">
                  <strong>当前任务没有审查问题</strong>
                  <p>任务可能尚未完成，或本次规则审查未发现问题。</p>
                </div>
              </div>
              <div class="review-pager">
                <button type="button" class="secondary" :disabled="issueListPage <= 1" @click="issueListPage -= 1">上一页</button>
                <span>第 {{ issueListPage }} / {{ issueListTotalPages }} 页</span>
                <button type="button" class="secondary" :disabled="issueListPage >= issueListTotalPages" @click="issueListPage += 1">下一页</button>
              </div>
            </aside>
          </div>
        </div>

        <form v-if="issueWorkspaceTab === 'yolo' && can('EVIDENCE_COLLECT')" class="panel vision-panel review-evidence-panel" @submit.prevent="runVisionDetection">
          <div class="diagnostic-title">
            <strong>YOLOv8视觉证据</strong>
            <span>可直接使用当前版本渲染图，也可上传PNG/JPG图像做人工对照。</span>
          </div>
          <div class="vision-grid">
            <label>图像<input type="file" accept=".png,.jpg,.jpeg" @change="visionForm.file = ($event.target as HTMLInputElement).files?.[0] ?? null" /></label>
            <label>置信度<input v-model.number="visionForm.confidence" type="number" min="0.01" max="1" step="0.01" /></label>
            <button type="button" :disabled="visionDetecting || !previewVersionId" @click="runVisionDetectionRendered">{{ visionDetecting ? '检测中' : '版本渲染图检测' }}</button>
            <button type="submit" class="secondary" :disabled="visionDetecting || !visionForm.file">{{ visionDetecting ? '检测中' : '上传图检测' }}</button>
          </div>
          <p v-if="visionMessage" class="hint">{{ visionMessage }}</p>
          <div class="vision-evidence-list review-evidence-list">
            <strong>视觉证据</strong>
            <p class="hint">{{ previewVisionSummary }}</p>
            <ul>
              <li v-for="evidence in previewVisionEvidences" :key="evidence.id">{{ formatEvidence(evidence) }}</li>
              <li v-if="!previewVisionEvidences.length">暂无可列出的 YOLO_SYMBOL 证据</li>
            </ul>
          </div>
        </form>
        <div v-else-if="issueWorkspaceTab === 'yolo'" class="panel access-note review-evidence-panel">
          <strong>YOLO检测需要证据采集权限</strong>
          <span>当前角色仍可在审图定位页查看已授权的问题和证据。</span>
        </div>

        <form v-if="issueWorkspaceTab === 'ocr' && can('EVIDENCE_COLLECT')" class="panel ocr-panel review-evidence-panel" @submit.prevent="runOcrRecognition">
          <div class="diagnostic-title">
            <strong>OCR文字证据</strong>
            <span>可直接使用当前版本渲染图，也可上传PNG/JPG图像做人工对照。</span>
          </div>
          <div class="ocr-grid">
            <label>图像<input type="file" accept=".png,.jpg,.jpeg" @change="ocrForm.file = ($event.target as HTMLInputElement).files?.[0] ?? null" /></label>
            <label>置信度<input v-model.number="ocrForm.confidence" type="number" min="0" max="1" step="0.01" /></label>
            <button type="button" :disabled="ocrRecognizing || !previewVersionId" @click="runOcrRecognitionRendered">{{ ocrRecognizing ? '识别中' : '版本渲染图识别' }}</button>
            <button type="submit" class="secondary" :disabled="ocrRecognizing || !ocrForm.file">{{ ocrRecognizing ? '识别中' : '上传图识别' }}</button>
          </div>
          <p v-if="ocrMessage" class="hint">{{ ocrMessage }}</p>
          <div class="ocr-evidence-list review-evidence-list">
            <strong>文字证据</strong>
            <ul>
              <li v-for="evidence in previewOcrEvidences" :key="evidence.id">{{ formatEvidence(evidence) }}</li>
              <li v-if="!previewOcrEvidences.length">暂无可列出的 OCR_TEXT 证据</li>
            </ul>
          </div>
        </form>
        <div v-else-if="issueWorkspaceTab === 'ocr'" class="panel access-note review-evidence-panel">
          <strong>OCR检测需要证据采集权限</strong>
          <span>当前角色仍可在审图定位页查看已授权的问题和证据。</span>
        </div>
          </div>
        </div>
      </section>

      <section v-if="tab === 'reports'">
        <div class="grid two">
          <form v-if="can('REPORT_GENERATE')" class="panel" @submit.prevent="createReport">
            <h2>审查报告</h2>
            <label>任务<select v-model="selectedTask"><option v-for="t in tasks" :key="t.id" :value="t.id">{{ taskLabel(t) }}</option></select></label>
            <p class="hint">当前报告任务：{{ selectedReportTask ? taskLabel(selectedReportTask) : '请选择一个已完成审查任务' }}</p>
            <button>生成报告</button>
          </form>
          <div v-else class="panel access-note">
            <strong>报告生成需要审图权限</strong>
            <span>已生成报告仍可查看和下载；新报告由审图专家或管理员生成。</span>
          </div>
          <form class="panel" @submit.prevent="compareVersions">
            <h2>版本对比</h2>
            <p class="hint">当前图纸：{{ selectedDrawing ? `${selectedDrawing.drawingNo} / ${selectedDrawing.title}` : '请先选择图纸' }}</p>
            <label>旧版本<select v-model="compare.leftId"><option v-for="v in selectedDrawingVersions" :key="v.id" :value="v.id">{{ versionLabel(v) }}</option></select></label>
            <label>新版本<select v-model="compare.rightId"><option v-for="v in selectedDrawingVersions" :key="v.id" :value="v.id">{{ versionLabel(v) }}</option></select></label>
            <button>对比</button>
            <p v-if="compareMessage" class="hint">{{ compareMessage }}</p>
          </form>
        </div>

        <article v-if="reportContent" class="report-document">
          <header class="report-header">
            <div>
              <p class="eyebrow">Evidence-aware report</p>
              <h2>{{ reportTitle }}</h2>
              <span>{{ selectedReportTask ? taskLabel(selectedReportTask) : '未选择任务' }}</span>
            </div>
            <div class="report-actions">
              <button type="button" class="secondary" @click="copyReport">复制Markdown</button>
              <button type="button" @click="downloadReport">服务端下载.md</button>
            </div>
          </header>

          <div class="report-metrics">
            <div><span>问题数</span><strong>{{ selectedReportIssues.length }}</strong></div>
            <div><span>高风险</span><strong>{{ reportHighIssueCount }}</strong></div>
            <div><span>实体证据</span><strong>{{ reportEntityEvidenceCount }}</strong></div>
            <div><span>图层证据</span><strong>{{ reportLayerEvidenceCount }}</strong></div>
            <div><span>结构化证据</span><strong>{{ reportStructuredEvidenceCount }}</strong></div>
            <div><span>解析实体</span><strong>{{ summaryNumber('entityCount') }}</strong></div>
          </div>
          <p v-if="reportActionMessage" class="hint">{{ reportActionMessage }}</p>

          <section v-for="section in reportBodySections" :key="section.title" class="report-section">
            <h3>{{ section.title }}</h3>
            <template v-for="(block, index) in section.blocks" :key="`${section.title}-${index}`">
              <p v-if="block.type === 'paragraph'" class="report-paragraph">{{ block.text }}</p>
              <h4 v-else-if="block.type === 'subheading'">{{ block.text }}</h4>
              <ul v-else-if="block.type === 'list'" class="report-list">
                <li v-for="item in block.items" :key="item">{{ item }}</li>
              </ul>
              <div v-else class="report-table-wrap">
                <table class="report-table">
                  <thead>
                    <tr><th v-for="header in block.headers" :key="header">{{ header }}</th></tr>
                  </thead>
                  <tbody>
                    <tr v-for="(row, rowIndex) in block.rows" :key="rowIndex">
                      <td v-for="(cell, cellIndex) in row" :key="cellIndex">{{ cell }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </template>
          </section>

          <details class="raw-report">
            <summary>查看原始 Markdown</summary>
            <pre>{{ reportContent }}</pre>
          </details>
        </article>
        <div v-else class="panel empty-report">
          <h2>尚未生成报告</h2>
          <p>选择一个已完成的审查任务后生成报告。系统会把规则、图层、实体引用和解析摘要整理成可追溯审查材料。</p>
        </div>

        <article v-if="compareResult" class="compare-document">
          <header class="compare-header">
            <div>
              <p class="eyebrow">Version delta</p>
              <h2>版本差异摘要</h2>
              <span>{{ compareResult.summary }}</span>
            </div>
          </header>

          <div class="compare-metrics">
            <div><span>旧版实体</span><strong>{{ compareResult.left.entityCount }}</strong></div>
            <div><span>新版实体</span><strong>{{ compareResult.right.entityCount }}</strong></div>
            <div><span>实体变化</span><strong>{{ signedNumber(compareResult.entityCountDelta) }}</strong></div>
            <div><span>图层变化</span><strong>{{ compareLayerChangeCount }}</strong></div>
            <div><span>块变化</span><strong>{{ compareBlockChangeCount }}</strong></div>
            <div><span>文本变化</span><strong>{{ compareTextChangeCount }}</strong></div>
            <div><span>风险提示</span><strong>{{ compareRiskCount }}</strong></div>
          </div>

          <section class="compare-section">
            <h3>版本信息</h3>
            <table class="report-table compact-table">
              <thead>
                <tr><th>版本</th><th>文件</th><th>解析状态</th><th>实体</th><th>图层</th><th>文本</th><th>块参照</th></tr>
              </thead>
              <tbody>
                <tr>
                  <td>{{ compareResult.left.versionNo }}</td>
                  <td>{{ compareResult.left.fileName }}</td>
                  <td>{{ compareResult.left.parseStatus }}</td>
                  <td>{{ compareResult.left.entityCount }}</td>
                  <td>{{ compareResult.left.layerCount }}</td>
                  <td>{{ compareResult.left.textCount }}</td>
                  <td>{{ compareResult.left.blockCount }}</td>
                </tr>
                <tr>
                  <td>{{ compareResult.right.versionNo }}</td>
                  <td>{{ compareResult.right.fileName }}</td>
                  <td>{{ compareResult.right.parseStatus }}</td>
                  <td>{{ compareResult.right.entityCount }}</td>
                  <td>{{ compareResult.right.layerCount }}</td>
                  <td>{{ compareResult.right.textCount }}</td>
                  <td>{{ compareResult.right.blockCount }}</td>
                </tr>
              </tbody>
            </table>
          </section>

          <section class="compare-section grid two">
            <div>
              <h3>风险提示</h3>
              <ul class="report-list">
                <li v-for="hint in compareResult.riskHints" :key="hint">{{ hint }}</li>
              </ul>
            </div>
            <div>
              <h3>复核重点</h3>
              <ul class="report-list">
                <li v-for="focus in compareResult.reviewFocus" :key="focus">{{ focus }}</li>
              </ul>
            </div>
          </section>

          <section class="compare-section">
            <h3>结构变化</h3>
            <div class="compare-diff-grid">
              <div><span>新增图层</span><strong>{{ compareListText(compareResult.addedLayers) }}</strong></div>
              <div><span>删除图层</span><strong>{{ compareListText(compareResult.removedLayers) }}</strong></div>
              <div><span>新增空图层</span><strong>{{ compareListText(compareResult.addedEmptyLayers) }}</strong></div>
              <div><span>删除空图层</span><strong>{{ compareListText(compareResult.removedEmptyLayers) }}</strong></div>
              <div><span>新增块参照</span><strong>{{ compareListText(compareResult.addedBlocks) }}</strong></div>
              <div><span>删除块参照</span><strong>{{ compareListText(compareResult.removedBlocks) }}</strong></div>
            </div>
          </section>

          <section class="compare-section grid two">
            <div>
              <h3>实体类型变化</h3>
              <table class="report-table compact-table">
                <thead><tr><th>类型</th><th>旧</th><th>新</th><th>变化</th></tr></thead>
                <tbody>
                  <tr v-if="!compareResult.typeDeltas.length"><td colspan="4">无实体类型数量变化</td></tr>
                  <tr v-for="delta in compareResult.typeDeltas" :key="delta.name">
                    <td>{{ delta.name }}</td><td>{{ delta.leftCount }}</td><td>{{ delta.rightCount }}</td><td>{{ signedNumber(delta.delta) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div>
              <h3>图层实体变化</h3>
              <table class="report-table compact-table">
                <thead><tr><th>图层</th><th>旧</th><th>新</th><th>变化</th></tr></thead>
                <tbody>
                  <tr v-if="!compareResult.layerDeltas.length"><td colspan="4">无图层实体数量变化</td></tr>
                  <tr v-for="delta in compareResult.layerDeltas" :key="delta.name">
                    <td>{{ delta.name }}</td><td>{{ delta.leftCount }}</td><td>{{ delta.rightCount }}</td><td>{{ signedNumber(delta.delta) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>

          <section class="compare-section grid two">
            <div>
              <h3>新增文本</h3>
              <ul class="report-list">
                <li v-if="!compareResult.addedTexts.length">无新增文本</li>
                <li v-for="text in compareResult.addedTexts" :key="text">{{ text }}</li>
              </ul>
            </div>
            <div>
              <h3>删除文本</h3>
              <ul class="report-list">
                <li v-if="!compareResult.removedTexts.length">无删除文本</li>
                <li v-for="text in compareResult.removedTexts" :key="text">{{ text }}</li>
              </ul>
            </div>
          </section>
        </article>
      </section>

      <section v-if="tab === 'knowledge'">
        <div class="knowledge-workbench">
          <div class="panel knowledge-overview">
            <div class="section-title">
              <div>
                <p class="eyebrow">Knowledge graph</p>
                <h2>知识依据 / 规则关系图谱</h2>
                <p class="hint">用于查看审查规则、知识条款和依据关系，辅助确认规则是否有可追溯来源。</p>
              </div>
              <button type="button" :disabled="knowledgeLoading" @click="refreshKnowledgeGraph">
                {{ knowledgeLoading ? '加载中...' : '刷新图谱' }}
              </button>
            </div>
            <p v-if="knowledgeMessage" class="error">{{ knowledgeMessage }}</p>
            <div v-if="knowledgeGraph" class="knowledge-metrics">
              <div class="knowledge-metric metric-rules"><span>规则节点</span><strong>{{ knowledgeGraph.ruleCount }}</strong></div>
              <div class="knowledge-metric metric-clauses"><span>知识条款</span><strong>{{ knowledgeGraph.clauseCount }}</strong></div>
              <div class="knowledge-metric metric-relations"><span>依据关系</span><strong>{{ knowledgeGraphEdges.length }}</strong></div>
              <div class="knowledge-metric metric-coverage"><span>依据覆盖率</span><strong>{{ knowledgeRuleCoverageText }}</strong></div>
            </div>
            <div v-if="knowledgeGraph" class="knowledge-filter">
              <label>
                图谱筛选
                <input v-model="knowledgeSearch" placeholder="输入规则名称、条款编码、OCR、图层、标题栏等关键词" />
              </label>
              <span>当前显示 {{ filteredKnowledgeGraphNodes.length }} / {{ knowledgeGraphNodes.length }} 个节点</span>
            </div>
          </div>

          <div v-if="knowledgeGraph" class="knowledge-graph-shell">
            <div class="knowledge-graph-head">
              <div>
                <strong>关系图谱</strong>
                <span>{{ knowledgeCoverageText }}</span>
              </div>
              <div class="knowledge-summary-pills">
                <span v-for="(count, type) in knowledgeNodeTypeCounts" :key="type">{{ graphTypeLabel(String(type)) }}：{{ count }}</span>
                <span>{{ graphRelationLabel('BASED_ON') }}：{{ knowledgeGraphEdges.length }}</span>
              </div>
            </div>
            <div ref="knowledgeGraphCanvas" class="knowledge-graph-canvas" aria-label="规则和知识条款关系图"></div>
          </div>

          <div v-if="knowledgeGraph" class="knowledge-data-grid">
            <div class="panel knowledge-data-panel">
              <div class="knowledge-panel-head">
                <div>
                  <p class="eyebrow">Nodes</p>
                  <h2>节点清单</h2>
                </div>
                <span class="dashboard-total">第 {{ knowledgeNodePage }} / {{ knowledgeNodeTotalPages }} 页</span>
              </div>
              <div class="knowledge-table-scroll">
                <table class="report-table compact-table knowledge-table">
                  <thead><tr><th>类型</th><th>名称</th><th>说明</th><th>指标</th></tr></thead>
                  <tbody>
                    <tr v-if="!pagedKnowledgeGraphNodes.length"><td colspan="4">暂无匹配节点</td></tr>
                    <tr v-for="node in pagedKnowledgeGraphNodes" :key="node.id">
                      <td><span class="knowledge-chip">{{ graphTypeLabel(node.type) }}</span></td>
                      <td><strong>{{ node.detail || node.label }}</strong><small>{{ node.label }}</small></td>
                      <td>{{ node.detail || '暂无说明' }}</td>
                      <td>{{ graphNodeMetricsText(node) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div class="knowledge-node-pager">
                <button type="button" class="secondary" :disabled="knowledgeNodePage <= 1" @click="knowledgeNodePage -= 1">上一页</button>
                <span>共 {{ filteredKnowledgeGraphNodes.length }} 个节点</span>
                <button type="button" class="secondary" :disabled="knowledgeNodePage >= knowledgeNodeTotalPages" @click="knowledgeNodePage += 1">下一页</button>
              </div>
            </div>

            <div class="panel knowledge-data-panel">
              <div class="knowledge-panel-head">
                <div>
                  <p class="eyebrow">Relations</p>
                  <h2>依据关系</h2>
                </div>
                <span class="dashboard-total">共 {{ knowledgeGraphEdges.length }} 条</span>
              </div>
              <div class="knowledge-table-scroll">
                <table class="report-table compact-table knowledge-table knowledge-relation-table">
                  <thead><tr><th>起点</th><th>关系</th><th>终点</th></tr></thead>
                  <tbody>
                    <tr v-if="!knowledgeGraphEdges.length"><td colspan="3">暂无关系</td></tr>
                    <tr v-for="edge in knowledgeGraphEdges" :key="`${edge.from}-${edge.relation}-${edge.to}`">
                      <td>{{ graphNodeLabel(edge.from) }}</td>
                      <td><span class="knowledge-relation">{{ graphRelationLabel(edge.relation) }}</span></td>
                      <td>{{ graphNodeLabel(edge.to) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          <div v-else-if="!knowledgeLoading" class="panel empty-state">
            <strong>尚未加载知识图谱</strong>
            <p>点击刷新图谱，系统会从当前可访问的规则和知识条款中生成依据关系视图。</p>
          </div>
        </div>
      </section>
  </AppShell>
</template>
