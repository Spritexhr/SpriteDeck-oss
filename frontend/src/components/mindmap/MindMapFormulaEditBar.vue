<template>
  <transition name="formula-bar">
    <div
      v-if="visible"
      @mousedown.prevent
      class="absolute top-3 left-1/2 -translate-x-1/2 z-30 w-[min(92vw,720px)] rounded-2xl border backdrop-blur-apple-deep shadow-apple-modal overflow-hidden select-none"
      :class="isDark
        ? 'bg-[#1E232C]/92 border-white/12 text-white'
        : 'bg-white/94 border-black/[0.08] text-apple-gray-900'"
    >
      <!-- 顶部状态条 + 实时渲染预览 -->
      <div
        class="px-3.5 py-2.5 border-b flex items-start gap-3"
        :class="isDark ? 'border-white/10 bg-white/[0.03]' : 'border-black/[0.06] bg-apple-gray-50/75'"
      >
        <div class="flex items-center gap-1.5 shrink-0 pt-0.5">
          <span class="w-1.5 h-1.5 rounded-full bg-apple-blue"></span>
          <span
            class="text-[11px] font-bold tracking-wide"
            :class="isDark ? 'text-white/70' : 'text-apple-gray-500'"
          >
            LaTeX 实时预览
          </span>
        </div>

        <div class="flex-1 min-w-0 max-h-28 overflow-y-auto pr-1">
          <div
            v-if="!rawText.trim()"
            class="text-xs italic"
            :class="isDark ? 'text-white/40' : 'text-apple-gray-400'"
          >
            输入节点文字，使用 $...$ 插入行内公式、$$...$$ 插入块公式，或点下方快捷符号
          </div>
          <div
            v-else-if="previewResult.hasRichContent"
            class="formula-bar-preview text-sm leading-relaxed"
            :class="isDark ? 'text-white' : 'text-apple-gray-900'"
            v-html="previewResult.html"
          ></div>
          <div
            v-else
            class="text-sm leading-relaxed break-words"
            :class="isDark ? 'text-white/90' : 'text-apple-gray-800'"
          >
            {{ rawText }}
          </div>
        </div>

        <span
          class="hidden sm:inline-flex items-center gap-1 text-[10px] shrink-0 pt-0.5 font-mono"
          :class="isDark ? 'text-white/45' : 'text-apple-gray-400'"
        >
          <kbd class="px-1 py-0.5 rounded border" :class="isDark ? 'border-white/15 bg-white/5' : 'border-black/10 bg-white'">Enter</kbd>
          <span>完成</span>
        </span>
      </div>

      <!-- 快捷考研数学与化工公式芯片栏 -->
      <div class="px-3 py-2 flex items-center gap-1.5 overflow-x-auto no-scrollbar">
        <span
          class="text-[10px] font-semibold shrink-0 mr-0.5"
          :class="isDark ? 'text-white/45' : 'text-apple-gray-400'"
        >
          插入公式
        </span>
        <button
          v-for="item in FORMULA_SNIPPETS"
          :key="item.label"
          type="button"
          @mousedown.prevent="emit('insert', item.snippet)"
          class="h-6 px-2 rounded-lg text-[11px] font-medium shrink-0 transition-all spring-press flex items-center gap-1 border"
          :class="isDark
            ? 'bg-white/[0.06] hover:bg-white/[0.13] border-white/10 text-white/90'
            : 'bg-black/[0.03] hover:bg-apple-blue/10 hover:text-apple-blue hover:border-apple-blue/25 border-black/[0.06] text-apple-gray-700'"
          :title="`${item.title}：${item.snippet}`"
        >
          <span class="font-mono text-[10px] opacity-85">{{ item.symbol }}</span>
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
  transition: transform 0.22s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.18s ease;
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
  background: rgba(15, 23, 42, 0.04);
  border: 1px solid rgba(15, 23, 42, 0.07);
  text-align: center;
}
.formula-bar-preview :deep(.katex-display-wrap .katex-display) {
  margin: 0 !important;
}
.formula-bar-preview :deep(.smm-inline-bold) {
  font-weight: 700;
}
</style>
