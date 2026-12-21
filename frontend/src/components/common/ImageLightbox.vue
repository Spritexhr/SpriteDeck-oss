<template>
  <Teleport to="body">
    <Transition name="lightbox-fade">
      <div
        v-if="lightbox.isOpen.value && lightbox.imageUrl.value"
        class="fixed inset-0 z-[80] bg-black/85 backdrop-blur-md flex flex-col items-center justify-center p-4 sm:p-6 select-none"
        role="dialog"
        aria-modal="true"
        :aria-label="lightbox.title.value || '图片预览'"
        @click.self="lightbox.close()"
        @wheel.prevent="lightbox.handleWheel"
      >
        <!-- 顶部悬浮控制栏 -->
        <div
          class="fixed top-4 inset-x-4 z-10 flex items-center justify-between gap-3 max-w-5xl mx-auto pointer-events-none"
        >
          <div class="pointer-events-auto px-3.5 py-1.5 rounded-full bg-white/15 backdrop-blur-md text-white text-xs font-semibold truncate max-w-[45vw] border border-white/15">
            {{ lightbox.title.value }}
          </div>

          <div class="pointer-events-auto flex items-center gap-1.5 bg-black/55 backdrop-blur-md px-2.5 py-1.5 rounded-full border border-white/15 text-white text-xs font-medium">
            <button
              type="button"
              @click="lightbox.zoomOut()"
              class="w-7 h-7 rounded-full hover:bg-white/15 flex items-center justify-center transition-colors spring-press"
              title="缩小 (-)"
            >
              −
            </button>
            <span class="min-w-[44px] text-center font-mono text-[11px] text-white/90">
              {{ Math.round(lightbox.zoom.value * 100) }}%
            </span>
            <button
              type="button"
              @click="lightbox.zoomIn()"
              class="w-7 h-7 rounded-full hover:bg-white/15 flex items-center justify-center transition-colors spring-press"
              title="放大 (+)"
            >
              +
            </button>
            <span class="w-px h-4 bg-white/20 mx-0.5"></span>
            <button
              type="button"
              @click="lightbox.rotateCW()"
              class="px-2 h-7 rounded-full hover:bg-white/15 flex items-center gap-1 transition-colors spring-press"
              title="顺时针旋转 90°"
            >
              ↻ 旋转
            </button>
            <button
              type="button"
              @click="lightbox.reset()"
              class="px-2 h-7 rounded-full hover:bg-white/15 flex items-center transition-colors spring-press"
              title="重置缩放与角度"
            >
              复位
            </button>
            <a
              :href="lightbox.imageUrl.value"
              target="_blank"
              rel="noopener noreferrer"
              class="px-2 h-7 rounded-full hover:bg-white/15 flex items-center transition-colors"
              title="在新标签页打开原图"
            >
              原图 ↗
            </a>
            <span class="w-px h-4 bg-white/20 mx-0.5"></span>
            <button
              type="button"
              @click="lightbox.close()"
              class="w-7 h-7 rounded-full bg-white/15 hover:bg-white/25 flex items-center justify-center transition-colors spring-press"
              title="关闭 (ESC)"
              aria-label="关闭大图预览"
            >
              ✕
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
            class="max-h-[78vh] max-w-[90vw] object-contain rounded-xl shadow-2xl transition-transform duration-200"
            :class="lightbox.zoom.value > 1.05 ? 'cursor-zoom-out' : 'cursor-zoom-in'"
            :style="{
              transform: `scale(${lightbox.zoom.value}) rotate(${lightbox.rotation.value}deg)`,
            }"
            @click.stop="lightbox.toggleZoom()"
          />
        </div>

        <!-- 底部快捷说明 -->
        <div class="fixed bottom-4 text-[11px] text-white/65 font-medium pointer-events-none">
          滚轮或 +/- 缩放 · 单击切换 1:1 / 1.75x · ESC 或点击背景关闭
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'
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
