<template>
  <GlassCard padding="sm" class="space-y-3.5">
    <div class="flex items-center justify-between border-b border-black/[0.05] pb-2.5">
      <!-- 原图 Tab 切换 (如果既有拍摄原图，又有题库扫描件) -->
      <div class="flex items-center gap-1.5">
        <span class="w-2 h-2 rounded-full bg-apple-blue"></span>
        <div v-if="customImage && rawImage" class="apple-segmented-container p-0.5 text-xs">
          <button
            type="button"
            @click="activeTab = 'custom'"
            class="apple-segmented-btn text-xs py-1 px-2.5"
            :class="activeTab === 'custom' ? 'apple-segmented-btn-active' : ''"
          >
            📸 拍照原图
          </button>
          <button
            type="button"
            @click="activeTab = 'raw'"
            class="apple-segmented-btn text-xs py-1 px-2.5"
            :class="activeTab === 'raw' ? 'apple-segmented-btn-active' : ''"
          >
            📑 题库原卷
          </button>
        </div>
        <span v-else class="text-xs font-bold text-apple-gray-900 tracking-tight flex items-center gap-1.5">
          <span>{{ customImage ? '📸 错题实拍原卷 / 解题手迹' : '📑 题库原卷扫描切片' }}</span>
        </span>
      </div>

      <!-- 操作按钮组 -->
      <div v-if="currentDisplayImage" class="flex items-center gap-1.5">
        <button
          type="button"
          @click="rotateImage"
          class="px-2 py-1 rounded-lg bg-black/[0.04] hover:bg-black/[0.08] text-apple-gray-700 text-xs font-medium spring-press transition-colors flex items-center gap-1"
          title="顺时针旋转90°"
        >
          <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
          </svg>
          <span class="hidden sm:inline">旋转</span>
        </button>

        <button
          type="button"
          @click="emitOpenLightbox"
          class="px-2.5 py-1 rounded-lg bg-apple-blue/10 hover:bg-apple-blue/15 text-apple-blue text-xs font-semibold spring-press transition-colors flex items-center gap-1"
          title="全屏放大查看手写笔迹细节"
        >
          <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0zM10 7v6m3-3H7" />
          </svg>
          <span>放大看图</span>
        </button>

        <a
          :href="currentDisplayImage"
          target="_blank"
          rel="noopener noreferrer"
          class="p-1 rounded-lg hover:bg-black/[0.05] text-apple-gray-400 hover:text-apple-gray-700 transition-colors"
          title="在新窗口打开完整原图"
        >
          <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
          </svg>
        </a>
      </div>
    </div>

    <!-- 原图展示画板 -->
    <div
      v-if="currentDisplayImage"
      class="relative group rounded-xl overflow-hidden border border-black/[0.08] bg-black/[0.02] flex items-center justify-center min-h-[220px] max-h-[460px] shadow-inner"
    >
      <img
        :src="currentDisplayImage"
        :style="{ transform: `rotate(${rotation}deg)` }"
        class="max-h-[440px] w-full object-contain rounded-lg transition-transform duration-300 cursor-zoom-in select-none"
        alt="错题拍照原图"
        @click="emitOpenLightbox"
      />
      <div
        @click="emitOpenLightbox"
        class="absolute bottom-2.5 inset-x-auto px-3 py-1 rounded-full bg-black/60 backdrop-blur-md text-white text-xs font-medium opacity-0 group-hover:opacity-100 transition-opacity flex items-center gap-1.5 shadow-apple-md cursor-pointer select-none"
      >
        <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
          <path stroke-linecap="round" stroke-linejoin="round" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
        </svg>
        <span>点击进入全屏高清放大视窗</span>
      </div>
    </div>

    <!-- 暂无图片占位 -->
    <div v-else class="p-10 text-center bg-black/[0.02] border border-dashed border-black/[0.08] rounded-xl space-y-2">
      <div class="w-10 h-10 rounded-full bg-black/[0.04] text-apple-gray-400 flex items-center justify-center mx-auto">
        <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.5">
          <path stroke-linecap="round" stroke-linejoin="round" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
        </svg>
      </div>
      <p class="text-xs font-medium text-apple-gray-600">此题目为直接文字录入，暂无拍照原图</p>
      <p class="text-[11px] text-apple-gray-400">若有新拍摄的原图可重新录入或补充关联</p>
    </div>

    <!-- 图片元信息 -->
    <div v-if="currentDisplayImage" class="flex items-center justify-between text-[11px] text-apple-gray-500 px-1 pt-1">
      <span class="flex items-center gap-1 font-mono">
        <span>录入时间:</span>
        <span class="text-apple-gray-700 font-semibold">{{ createdAt }}</span>
      </span>
      <span class="flex items-center gap-1 text-apple-blue font-medium">
        <span>✍️ 包含做题演算笔迹与试卷排版</span>
      </span>
    </div>
  </GlassCard>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import GlassCard from '@/components/common/GlassCard.vue'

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
  const title = activeTab.value === 'custom' ? '📸 错题拍照原图' : '📑 题库原卷高清切片'
  emit('open-lightbox', currentDisplayImage.value, title)
}
</script>
