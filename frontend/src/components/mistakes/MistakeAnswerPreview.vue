<template>
  <div v-if="preview.hasAnswer" class="pt-0.5">
    <button
      type="button"
      class="inline-flex items-center gap-1.5 text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary transition-colors select-none"
      @click.stop="$emit('toggle')"
    >
      <ChevronUp v-if="expanded" class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
      <ChevronDown v-else class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
      <span>{{ expanded ? '收起参考答案' : '预览参考答案与推导' }}</span>
    </button>

    <div
      v-if="expanded"
      class="mt-2.5 p-4 rounded-lg bg-surface-canvas dark:bg-dark-surface-canvas border border-border-subtle dark:border-dark-border-subtle space-y-3 text-sm select-text"
      @click.stop
    >
      <div v-if="preview.answer" class="space-y-1">
        <span class="text-xs font-semibold text-status-mounted-text dark:text-dark-status-mounted-text block">
          {{ preview.answerLabel.replace(/:$/, '') }}
        </span>
        <div class="overflow-x-auto">
          <FormulaRenderer
            :content="preview.answer"
            class="mistake-ans-formula text-ink-primary dark:text-dark-ink-primary leading-relaxed"
            :class="preview.isCombinedCustomAnswer ? 'font-normal' : 'font-medium'"
          />
        </div>
      </div>

      <div
        v-if="preview.analysis"
        :class="preview.answer ? 'pt-2.5 border-t border-border-subtle dark:border-dark-border-subtle' : ''"
        class="space-y-1"
      >
        <span class="text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary block">
          推导突破口与解析
        </span>
        <div class="overflow-x-auto">
          <FormulaRenderer
            :content="preview.analysis"
            class="mistake-ans-formula text-ink-primary dark:text-dark-ink-primary leading-relaxed"
          />
        </div>
      </div>

      <div
        v-if="preview.trapAnalysis"
        :class="(preview.answer || preview.analysis) ? 'pt-2.5 border-t border-border-subtle dark:border-dark-border-subtle' : ''"
        class="space-y-1"
      >
        <span class="text-xs font-semibold text-status-draft-text dark:text-dark-status-draft-text inline-flex items-center gap-1">
          <AlertTriangle class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>命题陷阱与避坑警示</span>
        </span>
        <div class="overflow-x-auto">
          <FormulaRenderer
            :content="preview.trapAnalysis"
            class="mistake-ans-formula text-ink-primary dark:text-dark-ink-primary leading-relaxed"
          />
        </div>
      </div>

      <div
        v-if="preview.answerImage"
        :class="(preview.answer || preview.analysis || preview.trapAnalysis) ? 'pt-2.5 border-t border-border-subtle dark:border-dark-border-subtle' : ''"
        class="space-y-1.5"
      >
        <span class="text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary block">
          参考答案配图
        </span>
        <button
          type="button"
          class="inline-flex items-center gap-2 p-1.5 pr-3 rounded-lg border border-border-subtle dark:border-dark-border-subtle bg-surface-card dark:bg-dark-surface-card hover:border-border-strong dark:hover:border-dark-border-strong text-xs text-ink-secondary dark:text-dark-ink-secondary transition-colors cursor-zoom-in"
          @click="$emit('preview-image', preview.answerImage, '参考答案配图预览')"
        >
          <img
            :src="preview.answerImage"
            class="max-h-24 object-contain rounded"
            alt="参考答案配图"
          />
          <span>放大查看</span>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { AlertTriangle, ChevronDown, ChevronUp } from 'lucide-vue-next'
import type { MistakeAnswerPreview } from '@/utils/mistakeAnswer'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'

defineProps<{
  preview: MistakeAnswerPreview
  expanded: boolean
}>()

defineEmits<{
  (e: 'toggle'): void
  (e: 'preview-image', url: string, title: string): void
}>()
</script>

<style scoped>
.mistake-ans-formula :deep(p) {
  margin-bottom: 0.3rem;
}

.mistake-ans-formula :deep(p:last-child) {
  margin-bottom: 0;
}
</style>
