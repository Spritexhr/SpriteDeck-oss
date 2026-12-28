<template>
  <article
    :id="'question-card-' + targetRefId"
    class="rounded-xl border px-5 py-5 sm:px-6 space-y-3.5 transition-colors"
    :class="
      highlighted
        ? 'bg-accent-subtle/45 dark:bg-accent-dark-subtle/40 border-accent/60 dark:border-accent-dark/60'
        : 'bg-surface-card dark:bg-dark-surface-card border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong'
    "
  >
    <!-- 顶部极简元信息行：题号 + 最多 3 个核心元信息 + 右侧轻量操作 -->
    <div class="flex flex-wrap items-center justify-between gap-2.5">
      <div class="flex flex-wrap items-center gap-2 min-w-0 text-xs">
        <button
          type="button"
          class="font-mono tabular-nums text-sm font-semibold text-ink-primary dark:text-dark-ink-primary hover:underline shrink-0"
          title="查看题目详情与解析"
          @click="emit('navigate-detail', targetRefId)"
        >
          {{ question.question_number || `#${question.id}` }}
        </button>

        <!-- 元信息 1：来源/学科 -->
        <span class="px-2 py-0.5 rounded-md bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary max-w-[160px] truncate">
          {{ sourceOrSubjectLabel }}
        </span>

        <!-- 元信息 2：卷次（跨卷模式）或题型（整卷模式） -->
        <span
          v-if="secondaryMetaLabel"
          class="text-ink-secondary dark:text-dark-ink-secondary font-mono tabular-nums truncate max-w-[180px]"
        >
          {{ secondaryMetaLabel }}
        </span>

        <!-- 元信息 3：答案状态点 -->
        <span
          class="inline-flex items-center gap-1.5 shrink-0"
          :class="
            hasAnswer
              ? 'text-status-mounted-text dark:text-dark-status-mounted-text'
              : 'text-ink-muted dark:text-dark-ink-muted'
          "
        >
          <span
            class="w-1.5 h-1.5 rounded-full shrink-0"
            :class="
              hasAnswer
                ? 'bg-status-mounted-text dark:bg-dark-status-mounted-text'
                : 'bg-border-strong dark:bg-dark-border-strong'
            "
            aria-hidden="true"
          ></span>
          <span>{{ hasAnswer ? '已录答案' : '待录答案' }}</span>
        </span>
      </div>

      <div class="flex items-center gap-2 shrink-0">
        <button
          v-if="hasAnswer"
          type="button"
          class="inline-flex items-center gap-1 h-7 px-2.5 rounded-md text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
          @click="emit('toggle-answer', String(targetRefId))"
        >
          <ChevronUp v-if="answerExpanded" class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <ChevronDown v-else class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>{{ answerExpanded ? '收起答案' : '预览答案' }}</span>
        </button>

        <button
          type="button"
          class="inline-flex items-center gap-1 h-7 px-2.5 rounded-md text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
          @click="emit('navigate-detail', targetRefId)"
        >
          <span>详情</span>
          <ArrowRight class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
        </button>
      </div>
    </div>

    <!-- 题干与可选原卷缩略图（悬浮不变蓝） -->
    <div class="flex flex-col sm:flex-row items-start gap-4">
      <div class="min-w-0 flex-1 space-y-3">
        <div
          class="min-w-0 overflow-x-auto cursor-pointer"
          title="点击查看详情与解析"
          @click="emit('navigate-detail', targetRefId)"
        >
          <FormulaRenderer
            :content="question.content"
            class="question-formula-content text-[15px] text-ink-primary dark:text-dark-ink-primary leading-[1.75]"
          />
        </div>

        <!-- 题干示意图 / 流程图 -->
        <button
          v-if="question.image"
          type="button"
          class="inline-flex items-center gap-2 p-1.5 pr-3 rounded-lg border border-border-subtle dark:border-dark-border-subtle bg-surface-canvas dark:bg-dark-surface-inset hover:border-border-strong dark:hover:border-dark-border-strong text-xs text-ink-secondary dark:text-dark-ink-secondary transition-colors"
          @click.stop="emit('preview-image', question.image, `${question.question_number || `#${question.id}`} 题干示意图`)"
        >
          <img
            :src="question.image"
            class="w-12 h-10 object-cover rounded bg-surface-card dark:bg-dark-surface-card"
            alt="题干示意图"
          />
          <span>查看示意图</span>
        </button>

        <!-- 可即时自测的选择题选项 -->
        <ChoiceOptionsList
          v-if="question.options && Object.keys(question.options).length > 0"
          :options="question.options"
          :question-type="question.question_type"
          :answer="question.answer"
          :answer-revealed="answerExpanded"
          compact
        />

        <!-- 解答/计算大题小问拆解 -->
        <div
          v-if="question.question_type !== 'CLOZE' && question.sub_questions && question.sub_questions.length > 0"
          class="space-y-1.5"
          @click.stop
        >
          <div
            v-for="(sub, idx) in question.sub_questions"
            :key="idx"
            class="flex items-start gap-2.5 p-2.5 rounded-lg bg-surface-inset/50 dark:bg-dark-surface-inset/50 border border-border-subtle dark:border-dark-border-subtle text-sm text-ink-primary dark:text-dark-ink-primary leading-relaxed"
          >
            <span class="px-1.5 py-0.5 rounded bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle font-mono text-xs font-medium shrink-0">
              {{ formatSubQuestionNum(sub, idx) }}
            </span>
            <div class="min-w-0 flex-1 overflow-x-auto">
              <FormulaRenderer :content="formatSubQuestionContent(sub)" class="question-formula-content break-words" />
            </div>
            <span
              v-if="typeof sub === 'object' && sub !== null && (sub as any).score"
              class="text-xs font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted shrink-0 self-center"
            >
              {{ (sub as any).score }} 分
            </span>
          </div>
        </div>
      </div>

      <!-- 紧凑原卷切片缩略图 -->
      <button
        v-if="question.raw_image"
        type="button"
        class="shrink-0 w-20 h-20 rounded-lg overflow-hidden border border-border-subtle dark:border-dark-border-subtle bg-surface-card dark:bg-dark-surface-card p-1 hover:border-border-strong dark:hover:border-dark-border-strong transition-colors cursor-zoom-in"
        title="放大查看原卷扫描切片"
        @click.stop="emit('preview-image', question.raw_image, `${question.question_number || `#${question.id}`} 原卷扫描切片`)"
      >
        <img
          :src="question.raw_image"
          class="w-full h-full object-contain rounded"
          alt="原卷扫描切片"
        />
      </button>
    </div>

    <!-- 展开的参考答案与解析 -->
    <div
      v-if="hasAnswer && answerExpanded"
      class="pt-3 mt-1 border-t border-border-subtle dark:border-dark-border-subtle space-y-2.5 text-sm"
      @click.stop
    >
      <div v-if="question.answer && question.answer.trim()" class="space-y-1">
        <span class="text-xs font-semibold text-status-mounted-text dark:text-dark-status-mounted-text block">
          参考答案
        </span>
        <div class="overflow-x-auto">
          <FormulaRenderer :content="question.answer" class="question-formula-content text-ink-primary dark:text-dark-ink-primary font-medium" />
        </div>
      </div>

      <div
        v-if="question.analysis"
        class="space-y-1"
        :class="question.answer && question.answer.trim() ? 'pt-2 border-t border-border-subtle dark:border-dark-border-subtle' : ''"
      >
        <span class="text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary block">
          解析思路
        </span>
        <div class="overflow-x-auto">
          <FormulaRenderer :content="question.analysis" class="question-formula-content text-ink-primary dark:text-dark-ink-primary" />
        </div>
      </div>

      <button
        v-if="question.answer_image"
        type="button"
        class="inline-flex items-center gap-2 p-1.5 pr-3 rounded-lg border border-border-subtle dark:border-dark-border-subtle bg-surface-canvas dark:bg-dark-surface-inset text-xs text-ink-secondary dark:text-dark-ink-secondary hover:border-border-strong dark:hover:border-dark-border-strong transition-colors"
        @click="emit('preview-image', question.answer_image, `${question.question_number || `#${question.id}`} 参考答案配图`)"
      >
        <img
          :src="question.answer_image"
          class="w-12 h-10 object-cover rounded bg-surface-card dark:bg-dark-surface-card"
          alt="参考答案配图"
        />
        <span>查看答案配图</span>
      </button>
    </div>
  </article>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { ArrowRight, ChevronDown, ChevronUp } from 'lucide-vue-next'
import type { Question } from '@/types'
import { paperLabel } from '@/utils/paper'
import { stripLeadingEmoji } from '@/utils/choiceCheck'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import ChoiceOptionsList from '@/components/questions/ChoiceOptionsList.vue'

const props = defineProps<{
  question: Question
  highlighted: boolean
  answerExpanded: boolean
  inPaperMode?: boolean
}>()

const emit = defineEmits<{
  'navigate-detail': [refId: string | number]
  'toggle-answer': [refId: string]
  'preview-image': [url: string, title: string]
}>()

const targetRefId = computed<string | number>(() => (props.question as any).ref_id || props.question.id)
const sourceMeta = computed<any>(() => (props.question as any).source_meta || null)

const hasAnswer = computed(() =>
  Boolean(
    props.question.has_answer ||
      (props.question.answer && props.question.answer.trim()) ||
      props.question.answer_image
  )
)

const sourceOrSubjectLabel = computed(() => {
  if (sourceMeta.value?.kind === 'cartridge' || (props.question as any).is_readonly) {
    return stripLeadingEmoji(sourceMeta.value?.cartridge_title || '卡带只读')
  }
  return stripLeadingEmoji(props.question.subject?.name || '个人')
})

const secondaryMetaLabel = computed(() => {
  if (props.inPaperMode) {
    return stripLeadingEmoji(props.question.question_type_display || '')
  }
  return paperLabel(props.question) || stripLeadingEmoji(props.question.question_type_display || '')
})

function formatSubQuestionNum(sub: any, idx: number): string {
  if (typeof sub === 'object' && sub !== null) {
    const rawNum = (sub.num || sub.number || '').trim()
    if (rawNum) {
      return rawNum.replace(/（/g, '(').replace(/）/g, ')')
    }
  }
  return `(${idx + 1})`
}

function formatSubQuestionContent(sub: any): string {
  let text = ''
  if (typeof sub === 'object' && sub !== null) {
    text = (sub.content || sub.stem || '').trim()
  } else {
    text = String(sub || '').trim()
  }
  return text.replace(/^(\([1-9一二三四五ⅠⅡⅢⅣⅤ]\)|（[1-9一二三四五ⅠⅡⅢⅣⅤ]）|[1-9]\.|[1-9]、)\s*/, '')
}
</script>

<style scoped>
.question-formula-content :deep(p) {
  margin-bottom: 0.35rem;
}

.question-formula-content :deep(p:last-child) {
  margin-bottom: 0;
}

.question-formula-content :deep(.katex-display-wrapper) {
  overflow-x: auto;
  max-width: 100%;
}
</style>
