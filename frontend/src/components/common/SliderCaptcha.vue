<template>
  <div class="space-y-2">
    <div class="flex items-center justify-between">
      <span class="text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary">
        安全验证
      </span>
      <button
        type="button"
        @click="loadChallenge()"
        :disabled="loading || verifying"
        class="inline-flex items-center gap-1 text-xs text-ink-muted dark:text-dark-ink-muted hover:text-ink-primary dark:hover:text-dark-ink-primary disabled:opacity-50 transition-colors"
        title="刷新拼图"
        aria-label="刷新拼图验证码"
      >
        <RotateCw
          class="w-3.5 h-3.5"
          :class="loading ? 'animate-spin' : ''"
          :stroke-width="1.5"
          aria-hidden="true"
        />
        <span>换一张</span>
      </button>
    </div>

    <!-- 拼图画布区（全高透明拼图块纯水平位移，任意缩放零纵轴偏移） -->
    <div
      ref="boardRef"
      class="relative w-full aspect-[320/150] rounded-lg border border-border-subtle dark:border-dark-border-subtle bg-surface-inset dark:bg-dark-surface-inset overflow-hidden select-none"
    >
      <div
        v-if="loading && !challenge"
        class="absolute inset-0 flex items-center justify-center text-xs text-ink-muted dark:text-dark-ink-muted animate-pulse"
      >
        正在加载拼图...
      </div>

      <template v-else-if="challenge">
        <img
          :src="challenge.bg_image"
          alt="拼图验证底图"
          draggable="false"
          class="absolute inset-0 w-full h-full object-fill pointer-events-none select-none"
        />
        <img
          :src="challenge.piece_image"
          alt="拼图滑块"
          draggable="false"
          class="absolute top-0 left-0 h-full pointer-events-none select-none will-change-transform"
          :class="!isDragging ? 'transition-transform duration-200 ease-out' : ''"
          :style="{
            width: `${(challenge.piece_width / challenge.width) * 100}%`,
            transform: `translate3d(${pieceDragPx}px, 0, 0)`,
          }"
        />
      </template>

      <div
        v-else-if="errorText"
        class="absolute inset-0 flex flex-col items-center justify-center gap-2 px-4 text-center"
      >
        <span class="text-xs text-danger-text dark:text-dark-danger-text">{{ errorText }}</span>
        <button
          type="button"
          @click="loadChallenge()"
          class="h-7 px-3 rounded-md border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card text-xs font-medium text-ink-primary dark:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
        >
          重新加载
        </button>
      </div>

      <!-- 验证通过遮罩条 -->
      <div
        v-if="status === 'verified'"
        class="absolute inset-x-0 bottom-0 px-3 py-1.5 bg-status-mounted-bg/95 dark:bg-dark-status-mounted-bg/95 border-t border-status-mounted-border dark:border-dark-status-mounted-border text-status-mounted-text dark:text-dark-status-mounted-text text-xs font-medium flex items-center justify-center gap-1.5"
      >
        <Check class="w-3.5 h-3.5 shrink-0" :stroke-width="2" aria-hidden="true" />
        <span>拼图验证已通过</span>
      </div>
    </div>

    <!-- 滑动轨道与专用无障碍拖动手柄 -->
    <div
      ref="trackRef"
      class="relative h-10 rounded-lg border overflow-hidden transition-colors"
      :class="trackClass"
    >
      <!-- 进度填充条 -->
      <div
        class="absolute inset-y-0 left-0 pointer-events-none"
        :class="[fillClass, !isDragging ? 'transition-[width] duration-200 ease-out' : '']"
        :style="{ width: `${handleLeftPx + (handleWidth / 2)}px` }"
        aria-hidden="true"
      ></div>

      <!-- 轨道提示文本 -->
      <div
        class="absolute inset-0 flex items-center justify-center px-12 text-xs font-medium pointer-events-none select-none truncate"
        :class="labelClass"
      >
        {{ trackLabel }}
      </div>

      <!-- 专用原生按钮手柄（Pointer Capture + 键盘方向键支持） -->
      <button
        ref="handleRef"
        type="button"
        :disabled="loading || verifying || status === 'verified' || !challenge"
        aria-label="拼图验证滑块手柄，可向右拖动或使用左右方向键微调后按回车校验"
        @pointerdown="onPointerDown"
        @pointermove="onPointerMove"
        @pointerup="onPointerUp"
        @pointercancel="onPointerCancel"
        @lostpointercapture="onLostPointerCapture"
        @keydown="onHandleKeydown"
        class="captcha-handle absolute top-0.5 bottom-0.5 left-0.5 w-10 rounded-md border flex items-center justify-center shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent dark:focus-visible:ring-accent-dark disabled:cursor-default"
        :class="[handleClass, isDragging ? 'dragging' : '', !isDragging ? 'transition-transform duration-200 ease-out' : '']"
        :style="{ transform: `translate3d(${handleLeftPx}px, 0, 0)` }"
      >
        <Loader2 v-if="verifying" class="w-4 h-4 animate-spin" :stroke-width="1.75" aria-hidden="true" />
        <Check v-else-if="status === 'verified'" class="w-4 h-4" :stroke-width="2" aria-hidden="true" />
        <ChevronsRight v-else class="w-4 h-4" :stroke-width="1.75" aria-hidden="true" />
      </button>
    </div>

    <!-- 屏读器实时状态播报 -->
    <div class="sr-only" aria-live="polite">{{ liveAnnouncement }}</div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { Check, ChevronsRight, Loader2, RotateCw } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { CaptchaChallengeResponse } from '@/types'
import {
  clampDragOffset,
  compactDragTrail,
  computeMaxDragPx,
  toNaturalOffsetX,
  type DragTrailPoint,
} from '@/utils/sliderCaptcha'

const props = defineProps<{
  modelValue: string
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
  (e: 'verified', token: string): void
}>()

type CaptchaStatus = 'idle' | 'verified' | 'error'

const boardRef = ref<HTMLElement | null>(null)
const trackRef = ref<HTMLElement | null>(null)
const handleRef = ref<HTMLButtonElement | null>(null)

const challenge = ref<CaptchaChallengeResponse | null>(null)
const loading = ref(false)
const verifying = ref(false)
const isDragging = ref(false)
const status = ref<CaptchaStatus>('idle')
const errorText = ref('')
const liveAnnouncement = ref('')

const handleWidth = 40
const handleLeftPx = ref(0)
const pieceDragPx = ref(0)
const boardWidth = ref(320)
const trackWidth = ref(320)

let startClientX = 0
let startHandlePx = 0
let dragStartTime = 0
let trail: DragTrailPoint[] = []
let resetTimer: ReturnType<typeof setTimeout> | null = null
let activePointerId: number | null = null
let resizeObserver: ResizeObserver | null = null

const maxTrackPx = computed(() => Math.max(0, trackWidth.value - handleWidth - 4))
const maxPiecePx = computed(() => {
  if (!challenge.value) return 0
  return computeMaxDragPx(boardWidth.value, challenge.value.width, challenge.value.piece_width)
})

const trackClass = computed(() => {
  if (status.value === 'verified') {
    return 'bg-status-mounted-bg dark:bg-dark-status-mounted-bg border-status-mounted-border dark:border-dark-status-mounted-border'
  }
  if (status.value === 'error') {
    return 'bg-danger-bg dark:bg-dark-danger-bg border-danger-text/40 dark:border-dark-danger-text/40'
  }
  return 'bg-surface-inset dark:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle'
})

const fillClass = computed(() => {
  if (status.value === 'verified') {
    return 'bg-status-mounted-text/15 dark:bg-dark-status-mounted-text/20'
  }
  if (status.value === 'error') {
    return 'bg-danger-text/15 dark:bg-dark-danger-text/20'
  }
  return 'bg-accent/15 dark:bg-accent-dark/20'
})

const labelClass = computed(() => {
  if (status.value === 'verified') return 'text-status-mounted-text dark:text-dark-status-mounted-text'
  if (status.value === 'error') return 'text-danger-text dark:text-dark-danger-text'
  return 'text-ink-muted dark:text-dark-ink-muted'
})

const handleClass = computed(() => {
  if (status.value === 'verified') {
    return 'bg-status-mounted-text dark:bg-dark-status-mounted-text border-transparent text-white dark:text-dark-surface-sidebar'
  }
  if (status.value === 'error') {
    return 'bg-danger-text dark:bg-dark-danger-text border-transparent text-white dark:text-dark-surface-sidebar'
  }
  if (isDragging.value) {
    return 'bg-ink-primary dark:bg-dark-ink-primary border-transparent text-surface-canvas dark:text-dark-surface-sidebar'
  }
  return 'bg-surface-card dark:bg-dark-surface-card border-border-strong dark:border-dark-border-strong text-ink-primary dark:text-dark-ink-primary hover:border-accent dark:hover:border-accent-dark'
})

const trackLabel = computed(() => {
  if (loading.value) return '正在准备拼图...'
  if (verifying.value) return '正在校验...'
  if (status.value === 'verified') return '验证通过'
  if (status.value === 'error') return errorText.value || '未对齐，请重试'
  if (isDragging.value || handleLeftPx.value > 2) return ''
  return '向右拖动滑块完成拼图'
})

function measureWidths() {
  if (boardRef.value) {
    const w = boardRef.value.getBoundingClientRect().width
    if (w > 0) boardWidth.value = w
  }
  if (trackRef.value) {
    const w = trackRef.value.getBoundingClientRect().width
    if (w > 0) trackWidth.value = w
  }
  if (maxTrackPx.value > 0) {
    const clamped = clampDragOffset(handleLeftPx.value, maxTrackPx.value)
    handleLeftPx.value = clamped
    pieceDragPx.value = (clamped / maxTrackPx.value) * maxPiecePx.value
  }
}

function clearResetTimer() {
  if (resetTimer) {
    clearTimeout(resetTimer)
    resetTimer = null
  }
}

function resetHandlePosition() {
  handleLeftPx.value = 0
  pieceDragPx.value = 0
  trail = []
  dragStartTime = 0
}

function announce(text: string) {
  liveAnnouncement.value = ''
  requestAnimationFrame(() => {
    liveAnnouncement.value = text
  })
}

async function loadChallenge() {
  clearResetTimer()
  loading.value = true
  verifying.value = false
  isDragging.value = false
  status.value = 'idle'
  errorText.value = ''
  resetHandlePosition()
  if (props.modelValue) {
    emit('update:modelValue', '')
  }

  try {
    const data = await api.getAuthCaptcha()
    challenge.value = data
    requestAnimationFrame(measureWidths)
  } catch (err: any) {
    challenge.value = null
    errorText.value = err?.response?.data?.message || '拼图加载失败，请重试'
  } finally {
    loading.value = false
  }
}

function setPositionFromHandle(nextHandlePx: number) {
  measureWidths()
  const clamped = clampDragOffset(nextHandlePx, maxTrackPx.value)
  handleLeftPx.value = clamped
  const ratio = maxTrackPx.value > 0 ? clamped / maxTrackPx.value : 0
  pieceDragPx.value = clampDragOffset(ratio * maxPiecePx.value, maxPiecePx.value)

  if (challenge.value) {
    const naturalX = toNaturalOffsetX(pieceDragPx.value, boardWidth.value, challenge.value.width)
    const elapsed = Math.max(0, Math.round(performance.now() - dragStartTime))
    trail.push({ x: naturalX, t: elapsed })
  }
}

function onPointerDown(event: PointerEvent) {
  if (event.button !== 0 || loading.value || verifying.value || status.value === 'verified' || !challenge.value) {
    return
  }
  clearResetTimer()
  measureWidths()
  status.value = 'idle'
  errorText.value = ''
  startClientX = event.clientX
  startHandlePx = handleLeftPx.value
  dragStartTime = performance.now()
  trail = [{ x: toNaturalOffsetX(pieceDragPx.value, boardWidth.value, challenge.value.width), t: 0 }]
  isDragging.value = true
  activePointerId = event.pointerId
  handleRef.value?.setPointerCapture(event.pointerId)
}

function onPointerMove(event: PointerEvent) {
  if (!isDragging.value || activePointerId !== event.pointerId) return
  if (!handleRef.value?.hasPointerCapture(event.pointerId)) return
  setPositionFromHandle(startHandlePx + (event.clientX - startClientX))
}

function onPointerUp(event: PointerEvent) {
  if (activePointerId !== event.pointerId) return
  if (handleRef.value?.hasPointerCapture(event.pointerId)) {
    handleRef.value.releasePointerCapture(event.pointerId)
  }
  isDragging.value = false
  activePointerId = null
  void submitVerification()
}

function onPointerCancel(event: PointerEvent) {
  if (activePointerId !== event.pointerId) return
  isDragging.value = false
  activePointerId = null
  resetHandlePosition()
}

function onLostPointerCapture() {
  isDragging.value = false
  activePointerId = null
}

function onHandleKeydown(event: KeyboardEvent) {
  if (loading.value || verifying.value || status.value === 'verified' || !challenge.value) return
  if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
    event.preventDefault()
    if (!dragStartTime) {
      dragStartTime = performance.now()
      trail = [{ x: toNaturalOffsetX(pieceDragPx.value, boardWidth.value, challenge.value.width), t: 0 }]
    }
    const delta = event.key === 'ArrowRight' ? 6 : -6
    setPositionFromHandle(handleLeftPx.value + delta)
    announce('滑块已移动')
  } else if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault()
    void submitVerification()
  }
}

async function submitVerification() {
  if (!challenge.value || verifying.value || status.value === 'verified') return
  if (pieceDragPx.value < 12) {
    resetHandlePosition()
    return
  }

  verifying.value = true
  const offsetNaturalX = toNaturalOffsetX(pieceDragPx.value, boardWidth.value, challenge.value.width)
  const durationMs = Math.max(0, Math.round(performance.now() - dragStartTime))
  const sampledTrail = compactDragTrail(trail, 60)

  try {
    const res = await api.verifyAuthCaptcha({
      challenge_id: challenge.value.challenge_id,
      offset_x: offsetNaturalX,
      duration_ms: durationMs,
      trail: sampledTrail,
    })
    if (res.success && res.captcha_token) {
      status.value = 'verified'
      errorText.value = ''
      emit('update:modelValue', res.captcha_token)
      emit('verified', res.captcha_token)
      announce('拼图验证已通过')
    } else {
      handleVerifyFailure(res.message || '未对齐缺口，请重试', Boolean(res.refresh_required))
    }
  } catch (err: any) {
    const data = err?.response?.data
    handleVerifyFailure(data?.message || '验证失败，请重试', Boolean(data?.refresh_required))
  } finally {
    verifying.value = false
  }
}

function handleVerifyFailure(msg: string, shouldRefresh: boolean) {
  status.value = 'error'
  errorText.value = msg
  emit('update:modelValue', '')
  announce(msg)
  clearResetTimer()
  resetTimer = setTimeout(() => {
    if (shouldRefresh) {
      void loadChallenge()
    } else {
      status.value = 'idle'
      errorText.value = ''
      resetHandlePosition()
    }
  }, 700)
}

function reset() {
  void loadChallenge()
}

defineExpose({ reset })

onMounted(() => {
  void loadChallenge()
  if (typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(() => measureWidths())
    if (boardRef.value) resizeObserver.observe(boardRef.value)
    if (trackRef.value) resizeObserver.observe(trackRef.value)
  }
})

onUnmounted(() => {
  clearResetTimer()
  resizeObserver?.disconnect()
})
</script>

<style scoped>
.captcha-handle {
  cursor: grab;
  touch-action: none;
  -webkit-user-select: none;
  user-select: none;
}

.captcha-handle.dragging {
  cursor: grabbing;
}
</style>
