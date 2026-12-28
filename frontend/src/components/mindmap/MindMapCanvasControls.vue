<template>
  <!-- 左下角：操作提示胶囊（桌面端）与窄屏快捷查看错题按钮 -->
  <div class="absolute left-4 bottom-4 flex items-center gap-2 z-20 select-none">
    <button
      v-if="hasActiveNode"
      type="button"
      @click="emit('open-node-drawer')"
      class="md:hidden h-8 px-3 rounded-lg bg-ink-primary text-surface-canvas dark:bg-dark-ink-primary dark:text-dark-surface-sidebar text-xs font-medium shadow-overlay-light dark:shadow-overlay-dark spring-press flex items-center gap-1"
    >
      <span>查看板块错题</span>
    </button>

    <div
      class="hidden sm:flex px-3 py-1.5 rounded-lg border text-xs items-center gap-2 pointer-events-none max-w-max backdrop-blur-[2px]"
      :class="isDark
        ? 'bg-[#30302E]/92 border-dark-border-strong text-dark-ink-secondary shadow-overlay-dark'
        : 'bg-surface-card/92 border-border-subtle text-ink-secondary shadow-overlay-light'"
    >
      <span
        class="w-1.5 h-1.5 rounded-full shrink-0"
        :class="hasUnsavedChanges
          ? (isDark ? 'bg-accent-dark' : 'bg-accent')
          : (isDark ? 'bg-dark-status-mounted-text' : 'bg-status-mounted-text')"
      ></span>
      <span class="leading-relaxed">
        <kbd class="font-mono px-1 py-0.5 rounded text-[11px]" :class="kbdClass">Tab</kbd> 子板块 ·
        <kbd class="font-mono px-1 py-0.5 rounded text-[11px]" :class="kbdClass">Enter</kbd> 同级 ·
        <kbd class="font-mono px-1 py-0.5 rounded text-[11px]" :class="kbdClass">双击</kbd> 编辑公式 ·
        <kbd class="font-mono px-1 py-0.5 rounded text-[11px]" :class="kbdClass">⌘S</kbd> 保存
      </span>
    </div>
  </div>

  <!-- 右下角：层级展开 + 缩放与全景自适应控制胶囊 -->
  <div class="absolute right-4 bottom-4 flex items-center gap-2 z-20 select-none">
    <!-- 层级快捷展开胶囊 -->
    <div
      class="hidden sm:flex p-1 rounded-lg border items-center gap-0.5 text-xs backdrop-blur-[2px]"
      :class="capsuleClass"
    >
      <button
        v-for="lv in EXPAND_LEVELS"
        :key="lv.value"
        type="button"
        @click="emit('expand-level', lv.value)"
        class="h-7 px-2 rounded-md font-medium transition-colors spring-press"
        :class="btnHoverClass"
        :title="lv.title"
      >
        {{ lv.label }}
      </button>
    </div>

    <!-- 缩放与全景自适应控制胶囊 -->
    <div
      class="p-1 rounded-lg border flex items-center gap-0.5 backdrop-blur-[2px]"
      :class="capsuleClass"
    >
      <button
        type="button"
        @click="emit('zoom-out')"
        class="w-7 h-7 rounded-md flex items-center justify-center transition-colors spring-press"
        :class="btnHoverClass"
        title="缩小"
        aria-label="缩小画布"
      >
        <Minus class="w-3.5 h-3.5" :stroke-width="1.75" aria-hidden="true" />
      </button>
      <button
        type="button"
        @click="emit('zoom-reset')"
        class="h-7 px-2 rounded-md font-mono text-xs font-medium tabular-nums transition-colors spring-press"
        :class="btnHoverClass"
        title="恢复 100% 比例并居中"
      >
        {{ zoomDisplay }}
      </button>
      <button
        type="button"
        @click="emit('zoom-in')"
        class="w-7 h-7 rounded-md flex items-center justify-center transition-colors spring-press"
        :class="btnHoverClass"
        title="放大"
        aria-label="放大画布"
      >
        <Plus class="w-3.5 h-3.5" :stroke-width="1.75" aria-hidden="true" />
      </button>
      <div class="h-3.5 w-[1px] mx-0.5" :class="isDark ? 'bg-dark-border-strong' : 'bg-border-subtle'"></div>
      <button
        type="button"
        @click="emit('fit-view')"
        class="h-7 px-2 rounded-md text-xs font-medium transition-colors spring-press flex items-center gap-1"
        :class="btnHoverClass"
        title="全景自适应"
      >
        <Maximize2 class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
        <span class="hidden sm:inline">全景</span>
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Maximize2, Minus, Plus } from 'lucide-vue-next'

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
  props.isDark
    ? 'bg-dark-surface-inset text-dark-ink-primary border border-dark-border-subtle'
    : 'bg-surface-inset text-ink-primary border border-border-subtle',
)

const capsuleClass = computed(() =>
  props.isDark
    ? 'bg-[#30302E]/92 border-dark-border-strong text-dark-ink-primary shadow-overlay-dark'
    : 'bg-surface-card/92 border-border-subtle text-ink-primary shadow-overlay-light',
)

const btnHoverClass = computed(() =>
  props.isDark
    ? 'hover:bg-dark-surface-inset text-dark-ink-secondary hover:text-dark-ink-primary'
    : 'hover:bg-surface-inset text-ink-secondary hover:text-ink-primary',
)
</script>
