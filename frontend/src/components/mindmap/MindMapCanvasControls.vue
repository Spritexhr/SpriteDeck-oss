<template>
  <!-- 左下角：操作提示胶囊（桌面端）与窄屏快捷查看错题按钮 -->
  <div class="absolute left-4 bottom-4 flex items-center gap-2 z-20 select-none">
    <button
      v-if="hasActiveNode"
      type="button"
      @click="emit('open-node-drawer')"
      class="md:hidden h-8 px-3 rounded-full bg-apple-blue text-white text-xs font-semibold shadow-apple-md spring-press flex items-center gap-1"
    >
      <span>查看板块错题</span>
    </button>

    <div
      class="hidden sm:flex px-3.5 py-1.5 rounded-full backdrop-blur-md border shadow-apple-sm text-[11px] items-center gap-2 pointer-events-none max-w-max"
      :class="isDark
        ? 'bg-[#1E232C]/85 border-white/10 text-white/75'
        : 'bg-white/88 border-black/[0.06] text-apple-gray-600'"
    >
      <span
        class="w-2 h-2 rounded-full shrink-0"
        :class="hasUnsavedChanges ? 'bg-amber-500' : 'bg-emerald-500'"
      ></span>
      <span class="leading-relaxed">
        <kbd class="font-mono px-1 py-0.5 rounded" :class="kbdClass">Tab</kbd> 子板块 ·
        <kbd class="font-mono px-1 py-0.5 rounded" :class="kbdClass">Enter</kbd> 同级 ·
        <kbd class="font-mono px-1 py-0.5 rounded" :class="kbdClass">双击</kbd> 编辑公式 ·
        <kbd class="font-mono px-1 py-0.5 rounded" :class="kbdClass">⌘S</kbd> 保存
      </span>
    </div>
  </div>

  <!-- 右下角：层级展开 + 缩放与全景自适应控制胶囊 -->
  <div class="absolute right-4 bottom-4 flex items-center gap-2 z-20 select-none">
    <!-- 层级快捷展开胶囊 -->
    <div
      class="hidden sm:flex p-1 rounded-2xl backdrop-blur-apple border shadow-apple-md items-center gap-0.5 text-[11px]"
      :class="capsuleClass"
    >
      <button
        v-for="lv in EXPAND_LEVELS"
        :key="lv.value"
        type="button"
        @click="emit('expand-level', lv.value)"
        class="h-7 px-2 rounded-xl font-semibold transition-colors spring-press"
        :class="btnHoverClass"
        :title="lv.title"
      >
        {{ lv.label }}
      </button>
    </div>

    <!-- 缩放与全景自适应控制胶囊 -->
    <div
      class="p-1 rounded-2xl backdrop-blur-apple border shadow-apple-md flex items-center gap-1"
      :class="capsuleClass"
    >
      <button
        type="button"
        @click="emit('zoom-out')"
        class="w-7 h-7 rounded-xl flex items-center justify-center font-bold text-sm transition-colors spring-press"
        :class="btnHoverClass"
        title="缩小"
      >
        -
      </button>
      <button
        type="button"
        @click="emit('zoom-reset')"
        class="h-7 px-2 rounded-xl font-mono text-xs font-semibold transition-colors spring-press"
        :class="btnHoverClass"
        title="恢复 100% 比例并居中"
      >
        {{ zoomDisplay }}
      </button>
      <button
        type="button"
        @click="emit('zoom-in')"
        class="w-7 h-7 rounded-xl flex items-center justify-center font-bold text-sm transition-colors spring-press"
        :class="btnHoverClass"
        title="放大"
      >
        +
      </button>
      <div class="h-3.5 w-[1px] mx-0.5" :class="isDark ? 'bg-white/15' : 'bg-black/[0.1]'"></div>
      <button
        type="button"
        @click="emit('fit-view')"
        class="h-7 px-2.5 rounded-xl text-xs font-semibold transition-colors spring-press flex items-center gap-1"
        :class="btnHoverClass"
        title="全景自适应"
      >
        <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
          <path stroke-linecap="round" stroke-linejoin="round" d="M3.75 3.75v4.5m0-4.5h4.5m-4.5 0L9 9M3.75 20.25v-4.5m0 4.5h4.5m-4.5 0L9 15M20.25 3.75h-4.5m4.5 0v4.5m0-4.5L15 9m5.25 11.25h-4.5m4.5 0v-4.5m0 4.5L15 15" />
        </svg>
        <span class="hidden sm:inline">全景</span>
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const EXPAND_LEVELS = [
  { label: '1级', value: 1, title: '折叠至第 1 级主分支' },
  { label: '2级', value: 2, title: '展开至第 2 级子板块' },
  { label: '全展', value: 0, title: '展开全部节点' },
]

const props = defineProps<{
  isDark: boolean
  hasActiveNode: boolean
  hasUnsavedChanges: boolean
  zoomDisplay: string
}>()

const emit = defineEmits<{
  'open-node-drawer': []
  'expand-level': [level: number]
  'zoom-out': []
  'zoom-reset': []
  'zoom-in': []
  'fit-view': []
}>()

const kbdClass = computed(() =>
  props.isDark ? 'bg-white/10 text-white/90' : 'bg-black/[0.05]',
)

const capsuleClass = computed(() =>
  props.isDark
    ? 'bg-[#1E232C]/88 border-white/12 text-white/85'
    : 'bg-white/90 border-black/[0.08] text-apple-gray-700',
)

const btnHoverClass = computed(() =>
  props.isDark ? 'hover:bg-white/10 text-white/85' : 'hover:bg-black/[0.06] text-apple-gray-700',
)
</script>
