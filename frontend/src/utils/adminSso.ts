import { resolveAdminUrl } from '../config/edition.ts'

export interface AdminUserLike {
  is_staff?: boolean
  is_superuser?: boolean
}

export interface AdminWindowLike {
  opener: unknown
  closed: boolean
  location: { replace: (url: string) => void }
  close: () => void
}

export interface AdminSsoDeps {
  adminBaseUrl?: string
  requestTicket: (nextPath: string) => Promise<string>
  onError: (message: string) => void
  openWindow?: (url: string, target?: string, features?: string) => AdminWindowLike | null
}

/** 仅允许工作人员或超级管理员显示并使用 Django Admin 自动登录入口。 */
export function canAccessAdmin(user?: AdminUserLike | null): boolean {
  return Boolean(user && (user.is_staff || user.is_superuser))
}

/** 拼接带一次性票据的 Django Admin SSO 跳转 URL。 */
export function buildAdminSsoUrl(ticket: string, rawBase: string = ''): string {
  const path = `/admin/sso/?ticket=${encodeURIComponent(ticket)}`
  return resolveAdminUrl(path, rawBase)
}

function extractErrorMessage(err: unknown): string {
  if (err && typeof err === 'object') {
    const maybe = err as { response?: { data?: { message?: string; detail?: string } }; message?: string }
    if (maybe.response?.data?.message) return maybe.response.data.message
    if (maybe.response?.data?.detail) return maybe.response.data.detail
    if (maybe.message) return maybe.message
  }
  return '自动登录后台失败，请重试'
}

/**
 * 同步预开空白标签页再异步换取一次性票据，避免被浏览器拦截弹窗；
 * 失败时自动关闭空白标签页并通过 onError 提示原因。
 */
export async function openAdminWithSso(
  nextPath: string,
  deps: AdminSsoDeps,
): Promise<boolean> {
  const openFn =
    deps.openWindow ??
    ((url: string, target?: string, features?: string) =>
      window.open(url, target, features) as unknown as AdminWindowLike | null)

  // 同步打开占位页并立即清空 opener，保留导航句柄同时防止 reverse tabnabbing
  const placeholder = openFn('about:blank', '_blank')
  if (placeholder) {
    placeholder.opener = null
  }

  try {
    const ticket = await deps.requestTicket(nextPath)
    if (!ticket) {
      throw new Error('未获取到有效的后台登录票据')
    }

    const ssoUrl = buildAdminSsoUrl(ticket, deps.adminBaseUrl || '')
    if (placeholder && !placeholder.closed) {
      placeholder.location.replace(ssoUrl)
      return true
    }

    const fallbackWin = openFn(ssoUrl, '_blank', 'noopener,noreferrer')
    if (fallbackWin) {
      return true
    }

    deps.onError('浏览器拦截了新标签页弹窗，请允许弹出窗口后重试')
    return false
  } catch (err) {
    if (placeholder && !placeholder.closed) {
      placeholder.close()
    }
    deps.onError(extractErrorMessage(err))
    return false
  }
}
