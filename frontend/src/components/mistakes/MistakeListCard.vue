<template>
  <article
    :id="'mistake-card-' + item.id"
    class="rounded-xl border px-5 py-5 sm:px-6 space-y-3.5 transition-colors"
    :class="
      highlighted
        ? 'bg-accent-subtle/45 dark:bg-accent-dark-subtle/40 border-accent/60 dark:border-accent-dark/60'
        : 'bg-surface-card dark:bg-dark-surface-card border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong'
    "
  >
    <!-- 顶行：题号 + 学科 + 错因 + 单圆点掌握度 + 轻量幽灵操作 -->
    <div class="flex flex-wrap items-center justify-between gap-2.5">
      <div class="flex flex-wrap items-center gap-2 min-w-0 text-xs">
        <button
          type="button"
          class="font-mono tabular-nums text-xs font-semibold text-ink-primary dark:text-dark-ink-primary hover:underline shrink-0"
          @click="$emit('navigate-detail', item.id)"
        >
          {{ item.question?.question_number ? `[${item.question.question_number}]` : `#${item.id}` }}
        </button>

        <span class="text-ink-secondary dark:text-dark-ink-secondary truncate max-w-[160px]">
          {{ subjectOrSourceLabel }}
        </span>

        <span
          v-if="item.error_reason_type_display"
          class="px-2 py-0.5 rounded-md bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary whitespace-nowrap"
        >
          {{ stripLeadingEmoji(item.error_reason_type_display) }}
        </span>

        <!-- 单一状态点 + 已去 Emoji 的掌握度文本（修复 • 🔴 双红点） -->
        <span
          class="inline-flex items-center gap-1.5 whitespace-nowrap shrink-0"
          :class="
            item.is_resolved
              ? 'text-status-mounted-text dark:text-dark-status-mounted-text'
              : 'text-ink-muted dark:text-dark-ink-muted'
          "
        >
          <span
            class="w-1.5 h-1.5 rounded-full shrink-0"
            :class="masteryDotClass"
            aria-hidden="true"
          ></span>
          <span>{{ cleanMasteryLabel }}</span>
        </span>
      </div>

      <div class="flex items-center gap-1 shrink-0">
        <button
          type="button"
          class="w-7 h-7 inline-flex items-center justify-center rounded-md transition-colors"
          :class="
            item.is_starred
              ? 'text-status-draft-text dark:text-dark-status-draft-text bg-status-draft-bg dark:bg-dark-status-draft-bg'
              : 'text-ink-muted dark:text-dark-ink-muted hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset'
          "
          :title="item.is_starred ? '取消星标' : '设为重点星标'"
          :aria-label="item.is_starred ? '取消星标' : '设为重点星标'"
          :aria-pressed="item.is_starred"
          @click="$emit('toggle-star', item)"
        >
          <Star class="w-3.5 h-3.5" :class="item.is_starred ? 'fill-current' : ''" :stroke-width="1.5" aria-hidden="true" />
        </button>

        <button
          type="button"
          class="inline-flex items-center gap-1 h-7 px-2.5 rounded-md text-xs font-medium transition-colors whitespace-nowrap"
          :class="
            item.is_resolved
              ? 'bg-status-mounted-bg dark:bg-dark-status-mounted-bg text-status-mounted-text dark:text-dark-status-mounted-text'
              : 'text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset'
          "
          @click="$emit('toggle-resolve', item)"
        >
          <CheckCircle2 v-if="item.is_resolved" class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>{{ item.is_resolved ? '已攻克' : '标记攻克' }}</span>
        </button>

        <button
          type="button"
          class="inline-flex items-center gap-1 h-7 px-2.5 rounded-md text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors whitespace-nowrap"
          @click="$emit('navigate-detail', item.id)"
        >
          <span>详情</span>
          <ArrowRight class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
        </button>
      </div>
    </div>

    <!-- 题干、可自测选项与原图缩略 -->
    <div class="flex flex-col sm:flex-row items-start gap-4">
      <div class="min-w-0 flex-1 space-y-3">
        <div
          class="min-w-0 overflow-x-auto overflow-y-hidden py-0.5 cursor-pointer"
          title="点击查看错题详情与复盘记录"
          @click="$emit('navigate-detail', item.id)"
        >
          <FormulaRenderer
            :content="item.question ? item.question.content : item.custom_content"
            class="mistake-formula-content text-[15px] text-ink-primary dark:text-dark-ink-primary leading-[1.75]"
          />
        </div>

        <!-- 选择题即时自测 -->
        <ChoiceOptionsList
          v-if="item.question?.options && Object.keys(item.question.options).length > 0"
          :options="item.question.options"
          :question-type="item.question.question_type"
          :answer="item.question.answer"
          :custom-answer="item.custom_answer"
          :answer-revealed="answerExpanded"
          compact
        />
      </div>

      <!-- 紧凑拍照原图缩略 -->
      <button
        v-if="item.custom_image"
        type="button"
        class="shrink-0 w-16 h-16 rounded-lg overflow-hidden border border-border-subtle dark:border-dark-border-subtle bg-surface-canvas dark:bg-dark-surface-canvas p-1 hover:border-border-strong dark:hover:border-dark-border-strong transition-colors cursor-zoom-in"
        title="点击放大查看错题拍照原图"
        @click.stop="$emit('preview-image', item.custom_image, '错题拍照原图预览')"
      >
        <img
          :src="item.custom_image"
          class="w-full h-full object-cover rounded"
          alt="错题拍照原图"
        />
      </button>
    </div>

    <!-- 折叠参考答案预览（已去掉上方多余横向分割线） -->
    <MistakeAnswerPreview
      :preview="answerPreview"
      :expanded="answerExpanded"
      @toggle="$emit('toggle-answer', item.id)"
      @preview-image="(url, title) => $emit('preview-image', url, title)"
    />
  </article>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { ArrowRight, CheckCircle2, Star } from 'lucide-vue-next'
import type { MistakeRecord } from '@/types'
import type { MistakeAnswerPreview as MistakeAnswerPreviewData } from '@/utils/mistakeAnswer'
import { stripLeadingEmoji } from '@/utils/choiceCheck'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import ChoiceOptionsList from '@/components/questions/ChoiceOptionsList.vue'
import MistakeAnswerPreview from '@/components/mistakes/MistakeAnswerPreview.vue'

const props = defineProps<{
  item: MistakeRecord
  highlighted: boolean
  answerPreview: MistakeAnswerPreviewData
  answerExpanded: boolean
}>()

defineEmits<{
  'toggle-star': [item: MistakeRecord]
  'toggle-resolve': [item: MistakeRecord]
  'navigate-detail': [id: number]
  'preview-image': [url?: string | null, title?: string]
  'toggle-answer': [id: number]
}>()

const subjectOrSourceLabel = computed(() =>
  stripLeadingEmoji(
    props.item.subject?.name ||
      props.item.question?.subject?.name ||
      props.item.source?.name ||
      props.item.source_category ||
      '未分类'
  )
)

const cleanMasteryLabel = computed(() =>
  stripLeadingEmoji(props.item.mastery_level_display)
)

const masteryDotClass = computed(() => {
  if (props.item.is_resolved || props.item.mastery_level === 3) {
    return 'bg-status-mounted-text dark:bg-dark-status-mounted-text'
  }
  if (props.item.mastery_level === 0) {
    return 'bg-danger-text dark:bg-dark-danger-text'
  }
  return 'bg-status-draft-text dark:bg-dark-status-draft-text'
})
</script>

<style scoped>
.mistake-formula-content :deep(p) {
  margin-bottom: 0.35rem;
}

.mistake-formula-content :deep(p:last-child) {
  margin-bottom: 0;
}

.mistake-formula-content :deep(.katex-display-wrapper) {
  overflow-x: auto;
  max-width: 100%;
}
</style>
