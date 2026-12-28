<template>
  <!-- 仅在存在拍照原图或原卷切片时渲染紧凑对照条，无图不占位空白 -->
  <div v-if="currentDisplayImage" class="pt-4 border-t border-border-subtle dark:border-dark-border-subtle space-y-3">
    <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
      <div class="flex items-center gap-2">
        <div
          v-if="customImage && rawImage"
          class="apple-segmented-container apple-segmented-sm"
          role="tablist"
          aria-label="原图来源切换"
        >
          <button
            type="button"
            role="tab"
            :aria-selected="activeTab === 'custom'"
            class="apple-segmented-btn"
            :class="activeTab === 'custom' ? 'apple-segmented-btn-active' : ''"
            @click="activeTab = 'custom'"
          >
            拍照原图
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="activeTab === 'raw'"
            class="apple-segmented-btn"
            :class="activeTab === 'raw' ? 'apple-segmented-btn-active' : ''"
            @click="activeTab = 'raw'"
          >
            题库原卷
          </button>
        </div>
        <span v-else class="font-medium text-ink-secondary dark:text-dark-ink-secondary">
          {{ customImage ? '错题拍照原图' : '题库原卷切片' }}
        </span>

        <span v-if="createdAt" class="text-ink-muted dark:text-dark-ink-muted font-mono tabular-nums hidden sm:inline">
          {{ createdAt }}
        </span>
      </div>

      <div class="flex items-center gap-1.5">
        <button
          type="button"
          class="inline-flex items-center gap-1 h-7 px-2 rounded-md border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
          title="顺时针旋转 90°"
          @click="rotateImage"
        >
          <RotateCw class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>旋转</span>
        </button>

        <button
          type="button"
          class="inline-flex items-center gap-1 h-7 px-2.5 rounded-md border border-border-subtle dark:border-dark-border-subtle text-ink-primary dark:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
          @click="emitOpenLightbox"
        >
          <Maximize2 class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>放大看图</span>
        </button>

        <a
          :href="currentDisplayImage"
          target="_blank"
          rel="noopener noreferrer"
          class="inline-flex items-center justify-center w-7 h-7 rounded-md text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
          title="在新窗口打开原图"
          aria-label="在新窗口打开原图"
        >
          <ExternalLink class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
        </a>
      </div>
    </div>

    <div class="rounded-lg overflow-hidden border border-border-subtle dark:border-dark-border-subtle bg-surface-canvas dark:bg-dark-surface-inset p-2 flex items-center justify-center max-h-[300px]">
      <img
        :src="currentDisplayImage"
        :style="{ transform: `rotate(${rotation}deg)` }"
        class="max-h-[280px] w-full object-contain rounded transition-transform duration-200 cursor-zoom-in select-none"
        alt="错题原图"
        @click="emitOpenLightbox"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { ExternalLink, Maximize2, RotateCw } from 'lucide-vue-next'

const props = defineProps<{
  customImage?: string | null
  rawImage?: string | null
  createdAt?: string
}>()

const emit = defineEmits<{
  'open-lightbox': [url: string, title: string]
}>()

const activeTab = ref<'custom' | 'raw'>(props.customImage ? 'custom' : 'raw')
const rotation = ref(0)

watch(
  () => [props.customImage, props.rawImage],
  () => {
    activeTab.value = props.customImage ? 'custom' : 'raw'
    rotation.value = 0
  }
)

const currentDisplayImage = computed(() => {
  if (activeTab.value === 'raw' && props.rawImage) return props.rawImage
  return props.customImage || props.rawImage || null
})

function rotateImage() {
  rotation.value = (rotation.value + 90) % 360
}

function emitOpenLightbox() {
  if (!currentDisplayImage.value) return
  const title = activeTab.value === 'custom' ? '错题拍照原图' : '题库原卷切片'
  emit('open-lightbox', currentDisplayImage.value, title)
}
</script>
