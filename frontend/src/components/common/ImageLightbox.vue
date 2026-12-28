<template>
  <Teleport to="body">
    <Transition name="lightbox-fade">
      <div
        v-if="lightbox.isOpen.value && lightbox.imageUrl.value"
        class="fixed inset-0 z-[80] bg-dark-surface-sidebar/92 flex flex-col items-center justify-center p-4 sm:p-6 select-none"
        role="dialog"
        aria-modal="true"
        :aria-label="lightbox.title.value || '图片预览'"
        @click.self="lightbox.close()"
        @wheel.prevent="lightbox.handleWheel"
      >
        <!-- 顶部控制栏（暖炭灰平实浮条） -->
        <div
          class="fixed top-4 inset-x-4 z-10 flex items-center justify-between gap-3 max-w-5xl mx-auto pointer-events-none"
        >
          <div class="pointer-events-auto px-3 py-1.5 rounded-lg bg-dark-surface-card text-dark-ink-primary text-xs font-medium truncate max-w-[45vw] border border-dark-border-strong">
            {{ lightbox.title.value }}
          </div>

          <div class="pointer-events-auto flex items-center gap-1 bg-dark-surface-card px-2 py-1 rounded-lg border border-dark-border-strong text-dark-ink-primary text-xs font-medium shadow-overlay-dark">
            <button
              type="button"
              @click="lightbox.zoomOut()"
              class="w-7 h-7 rounded-md hover:bg-dark-surface-inset flex items-center justify-center transition-colors"
              title="缩小 (-)"
              aria-label="缩小"
            >
              <Minus class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
            </button>
            <span class="min-w-[44px] text-center font-mono tabular-nums text-xs text-dark-ink-secondary">
              {{ Math.round(lightbox.zoom.value * 100) }}%
            </span>
            <button
              type="button"
              @click="lightbox.zoomIn()"
              class="w-7 h-7 rounded-md hover:bg-dark-surface-inset flex items-center justify-center transition-colors"
              title="放大 (+)"
              aria-label="放大"
            >
              <Plus class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
            </button>
            <span class="w-px h-4 bg-dark-border-subtle mx-1"></span>
            <button
              type="button"
              @click="lightbox.rotateCW()"
              class="px-2 h-7 rounded-md hover:bg-dark-surface-inset inline-flex items-center gap-1 transition-colors"
              title="顺时针旋转 90°"
            >
              <RotateCw class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
              <span class="hidden sm:inline">旋转</span>
            </button>
            <button
              type="button"
              @click="lightbox.reset()"
              class="px-2 h-7 rounded-md hover:bg-dark-surface-inset inline-flex items-center transition-colors"
              title="重置缩放与角度"
            >
              复位
            </button>
            <a
              :href="lightbox.imageUrl.value"
              target="_blank"
              rel="noopener noreferrer"
              class="px-2 h-7 rounded-md hover:bg-dark-surface-inset inline-flex items-center gap-1 transition-colors"
              title="在新标签页打开原图"
            >
              <span>原图</span>
              <ExternalLink class="w-3 h-3" :stroke-width="1.5" aria-hidden="true" />
            </a>
            <span class="w-px h-4 bg-dark-border-subtle mx-1"></span>
            <button
              type="button"
              @click="lightbox.close()"
              class="w-7 h-7 rounded-md bg-dark-surface-inset hover:bg-dark-border-strong flex items-center justify-center transition-colors"
              title="关闭 (ESC)"
              aria-label="关闭大图预览"
            >
              <X class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
            </button>
          </div>
        </div>

        <!-- 图片画布 -->
        <div
          class="flex items-center justify-center max-w-full max-h-[82vh] overflow-auto p-4"
          @click.self="lightbox.close()"
        >
          <img
            :src="lightbox.imageUrl.value"
            :alt="lightbox.title.value"
            class="max-h-[78vh] max-w-[90vw] object-contain rounded-xl shadow-overlay-dark transition-transform duration-200"
            :class="lightbox.zoom.value > 1.05 ? 'cursor-zoom-out' : 'cursor-zoom-in'"
            :style="{
              transform: `scale(${lightbox.zoom.value}) rotate(${lightbox.rotation.value}deg)`,
            }"
            @click.stop="lightbox.toggleZoom()"
          />
        </div>

        <!-- 底部快捷说明 -->
        <div class="fixed bottom-4 text-xs text-dark-ink-muted pointer-events-none">
          滚轮或 +/- 缩放 · 单击切换 1:1 / 1.75x · ESC 或点击背景关闭
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'
import { ExternalLink, Minus, Plus, RotateCw, X } from 'lucide-vue-next'
import type { ImageLightboxController } from '@/composables/useImageLightbox'

const props = defineProps<{
  lightbox: ImageLightboxController
}>()

function handleKeydown(e: KeyboardEvent) {
  if (!props.lightbox.isOpen.value) return
  if (e.key === 'Escape') {
    e.preventDefault()
    props.lightbox.close()
  } else if (e.key === '+' || e.key === '=') {
    e.preventDefault()
    props.lightbox.zoomIn()
  } else if (e.key === '-' || e.key === '_') {
    e.preventDefault()
    props.lightbox.zoomOut()
  } else if (e.key === '0') {
    e.preventDefault()
    props.lightbox.reset()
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
.lightbox-fade-enter-active,
.lightbox-fade-leave-active {
  transition: opacity 0.2s cubic-bezier(0.16, 1, 0.3, 1);
}
.lightbox-fade-enter-from,
.lightbox-fade-leave-to {
  opacity: 0;
}
</style>
