<template>
  <Teleport to="body">
    <!-- 全局右上角 Apple 半透明 Toast 堆叠 -->
    <div
      class="fixed top-4 right-4 z-[90] flex flex-col gap-2.5 max-w-sm w-[calc(100vw-2rem)] pointer-events-none"
      aria-live="polite"
      aria-atomic="true"
    >
      <TransitionGroup name="toast-slide">
        <div
          v-for="item in toasts"
          :key="item.id"
          class="pointer-events-auto glass-modal rounded-2xl px-4 py-3 flex items-start gap-3 border shadow-apple-modal"
          :class="variantCardClasses[item.variant]"
          role="status"
        >
          <span
            class="w-5 h-5 rounded-full flex items-center justify-center shrink-0 mt-0.5 text-xs font-bold"
            :class="variantIconClasses[item.variant]"
            aria-hidden="true"
          >
            {{ variantGlyphs[item.variant] }}
          </span>
          <p class="flex-1 text-xs sm:text-sm font-medium text-apple-gray-800 leading-relaxed whitespace-pre-line break-words">
            {{ item.message }}
          </p>
          <button
            type="button"
            @click="dismissToast(item.id)"
            class="text-apple-gray-400 hover:text-apple-gray-700 p-0.5 rounded-lg hover:bg-black/[0.05] transition-colors shrink-0"
            aria-label="关闭提示"
          >
            <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>
      </TransitionGroup>
    </div>

    <!-- 全局 Apple 毛玻璃确认弹窗 -->
    <Transition name="feedback-modal">
      <div
        v-if="confirm.open"
        class="fixed inset-0 z-[95] flex items-center justify-center p-4 bg-black/30 backdrop-blur-md"
        role="dialog"
        aria-modal="true"
        :aria-label="confirm.title"
        @click.self="resolveConfirm(false)"
      >
        <div class="w-full max-w-md glass-modal rounded-2xl border border-white/85 shadow-apple-modal overflow-hidden">
          <div class="p-5 sm:p-6 space-y-3">
            <div class="flex items-start gap-3">
              <div
                class="w-9 h-9 rounded-xl flex items-center justify-center shrink-0 text-base font-bold"
                :class="confirm.danger ? 'bg-red-500/12 text-apple-red border border-red-500/20' : 'bg-apple-blue/10 text-apple-blue border border-apple-blue/20'"
                aria-hidden="true"
              >
                {{ confirm.danger ? '!' : '?' }}
              </div>
              <div class="min-w-0 flex-1 space-y-1.5">
                <h3 class="text-base font-bold text-apple-gray-900 leading-snug">
                  {{ confirm.title }}
                </h3>
                <p
                  v-if="confirm.message"
                  class="text-xs sm:text-sm text-apple-gray-600 leading-relaxed whitespace-pre-line"
                >
                  {{ confirm.message }}
                </p>
              </div>
            </div>
          </div>

          <div class="px-5 py-3.5 bg-black/[0.02] border-t border-black/[0.06] flex items-center justify-end gap-2.5">
            <button
              type="button"
              @click="resolveConfirm(false)"
              class="apple-btn-secondary apple-btn-sm"
            >
              {{ confirm.cancelText }}
            </button>
            <button
              type="button"
              @click="resolveConfirm(true)"
              class="apple-btn apple-btn-sm inline-flex items-center justify-center font-semibold px-3.5 text-white shadow-apple-sm cursor-pointer"
              :class="confirm.danger ? 'bg-apple-red hover:bg-red-600' : 'bg-apple-blue hover:bg-apple-blue-hover'"
            >
              {{ confirm.confirmText }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'
import { useFeedbackState, type ToastVariant } from '@/composables/useFeedback'

const { toasts, confirm, dismissToast, resolveConfirm } = useFeedbackState()

const variantCardClasses: Record<ToastVariant, string> = {
  success: 'border-emerald-500/25',
  error: 'border-red-500/25',
  warning: 'border-amber-500/30',
  info: 'border-apple-blue/25',
}

const variantIconClasses: Record<ToastVariant, string> = {
  success: 'bg-emerald-500/15 text-emerald-700',
  error: 'bg-red-500/15 text-apple-red',
  warning: 'bg-amber-500/15 text-amber-700',
  info: 'bg-apple-blue/12 text-apple-blue',
}

const variantGlyphs: Record<ToastVariant, string> = {
  success: '✓',
  error: '!',
  warning: '!',
  info: 'i',
}

function handleKeydown(e: KeyboardEvent) {
  if (!confirm.open) return
  if (e.key === 'Escape') {
    e.preventDefault()
    resolveConfirm(false)
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeydown)
})
</script>

<style scoped>
.toast-slide-enter-active,
.toast-slide-leave-active {
  transition: opacity 0.22s cubic-bezier(0.16, 1, 0.3, 1), transform 0.24s cubic-bezier(0.16, 1, 0.3, 1);
}
.toast-slide-enter-from {
  opacity: 0;
  transform: translateX(18px) scale(0.96);
}
.toast-slide-leave-to {
  opacity: 0;
  transform: translateX(18px) scale(0.96);
}

.feedback-modal-enter-active {
  transition: opacity 0.18s cubic-bezier(0.16, 1, 0.3, 1);
}
.feedback-modal-enter-active > div {
  transition: transform 0.24s cubic-bezier(0.34, 1.35, 0.64, 1), opacity 0.18s ease;
}
.feedback-modal-leave-active {
  transition: opacity 0.14s ease;
}
.feedback-modal-leave-active > div {
  transition: transform 0.14s ease, opacity 0.14s ease;
}
.feedback-modal-enter-from,
.feedback-modal-leave-to {
  opacity: 0;
}
.feedback-modal-enter-from > div {
  opacity: 0;
  transform: scale(0.95) translateY(8px);
}
.feedback-modal-leave-to > div {
  opacity: 0;
  transform: scale(0.97);
}
</style>
