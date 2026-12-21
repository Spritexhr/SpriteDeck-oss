<template>
  <Teleport to="body">
    <Transition name="app-modal">
      <div
        v-if="modelValue"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/30 backdrop-blur-md"
        role="dialog"
        aria-modal="true"
        :aria-label="title || '对话框'"
        @click.self="handleBackdropClick"
      >
        <div
          class="w-full glass-modal rounded-2xl border border-white/85 shadow-apple-modal overflow-hidden flex flex-col max-h-[88vh]"
          :class="maxWidthClasses[maxWidth]"
        >
          <!-- 头部 -->
          <div
            v-if="title || $slots.header"
            class="px-5 py-4 border-b border-black/[0.06] bg-white/65 flex items-start justify-between gap-3 shrink-0"
          >
            <div class="min-w-0 flex-1">
              <slot name="header">
                <h3 class="text-base font-bold text-apple-gray-900 leading-snug">
                  {{ title }}
                </h3>
                <p v-if="subtitle" class="text-xs text-apple-gray-500 mt-0.5">
                  {{ subtitle }}
                </p>
              </slot>
            </div>
            <button
              v-if="closable"
              type="button"
              @click="close"
              class="w-7 h-7 rounded-lg flex items-center justify-center text-apple-gray-500 hover:text-apple-gray-900 hover:bg-black/[0.05] transition-colors shrink-0 spring-press"
              title="关闭 (ESC)"
              aria-label="关闭弹窗"
            >
              <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>

          <!-- 内容区 -->
          <div class="flex-1 overflow-y-auto" :class="bodyPadding ? 'p-5' : ''">
            <slot />
          </div>

          <!-- 底部操作栏 -->
          <div
            v-if="$slots.footer"
            class="px-5 py-3.5 border-t border-black/[0.06] bg-black/[0.02] flex items-center justify-end gap-2.5 shrink-0"
          >
            <slot name="footer" />
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'

export type ModalMaxWidth = 'sm' | 'md' | 'lg' | 'xl' | '2xl'

const props = withDefaults(
  defineProps<{
    modelValue: boolean
    title?: string
    subtitle?: string
    maxWidth?: ModalMaxWidth
    closable?: boolean
    closeOnBackdrop?: boolean
    bodyPadding?: boolean
  }>(),
  {
    title: '',
    subtitle: '',
    maxWidth: 'md',
    closable: true,
    closeOnBackdrop: true,
    bodyPadding: true,
  }
)

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  close: []
}>()

const maxWidthClasses: Record<ModalMaxWidth, string> = {
  sm: 'max-w-sm',
  md: 'max-w-md',
  lg: 'max-w-lg',
  xl: 'max-w-xl',
  '2xl': 'max-w-2xl',
}

function close() {
  emit('update:modelValue', false)
  emit('close')
}

function handleBackdropClick() {
  if (props.closeOnBackdrop && props.closable) {
    close()
  }
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && props.modelValue && props.closable) {
    e.preventDefault()
    close()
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
.app-modal-enter-active {
  transition: opacity 0.2s cubic-bezier(0.16, 1, 0.3, 1);
}
.app-modal-enter-active > div {
  transition: transform 0.26s cubic-bezier(0.34, 1.35, 0.64, 1), opacity 0.2s ease;
}
.app-modal-leave-active {
  transition: opacity 0.15s ease;
}
.app-modal-leave-active > div {
  transition: transform 0.15s ease, opacity 0.15s ease;
}
.app-modal-enter-from,
.app-modal-leave-to {
  opacity: 0;
}
.app-modal-enter-from > div {
  opacity: 0;
  transform: scale(0.95) translateY(10px);
}
.app-modal-leave-to > div {
  opacity: 0;
  transform: scale(0.97);
}
</style>
