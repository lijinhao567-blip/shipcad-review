import type { MainTab } from './navigation'

export type AuthSurface = MainTab | 'login'

export function authHeaderTitle(authenticated: boolean, displayName?: string, username?: string): string {
  if (!authenticated) return '登录'
  return displayName || username || '当前账号'
}

export function resolveAfterLoginTarget(previous: AuthSurface, fallback: MainTab = 'dashboard'): MainTab {
  return previous === 'login' ? fallback : previous
}

export function shouldShowReviewFlow(surface: AuthSurface): boolean {
  return surface !== 'login'
}
