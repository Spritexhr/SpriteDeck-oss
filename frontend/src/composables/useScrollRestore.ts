/**
 * 主滚动容器位置保存、回顶与跨路由返航渐进恢复（含呼吸高亮反馈）
 */
import { ref, nextTick } from 'vue'

export interface RestoreScrollOptions {
  targetScroll: number
  lastId?: number | null
  cardIdPrefix?: string
  highlightDurationMs?: number
}

export function useScrollRestore(containerId = 'main-scroll-container') {
  const highlightedId = ref<number | null>(null)

  function getContainer(): HTMLElement | null {
    return document.getElementById(containerId) || document.querySelector('main')
  }

  function readScrollTop(): number {
    return getContainer()?.scrollTop || 0
  }

  function scrollToTop(smooth = true): void {
    const container = getContainer()
    if (!container) return
    container.scrollTo({ top: 0, behavior: smooth ? 'smooth' : 'auto' })
  }

  function restoreScroll({
    targetScroll,
    lastId = null,
    cardIdPrefix = 'mistake-card-',
    highlightDurationMs = 2500,
  }: RestoreScrollOptions): void {
    if (lastId) {
      highlightedId.value = lastId
      setTimeout(() => {
        if (highlightedId.value === lastId) {
          highlightedId.value = null
        }
      }, highlightDurationMs)
    }

    if (targetScroll <= 0 && !lastId) return

    const applyScroll = () => {
      const container = getContainer()
      if (!container) return

      if (targetScroll > 0) {
        container.scrollTop = targetScroll
      }

      if (lastId) {
        const card = document.getElementById(`${cardIdPrefix}${lastId}`)
        if (card) {
          const rect = card.getBoundingClientRect()
          const containerRect = container.getBoundingClientRect()
          if (rect.top < containerRect.top || rect.bottom > containerRect.bottom) {
            card.scrollIntoView({ block: 'center', behavior: 'smooth' })
          }
        }
      }
    }

    // 三帧渐进恢复：首帧定位、80ms 文本重排、280ms KaTeX 公式与图片撑开后锁定
    nextTick(applyScroll)
    setTimeout(applyScroll, 80)
    setTimeout(applyScroll, 280)
  }

  return {
    highlightedId,
    getContainer,
    readScrollTop,
    scrollToTop,
    restoreScroll,
  }
}
