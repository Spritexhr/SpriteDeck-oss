<template>
  <div class="space-y-2.5 select-text" @click.stop>
    <div :class="compact ? 'grid grid-cols-1 sm:grid-cols-2 gap-2' : 'space-y-2'">
      <button
        v-for="(val, key) in options"
        :key="key"
        type="button"
        :aria-pressed="isKeySelected(String(key))"
        class="w-full text-left flex items-start gap-2.5 p-2.5 sm:p-3 rounded-lg border transition-colors min-w-0"
        :class="optionCardClass(String(key))"
        @click.stop="onSelectOption(String(key))"
      >
        <span
          class="w-6 h-6 rounded-md font-semibold flex items-center justify-center shrink-0 text-xs font-mono border transition-colors"
          :class="optionKeyClass(String(key))"
        >
          {{ String(key).toUpperCase() }}
        </span>

        <div class="min-w-0 flex-1 overflow-x-auto overflow-y-hidden py-1 text-sm leading-relaxed">
          <FormulaRenderer :content="val" class="choice-formula-content break-words" />
        </div>

        <!-- 判题反馈徽标 -->
        <span
          v-if="optionBadge(String(key))"
          class="inline-flex items-center gap-1 text-xs font-medium shrink-0 self-center whitespace-nowrap"
          :class="optionBadge(String(key))!.textClass"
        >
          <Check
            v-if="optionBadge(String(key))!.icon === 'check'"
            class="w-3.5 h-3.5 shrink-0"
            :stroke-width="2"
            aria-hidden="true"
          />
          <X
            v-else-if="optionBadge(String(key))!.icon === 'x'"
            class="w-3.5 h-3.5 shrink-0"
            :stroke-width="2"
            aria-hidden="true"
          />
          <span>{{ optionBadge(String(key))!.label }}</span>
        </span>
      </button>
    </div>

    <!-- 多选待核对工具条 -->
    <div
      v-if="isMulti && selectedKeys.length > 0 && !submitted"
      class="flex flex-wrap items-center justify-between gap-2 text-xs pt-0.5"
    >
      <span class="text-ink-secondary dark:text-dark-ink-secondary font-mono tabular-nums">
        已选 {{ sortedSelectedLabel }}
      </span>
      <div class="flex items-center gap-2">
        <button
          type="button"
          class="inline-flex items-center gap-1 h-7 px-2.5 rounded-md border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card text-ink-primary dark:text-dark-ink-primary font-medium hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
          @click.stop="submitMulti"
        >
          核对答案
        </button>
        <button
          type="button"
          class="inline-flex items-center gap-1 h-7 px-2 rounded-md text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
          @click.stop="resetSelection"
        >
          <RotateCcw class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>重置</span>
        </button>
      </div>
    </div>

    <!-- 单行判定结果与重置重做 -->
    <div
      v-else-if="submitted && evaluation.status !== 'idle'"
      class="flex flex-wrap items-center justify-between gap-2 text-xs pt-0.5"
      role="status"
    >
      <span
        class="inline-flex items-center gap-1.5 font-medium"
        :class="feedbackTextClass"
      >
        <Check
          v-if="evaluation.status === 'correct'"
          class="w-3.5 h-3.5 shrink-0"
          :stroke-width="2"
          aria-hidden="true"
        />
        <X
          v-else-if="evaluation.status === 'wrong'"
          class="w-3.5 h-3.5 shrink-0"
          :stroke-width="2"
          aria-hidden="true"
        />
        <span>{{ feedbackMessage }}</span>
      </span>

      <button
        type="button"
        class="inline-flex items-center gap-1 h-7 px-2 rounded-md text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
        @click.stop="resetSelection"
      >
        <RotateCcw class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
        <span>重置重做</span>
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Check, RotateCcw, X } from 'lucide-vue-next'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import {
  evaluateChoiceSelection,
  extractChoiceAnswerLetters,
  isMultiChoiceQuestion,
} from '@/utils/choiceCheck'

const props = withDefaults(
  defineProps<{
    options: Record<string, string>
    questionType?: string | null
    answer?: string | null
    customAnswer?: string | null
    answerRevealed?: boolean
    compact?: boolean
  }>(),
  {
    questionType: null,
    answer: null,
    customAnswer: null,
    answerRevealed: false,
    compact: false,
  }
)

const selectedKeys = ref<string[]>([])
const submitted = ref(false)

// 题目切换（选项集合变化）时重置本地临时作答状态
watch(
  () => `${Object.keys(props.options || {}).join(',')}|${props.answer || ''}|${Object.values(props.options || {})[0] || ''}`,
  () => {
    selectedKeys.value = []
    submitted.value = false
  }
)

const correctLetters = computed(() =>
  extractChoiceAnswerLetters(props.answer, props.customAnswer)
)

const isMulti = computed(() =>
  isMultiChoiceQuestion(props.questionType, correctLetters.value)
)

const evaluation = computed(() =>
  evaluateChoiceSelection(selectedKeys.value, correctLetters.value)
)

const sortedSelectedLabel = computed(() =>
  selectedKeys.value.slice().sort().join('、')
)

function normalizeKey(key: string): string {
  return key.trim().toUpperCase()
}

function isKeySelected(key: string): boolean {
  return selectedKeys.value.includes(normalizeKey(key))
}

function onSelectOption(rawKey: string) {
  const key = normalizeKey(rawKey)
  if (!isMulti.value) {
    selectedKeys.value = [key]
    submitted.value = true
    return
  }

  // 多选模式：若已提交后再点，开启新一轮修改
  if (submitted.value) {
    submitted.value = false
  }
  if (selectedKeys.value.includes(key)) {
    selectedKeys.value = selectedKeys.value.filter(item => item !== key)
  } else {
    selectedKeys.value = [...selectedKeys.value, key]
  }
}

function submitMulti() {
  if (selectedKeys.value.length === 0) return
  submitted.value = true
}

function resetSelection() {
  selectedKeys.value = []
  submitted.value = false
}

function isCorrectOption(rawKey: string): boolean {
  return evaluation.value.correctSet.has(normalizeKey(rawKey))
}

function showGradedCorrect(rawKey: string): boolean {
  const key = normalizeKey(rawKey)
  if (props.answerRevealed && evaluation.value.correctSet.has(key)) return true
  if (submitted.value && evaluation.value.status !== 'ungraded' && evaluation.value.correctSet.has(key)) {
    return true
  }
  return false
}

function showGradedWrong(rawKey: string): boolean {
  const key = normalizeKey(rawKey)
  return (
    submitted.value &&
    evaluation.value.status === 'wrong' &&
    evaluation.value.selectedSet.has(key) &&
    !evaluation.value.correctSet.has(key)
  )
}

function optionCardClass(rawKey: string): string {
  if (showGradedCorrect(rawKey)) {
    return 'bg-status-mounted-bg dark:bg-dark-status-mounted-bg border-status-mounted-border dark:border-dark-status-mounted-border text-ink-primary dark:text-dark-ink-primary'
  }
  if (showGradedWrong(rawKey)) {
    return 'bg-danger-bg dark:bg-dark-danger-bg border-danger-text/40 dark:border-dark-danger-text/40 text-ink-primary dark:text-dark-ink-primary'
  }
  if (isKeySelected(rawKey)) {
    return 'bg-accent-subtle dark:bg-accent-dark-subtle border-accent/50 dark:border-accent-dark/60 text-ink-primary dark:text-dark-ink-primary'
  }
  return 'bg-surface-canvas/80 dark:bg-dark-surface-canvas/60 border-border-subtle dark:border-dark-border-subtle text-ink-primary dark:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset hover:border-border-strong dark:hover:border-dark-border-strong'
}

function optionKeyClass(rawKey: string): string {
  if (showGradedCorrect(rawKey)) {
    return 'bg-status-mounted-text dark:bg-dark-status-mounted-text text-white dark:text-dark-surface-sidebar border-transparent'
  }
  if (showGradedWrong(rawKey)) {
    return 'bg-danger-text dark:bg-dark-danger-text text-white dark:text-dark-surface-sidebar border-transparent'
  }
  if (isKeySelected(rawKey)) {
    return 'bg-accent dark:bg-accent-dark text-white dark:text-dark-surface-sidebar border-transparent'
  }
  return 'bg-surface-card dark:bg-dark-surface-card border-border-strong dark:border-dark-border-strong text-ink-primary dark:text-dark-ink-primary'
}

function optionBadge(rawKey: string): { icon: 'check' | 'x' | 'none'; label: string; textClass: string } | null {
  if (showGradedCorrect(rawKey)) {
    const selectedThis = isKeySelected(rawKey)
    return {
      icon: 'check',
      label: selectedThis ? '正确' : '正确答案',
      textClass: 'text-status-mounted-text dark:text-dark-status-mounted-text',
    }
  }
  if (showGradedWrong(rawKey)) {
    return {
      icon: 'x',
      label: '已选有误',
      textClass: 'text-danger-text dark:text-dark-danger-text',
    }
  }
  if (submitted.value && evaluation.value.status === 'ungraded' && isKeySelected(rawKey)) {
    return {
      icon: 'none',
      label: '已标记',
      textClass: 'text-accent dark:text-accent-dark',
    }
  }
  if (props.answerRevealed && isCorrectOption(rawKey)) {
    return {
      icon: 'check',
      label: '正确',
      textClass: 'text-status-mounted-text dark:text-dark-status-mounted-text',
    }
  }
  return null
}

const feedbackMessage = computed(() => {
  if (evaluation.value.status === 'correct') return '回答正确'
  if (evaluation.value.status === 'wrong') {
    return `回答有误，正确答案：${correctLetters.value.join('、')}`
  }
  if (evaluation.value.status === 'ungraded') {
    return '暂未录入标准答案，仅作临时标记'
  }
  return ''
})

const feedbackTextClass = computed(() => {
  if (evaluation.value.status === 'correct') {
    return 'text-status-mounted-text dark:text-dark-status-mounted-text'
  }
  if (evaluation.value.status === 'wrong') {
    return 'text-danger-text dark:text-dark-danger-text'
  }
  return 'text-ink-secondary dark:text-dark-ink-secondary'
})
</script>

<style scoped>
.choice-formula-content :deep(p) {
  margin-bottom: 0;
}

.choice-formula-content :deep(.katex-display) {
  margin: 0.2rem 0 !important;
  text-align: left;
  overflow-x: auto;
}
</style>
