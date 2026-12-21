/**
 * 全局轻反馈与确认对话框状态管理（替代浏览器原生 alert / confirm）
 *
 * 使用单例响应式状态，配合挂载在 App.vue 顶层的 <AppFeedbackHost /> 渲染。
 */
import { reactive, readonly } from 'vue'

export type ToastVariant = 'success' | 'error' | 'warning' | 'info'

export interface ToastItem {
  id: number
  message: string
  variant: ToastVariant
  duration: number
}

export interface ConfirmOptions {
  /** 对话框标题 */
  title: string
  /** 正文说明，支持换行 */
  message?: string
  /** 确认按钮文案，默认“确定” */
  confirmText?: string
  /** 取消按钮文案，默认“取消” */
  cancelText?: string
  /** 是否为高危破坏性操作（红色确认按钮） */
  danger?: boolean
}

interface ConfirmState {
  open: boolean
  title: string
  message: string
  confirmText: string
  cancelText: string
  danger: boolean
}

const MAX_TOASTS = 4
let toastSeed = 1
const timerMap = new Map<number, ReturnType<typeof setTimeout>>()

const state = reactive<{
  toasts: ToastItem[]
  confirm: ConfirmState
}>({
  toasts: [],
  confirm: {
    open: false,
    title: '',
    message: '',
    confirmText: '确定',
    cancelText: '取消',
    danger: false,
  },
})

let confirmResolver: ((result: boolean) => void) | null = null

/** 手动关闭一条 Toast */
export function dismissToast(id: number): void {
  const timer = timerMap.get(id)
  if (timer) {
    clearTimeout(timer)
    timerMap.delete(id)
  }
  const idx = state.toasts.findIndex((item) => item.id === id)
  if (idx !== -1) {
    state.toasts.splice(idx, 1)
  }
}

/** 推入一条 Toast 通知 */
export function pushToast(
  message: string,
  variant: ToastVariant = 'info',
  duration = 3200
): number {
  const text = (message || '').trim()
  if (!text) return 0

  const id = toastSeed++
  state.toasts.push({ id, message: text, variant, duration })

  // 超出最大并行条数时移除最早的一条
  while (state.toasts.length > MAX_TOASTS) {
    const oldest = state.toasts[0]
    if (oldest) dismissToast(oldest.id)
  }

  if (duration > 0) {
    const timer = setTimeout(() => dismissToast(id), duration)
    timerMap.set(id, timer)
  }
  return id
}

export const toast = {
  success: (message: string, duration = 2600) => pushToast(message, 'success', duration),
  error: (message: string, duration = 4200) => pushToast(message, 'error', duration),
  warning: (message: string, duration = 3500) => pushToast(message, 'warning', duration),
  info: (message: string, duration = 3000) => pushToast(message, 'info', duration),
  dismiss: dismissToast,
}

/**
 * 弹出苹果毛玻璃风格确认框（Promise<boolean>）
 *
 * 若前一个确认框尚未关闭，先以 false 结算前一个，防止悬空 Promise。
 */
export function confirmDialog(options: ConfirmOptions | string): Promise<boolean> {
  if (confirmResolver) {
    confirmResolver(false)
    confirmResolver = null
  }

  const normalized: ConfirmOptions =
    typeof options === 'string' ? { title: '请确认操作', message: options } : options

  state.confirm.title = normalized.title || '请确认操作'
  state.confirm.message = normalized.message || ''
  state.confirm.confirmText = normalized.confirmText || '确定'
  state.confirm.cancelText = normalized.cancelText || '取消'
  state.confirm.danger = Boolean(normalized.danger)
  state.confirm.open = true

  return new Promise<boolean>((resolve) => {
    confirmResolver = resolve
  })
}

/** 供 AppFeedbackHost 在点击确认/取消或按 ESC 时结算确认框 */
export function resolveConfirm(result: boolean): void {
  state.confirm.open = false
  if (confirmResolver) {
    const resolver = confirmResolver
    confirmResolver = null
    resolver(result)
  }
}

/** 供组件统一获取全局反馈能力 */
export function useFeedback() {
  return {
    toast,
    confirmDialog,
    dismissToast,
  }
}

/** 供 AppFeedbackHost 读取只读响应式状态 */
export function useFeedbackState() {
  return {
    toasts: readonly(state.toasts),
    confirm: readonly(state.confirm),
    dismissToast,
    resolveConfirm,
  }
}
