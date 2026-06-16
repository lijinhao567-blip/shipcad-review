export type MainTab = 'dashboard' | 'projects' | 'issues' | 'reports' | 'knowledge' | 'status' | 'audit' | 'users'

export type NavItem = {
  key: MainTab
  label: string
  icon: string
  requiresAuth?: boolean
  permission?: string
}

export const NAV_ITEMS: NavItem[] = [
  { key: 'dashboard', label: '统计看板', icon: 'layout-dashboard' },
  { key: 'projects', label: '项目与图纸', icon: 'folder-kanban' },
  { key: 'issues', label: '问题闭环', icon: 'badge-alert' },
  { key: 'reports', label: '报告与对比', icon: 'file-bar-chart' },
  { key: 'knowledge', label: '知识图谱', icon: 'network', requiresAuth: true },
  { key: 'users', label: '账号与用户', icon: 'users-round', requiresAuth: true },
  { key: 'audit', label: '审计日志', icon: 'shield-check', permission: 'AUDIT_VIEW' },
  { key: 'status', label: '系统状态', icon: 'activity' },
]

export function visibleNavItems(authenticated: boolean, can: (permission: string) => boolean): NavItem[] {
  return NAV_ITEMS.filter((item) => {
    if (item.permission) return can(item.permission)
    if (item.requiresAuth) return authenticated
    return true
  })
}
