/**
 * 全站统一大图灯箱交互状态（缩放、旋转、滚轮缩放、快捷复位）
 *
 * 配合 <ImageLightbox :lightbox="lightbox" /> 使用，取代各视图重复手写灯箱状态。
 */
import { ref, type Ref } from 'vue'

export interface ImageLightboxController {
  isOpen: Ref<boolean>
  imageUrl: Ref<string>
  title: Ref<string>
  zoom: Ref<number>
  rotation: Ref<number>
  open: (url: string, title?: string) => void
  close: () => void
  zoomIn: () => void
  zoomOut: () => void
  toggleZoom: () => void
  rotateCW: () => void
  reset: () => void
  handleWheel: (e: WheelEvent) => void
}

const MIN_ZOOM = 0.5
const MAX_ZOOM = 4
const ZOOM_STEP = 0.25

function clampZoom(value: number): number {
  return Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, Math.round(value * 100) / 100))
}

export function useImageLightbox(): ImageLightboxController {
  const isOpen = ref(false)
  const imageUrl = ref('')
  const title = ref('')
  const zoom = ref(1)
  const rotation = ref(0)

  function open(url: string, caption = '高清大图预览') {
    if (!url) return
    imageUrl.value = url
    title.value = caption
    zoom.value = 1
    rotation.value = 0
    isOpen.value = true
  }

  function close() {
    isOpen.value = false
    zoom.value = 1
    rotation.value = 0
  }

  function zoomIn() {
    zoom.value = clampZoom(zoom.value + ZOOM_STEP)
  }

  function zoomOut() {
    zoom.value = clampZoom(zoom.value - ZOOM_STEP)
  }

  function toggleZoom() {
    zoom.value = zoom.value > 1.05 ? 1 : 1.75
  }

  function rotateCW() {
    rotation.value = (rotation.value + 90) % 360
  }

  function reset() {
    zoom.value = 1
    rotation.value = 0
  }

  function handleWheel(e: WheelEvent) {
    if (!isOpen.value) return
    const delta = e.deltaY < 0 ? 0.15 : -0.15
    zoom.value = clampZoom(zoom.value + delta)
  }

  return {
    isOpen,
    imageUrl,
    title,
    zoom,
    rotation,
    open,
    close,
    zoomIn,
    zoomOut,
    toggleZoom,
    rotateCW,
    reset,
    handleWheel,
  }
}
