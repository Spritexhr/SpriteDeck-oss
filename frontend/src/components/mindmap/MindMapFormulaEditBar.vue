<template>
  <transition name="formula-bar">
    <div
      v-if="visible"
      @mousedown.prevent
      class="absolute top-3 left-1/2 -translate-x-1/2 z-30 w-[min(92vw,720px)] rounded-xl border overflow-hidden select-none backdrop-blur-[2px]"
      :class="isDark
        ? 'bg-[#30302E]/96 border-dark-border-strong text-dark-ink-primary shadow-overlay-dark'
        : 'bg-surface-card/96 border-border-strong text-ink-primary shadow-overlay-light'"
    >
      <!-- 顶部状态条 + 实时渲染预览 -->
      <div
        class="px-3.5 py-2.5 border-b flex items-start gap-3"
        :class="isDark ? 'border-dark-border-subtle bg-dark-surface-sidebar/70' : 'border-border-subtle bg-surface-canvas/85'"
      >
        <div class="flex items-center gap-1.5 shrink-0 pt-0.5">
          <span class="w-1.5 h-1.5 rounded-full" :class="isDark ? 'bg-accent-dark' : 'bg-accent'"></span>
          <span
            class="text-xs font-medium"
            :class="isDark ? 'text-dark-ink-secondary' : 'text-ink-secondary'"
          >
            LaTeX 预览
          </span>
        </div>

        <div class="flex-1 min-w-0 max-h-28 overflow-y-auto pr-1">
          <div
            v-if="!rawText.trim()"
            class="text-xs italic"
            :class="isDark ? 'text-dark-ink-muted' : 'text-ink-muted'"
          >
            输入节点文字，使用 $...$ 插入行内公式、$$...$$ 插入块公式，或点下方快捷符号
          </div>
          <div
            v-else-if="previewResult.hasRichContent"
            class="formula-bar-preview text-sm leading-relaxed"
            :class="isDark ? 'text-dark-ink-primary is-dark-preview' : 'text-ink-primary'"
            v-html="previewResult.html"
          ></div>
          <div
            v-else
            class="text-sm leading-relaxed break-words"
            :class="isDark ? 'text-dark-ink-primary' : 'text-ink-primary'"
          >
            {{ rawText }}
          </div>
        </div>

        <span
          class="hidden sm:inline-flex items-center gap-1 text-[11px] shrink-0 pt-0.5 font-mono"
          :class="isDark ? 'text-dark-ink-muted' : 'text-ink-muted'"
        >
          <kbd
            class="px-1 py-0.5 rounded border"
            :class="isDark ? 'border-dark-border-strong bg-dark-surface-card' : 'border-border-subtle bg-surface-card'"
          >Enter</kbd>
          <span>完成</span>
        </span>
      </div>

      <!-- 快捷考研数学与化工公式芯片栏 -->
      <div class="px-3 py-2 flex items-center gap-1.5 overflow-x-auto no-scrollbar">
        <span
          class="text-xs font-medium shrink-0 mr-0.5"
          :class="isDark ? 'text-dark-ink-muted' : 'text-ink-muted'"
        >
          插入
        </span>
        <button
          v-for="item in FORMULA_SNIPPETS"
          :key="item.label"
          type="button"
          @mousedown.prevent="emit('insert', item.snippet)"
          class="h-6 px-2 rounded-md text-xs font-medium shrink-0 transition-colors spring-press flex items-center gap-1 border"
          :class="isDark
            ? 'bg-dark-surface-inset hover:bg-dark-border-strong/60 border-dark-border-subtle text-dark-ink-primary'
            : 'bg-surface-inset/70 hover:bg-surface-inset hover:border-border-strong border-border-subtle text-ink-primary'"
          :title="`${item.title}：${item.snippet}`"
        >
          <span class="font-mono text-[11px] opacity-80">{{ item.symbol }}</span>
          <span>{{ item.label }}</span>
        </button>
      </div>
    </div>
  </transition>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { formatFormulaText } from '@/utils/mindmapFormat'

const props = defineProps<{
  visible: boolean
  rawText: string
  isDark: boolean
}>()

const emit = defineEmits<{
  insert: [snippet: string]
}>()

const FORMULA_SNIPPETS = [
  { label: '分式', symbol: 'a/b', snippet: '$\\frac{}{}$', title: '插入行内分式' },
  { label: '积分', symbol: '∫', snippet: '$\\int_{}^{} \\, \\d x$', title: '插入定积分' },
  { label: '极限', symbol: 'lim', snippet: '$\\lim_{x \\to 0}$', title: '插入极限' },
  { label: '求和', symbol: '∑', snippet: '$\\sum_{n=1}^{\\infty}$', title: '插入级数求和' },
  { label: '偏导', symbol: '∂', snippet: '$\\frac{\\partial }{\\partial x}$', title: '插入偏导数' },
  { label: '根号', symbol: '√', snippet: '$\\sqrt{}$', title: '插入根号' },
  { label: '推导', symbol: '⇒', snippet: '$\\implies$', title: '插入因果推导箭头' },
  { label: '增减', symbol: '↑↓', snippet: '$\\uparrow$', title: '插入参数增大箭头' },
  { label: '压降', symbol: 'ΔP', snippet: '$\\Delta P$', title: '插入化工压降符号' },
  { label: '化学式', symbol: 'H₂O', snippet: '$\\ce{}$', title: '插入 mhchem 化学式/方程式' },
  { label: '加粗', symbol: 'B', snippet: '****', title: '插入重点加粗标记' },
]

const previewResult = computed(() => formatFormulaText(props.rawText))
</script>

<style scoped>
.formula-bar-enter-active,
.formula-bar-leave-active {
  transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.16s ease;
}
.formula-bar-enter-from,
.formula-bar-leave-to {
  opacity: 0;
  transform: translate(-50%, -10px) scale(0.98);
}

.formula-bar-preview :deep(.smm-katex-node) {
  line-height: 1.6;
  color: inherit;
}
.formula-bar-preview :deep(.katex) {
  font-size: 1.05em;
  color: inherit;
}
.formula-bar-preview :deep(.katex-inline-wrap) {
  display: inline;
  vertical-align: baseline;
  margin: 0 2px;
}
.formula-bar-preview :deep(.katex-display-wrap) {
  display: block;
  margin: 6px 0;
  padding: 5px 10px;
  border-radius: 8px;
  background: rgba(20, 20, 19, 0.04);
  border: 1px solid rgba(20, 20, 19, 0.08);
  text-align: center;
}
.formula-bar-preview.is-dark-preview :deep(.katex-display-wrap) {
  background: rgba(255, 255, 255, 0.06);
  border-color: rgba(255, 255, 255, 0.12);
}
.formula-bar-preview :deep(.katex-display-wrap .katex-display) {
  margin: 0 !important;
}
.formula-bar-preview :deep(.smm-inline-bold) {
  font-weight: 600;
}
</style>
