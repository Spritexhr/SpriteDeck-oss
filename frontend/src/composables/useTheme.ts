import { ref } from 'vue'

export type ThemePreference = 'light' | 'dark' | null

export const THEME_STORAGE_KEY = 'spritedeck_theme'

/**
 * 解析当前应渲染的明暗模式（无覆盖值时跟随系统偏好）
 */
export function resolveRenderedScheme(stored: ThemePreference, systemDark: boolean): 'light' | 'dark' {
  if (stored === 'dark' || stored === 'light') {
    return stored
  }
  return systemDark ? 'dark' : 'light'
}

/**
 * 计算用户点击二态主题按钮后应写入 localStorage 的值：
 * - 切到当前相反模式；
 * - 若目标与当前系统偏好一致，返回 null（删除存储，恢复跟随系统）；
 * - 若目标与当前系统偏好不同，返回对应字面量固定该模式。
 */
export function computeNextStoredTheme(renderedDark: boolean, systemDark: boolean): ThemePreference {
  const target: 'light' | 'dark' = renderedDark ? 'light' : 'dark'
  const systemScheme: 'light' | 'dark' = systemDark ? 'dark' : 'light'
  return target === systemScheme ? null : target
}

const isDark = ref(false)
let initialized = false
let mediaQuery: MediaQueryList | null = null

function readStoredTheme(): ThemePreference {
  try {
    const raw = localStorage.getItem(THEME_STORAGE_KEY)
    if (raw === 'light' || raw === 'dark') return raw
  } catch {
    // 隐私模式下忽略读取异常
  }
  return null
}

function getSystemDark(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false
  return window.matchMedia('(prefers-color-scheme: dark)').matches
}

function applySchemeToDom(stored: ThemePreference, systemDark: boolean) {
  const rendered = resolveRenderedScheme(stored, systemDark)
  isDark.value = rendered === 'dark'

  if (typeof document === 'undefined') return
  document.documentElement.classList.toggle('dark', isDark.value)
  const meta = document.querySelector('meta[name="color-scheme"]')
  if (meta) {
    meta.setAttribute('content', stored ?? 'light dark')
  }
}

function handleSystemChange(event: MediaQueryListEvent) {
  const stored = readStoredTheme()
  if (stored === null) {
    applySchemeToDom(null, event.matches)
  }
}

function handleStorageEvent(event: StorageEvent) {
  if (event.key !== THEME_STORAGE_KEY && event.key !== null) return
  applySchemeToDom(readStoredTheme(), getSystemDark())
}

function ensureInitialized() {
  if (initialized || typeof window === 'undefined') return
  initialized = true
  applySchemeToDom(readStoredTheme(), getSystemDark())
  if (window.matchMedia) {
    mediaQuery = window.matchMedia('(prefers-color-scheme: dark)')
    mediaQuery.addEventListener?.('change', handleSystemChange)
  }
  window.addEventListener('storage', handleStorageEvent)
}

export function useTheme() {
  ensureInitialized()

  function toggleTheme() {
    const systemDark = getSystemDark()
    const nextStored = computeNextStoredTheme(isDark.value, systemDark)
    try {
      if (nextStored === null) {
        localStorage.removeItem(THEME_STORAGE_KEY)
      } else {
        localStorage.setItem(THEME_STORAGE_KEY, nextStored)
      }
    } catch {
      // 存储受阻时仍更新当前视图主题
    }
    applySchemeToDom(nextStored, systemDark)
  }

  return {
    isDark,
    toggleTheme,
  }
}
