<template>
  <Teleport to="body">
    <!-- 全局右上角轻反馈 Toast 堆叠 -->
    <div
      class="fixed top-4 right-4 z-[90] flex flex-col gap-2.5 max-w-sm w-[calc(100vw-2rem)] pointer-events-none"
      aria-live="polite"
      aria-atomic="true"
    >
      <TransitionGroup name="toast-slide">
        <div
          v-for="item in toasts"
          :key="item.id"
          class="pointer-events-auto bg-surface-card dark:bg-dark-surface-card rounded-xl px-4 py-3 flex items-start gap-3 border shadow-overlay-light dark:shadow-overlay-dark"
          :class="variantCardClasses[item.variant]"
          role="status"
        >
          <span
            class="w-5 h-5 rounded-full flex items-center justify-center shrink-0 mt-0.5 text-xs font-semibold"
            :class="variantIconClasses[item.variant]"
            aria-hidden="true"
          >
            {{ variantGlyphs[item.variant] }}
          </span>
          <p class="flex-1 min-w-0 text-xs sm:text-sm font-normal text-ink-primary dark:text-dark-ink-primary leading-relaxed whitespace-pre-line break-words [overflow-wrap:anywhere]">
            {{ item.message }}
          </p>
          <button
            type="button"
            @click="dismissToast(item.id)"
            class="text-ink-muted dark:text-dark-ink-muted hover:text-ink-primary dark:hover:text-dark-ink-primary p-0.5 rounded-md hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors shrink-0"
            aria-label="关闭提示"
          >
            <X class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
          </button>
        </div>
      </TransitionGroup>
    </div>

    <!-- 全局暖纸确认弹窗 -->
    <Transition name="feedback-modal">
      <div
        v-if="confirm.open"
        class="fixed inset-0 z-[95] flex items-center justify-center p-4 bg-ink-primary/25 dark:bg-black/50 backdrop-blur-[2px]"
        role="dialog"
        aria-modal="true"
        :aria-label="confirm.title"
        @click.self="resolveConfirm(false)"
      >
        <div class="w-full max-w-md bg-surface-card dark:bg-dark-surface-card rounded-xl border border-border-strong dark:border-dark-border-strong shadow-overlay-light dark:shadow-overlay-dark overflow-hidden">
          <div class="p-5 sm:p-6 space-y-2.5">
            <h3 class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary leading-snug">
              {{ confirm.title }}
            </h3>
            <p
              v-if="confirm.message"
              class="text-sm text-ink-secondary dark:text-dark-ink-secondary leading-relaxed whitespace-pre-line"
            >
              {{ confirm.message }}
            </p>
          </div>

          <div class="px-5 py-3.5 bg-surface-canvas dark:bg-dark-surface-sidebar border-t border-border-subtle dark:border-dark-border-subtle flex items-center justify-end gap-2.5">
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
              class="min-h-[30px] inline-flex items-center justify-center font-medium px-3.5 rounded-lg text-xs transition-colors cursor-pointer"
              :class="
                confirm.danger
                  ? 'bg-danger-text hover:opacity-90 text-white'
                  : 'bg-ink-primary hover:bg-btn-primary-hover text-surface-canvas dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover dark:text-dark-surface-sidebar'
              "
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
import { X } from 'lucide-vue-next'
import { useFeedbackState, type ToastVariant } from '@/composables/useFeedback'

const { toasts, confirm, dismissToast, resolveConfirm } = useFeedbackState()

const variantCardClasses: Record<ToastVariant, string> = {
  success: 'border-status-mounted-border dark:border-dark-status-mounted-border',
  error: 'border-danger-text/30 dark:border-dark-danger-text/35',
  warning: 'border-status-draft-border dark:border-dark-status-draft-border',
  info: 'border-border-strong dark:border-dark-border-strong',
}

const variantIconClasses: Record<ToastVariant, string> = {
  success: 'bg-status-mounted-bg text-status-mounted-text dark:bg-dark-status-mounted-bg dark:text-dark-status-mounted-text',
  error: 'bg-danger-bg text-danger-text dark:bg-dark-danger-bg dark:text-dark-danger-text',
  warning: 'bg-status-draft-bg text-status-draft-text dark:bg-dark-status-draft-bg dark:text-dark-status-draft-text',
  info: 'bg-accent-subtle text-accent dark:bg-accent-dark-subtle dark:text-accent-dark',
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
  transition: opacity 0.2s cubic-bezier(0.16, 1, 0.3, 1), transform 0.22s cubic-bezier(0.16, 1, 0.3, 1);
}
.toast-slide-enter-from {
  opacity: 0;
  transform: translateX(14px) scale(0.98);
}
.toast-slide-leave-to {
  opacity: 0;
  transform: translateX(14px) scale(0.98);
}

.feedback-modal-enter-active {
  transition: opacity 0.16s ease;
}
.feedback-modal-enter-active > div {
  transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.16s ease;
}
.feedback-modal-leave-active {
  transition: opacity 0.12s ease;
}
.feedback-modal-leave-active > div {
  transition: transform 0.12s ease, opacity 0.12s ease;
}
.feedback-modal-enter-from,
.feedback-modal-leave-to {
  opacity: 0;
}
.feedback-modal-enter-from > div {
  opacity: 0;
  transform: scale(0.97) translateY(6px);
}
.feedback-modal-leave-to > div {
  opacity: 0;
  transform: scale(0.98);
}
</style>
