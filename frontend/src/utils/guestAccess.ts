import type { AuthStatus } from '@/types'

export const GUEST_READONLY_ERROR_CODE = 'guest_readonly_login_required'
export const GUEST_AUTH_EVENT = 'spritedeck:guest-auth-required'
export const DEFAULT_GUEST_PROMPT_MESSAGE = '当前为公共只读预览模式，登录或凭邀请码注册后即可保存错题、笔记、卡带与个人进度。'

export function isGuestPreviewAllowed(status: AuthStatus | null | undefined): boolean {
  if (!status || status.single_user_mode === true) return false
  return status.guest_preview_enabled === true
}

export function isRegistrationAllowed(status: AuthStatus | null | undefined): boolean {
  if (!status || status.single_user_mode === true) return false
  return status.registration_enabled === true
}

export function isInviteRequired(status: AuthStatus | null | undefined): boolean {
  if (!status) return true
  return status.registration_requires_invite !== false
}

export function isCaptchaRequired(status: AuthStatus | null | undefined): boolean {
  if (!status || status.single_user_mode === true) return false
  return status.captcha_enabled === true
}

export function isGuestReadonlyError(statusCode: number | undefined, data: unknown): boolean {
  if (statusCode !== 401 || !data || typeof data !== 'object') return false
  return (data as { code?: unknown }).code === GUEST_READONLY_ERROR_CODE
}

export function sanitizeRedirectPath(rawRedirect: string | undefined | null): string {
  const cleaned = (rawRedirect || '').trim()
  if (!cleaned || !cleaned.startsWith('/') || cleaned.startsWith('//') || cleaned.startsWith('/login')) {
    return '/'
  }
  return cleaned
}

export function buildAuthLocation(mode: 'login' | 'register', redirectPath?: string | null): {
  path: string
  query: Record<string, string>
} {
  const query: Record<string, string> = {}
  if (mode === 'register') {
    query.tab = 'register'
  }
  const safeRedirect = sanitizeRedirectPath(redirectPath)
  if (safeRedirect !== '/') {
    query.redirect = safeRedirect
  }
  return { path: '/login', query }
}
