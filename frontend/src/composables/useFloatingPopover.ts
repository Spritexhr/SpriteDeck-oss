import { nextTick, onUnmounted, ref, watch, type Ref } from 'vue'

export interface FloatingPopoverOptions {
  width?: number
  gap?: number
}

export function useFloatingPopover(
  triggerRef: Ref<HTMLElement | null>,
  options: FloatingPopoverOptions = {},
) {
  const open = ref(false)
  const panelStyle = ref<Record<string, string>>({})

  const preferredWidth = options.width ?? 360
  const gap = options.gap ?? 8

  function updatePosition() {
    const el = triggerRef.value
    if (!el || typeof window === 'undefined') return
    const rect = el.getBoundingClientRect()
    const vw = window.innerWidth
    const vh = window.innerHeight
    const margin = 12

    const w = Math.min(preferredWidth, vw - margin * 2)
    const left = Math.max(margin, Math.min(rect.right - w, vw - w - margin))
    const top = Math.max(margin, Math.min(rect.bottom + gap, vh - 220))
    const maxHeight = Math.max(200, vh - top - margin)

    panelStyle.value = {
      position: 'fixed',
      top: `${Math.round(top)}px`,
      left: `${Math.round(left)}px`,
      width: `${Math.round(w)}px`,
      maxHeight: `${Math.round(maxHeight)}px`,
    }
  }

  function close() {
    open.value = false
  }

  function openPopover() {
    open.value = true
  }

  function toggle() {
    open.value = !open.value
  }

  function onKeydown(event: KeyboardEvent) {
    if (event.key === 'Escape' && open.value) {
      close()
    }
  }

  function detachListeners() {
    if (typeof window === 'undefined') return
    window.removeEventListener('resize', updatePosition)
    window.removeEventListener('scroll', updatePosition, true)
    window.removeEventListener('keydown', onKeydown)
  }

  watch(open, (isOpen) => {
    if (isOpen) {
      updatePosition()
      nextTick(updatePosition)
      if (typeof window !== 'undefined') {
        window.addEventListener('resize', updatePosition)
        window.addEventListener('scroll', updatePosition, true)
        window.addEventListener('keydown', onKeydown)
      }
    } else {
      detachListeners()
    }
  })

  onUnmounted(detachListeners)

  return {
    open,
    panelStyle,
    updatePosition,
    openPopover,
    toggle,
    close,
  }
}
