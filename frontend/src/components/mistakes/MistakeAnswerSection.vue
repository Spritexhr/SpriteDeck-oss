<template>
  <div class="space-y-4">
    <!-- 正确答案与解析（默认折叠防剧透） -->
    <section class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl overflow-hidden">
      <div class="px-5 py-3.5 flex items-center justify-between gap-3 border-b border-border-subtle dark:border-dark-border-subtle">
        <h2 class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary">参考答案与推导解析</h2>

        <button
          type="button"
          class="inline-flex items-center gap-1.5 h-8 px-3 rounded-md border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary transition-colors"
          @click="toggle"
        >
          <EyeOff v-if="isOpen" class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <Eye v-else class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>{{ isOpen ? '隐藏答案' : '展开答案' }}</span>
        </button>
      </div>

      <div
        v-if="!isOpen"
        class="px-5 py-5 flex flex-wrap items-center justify-between gap-3 text-xs text-ink-secondary dark:text-dark-ink-secondary"
      >
        <span>已默认折叠，建议独立完成作答后再展开核对。</span>
        <button
          type="button"
          class="inline-flex items-center h-8 px-3 rounded-md border border-border-subtle dark:border-dark-border-subtle hover:bg-surface-inset dark:hover:bg-dark-surface-inset font-medium text-ink-primary dark:text-dark-ink-primary transition-colors"
          @click="setOpen(true)"
        >
          展开核对答案
        </button>
      </div>

      <div v-else class="p-5 space-y-4 text-sm">
        <div v-if="mistake.question?.answer" class="space-y-1.5">
          <h3 class="text-xs font-semibold text-status-mounted-text dark:text-dark-status-mounted-text">
            标准答案
          </h3>
          <div class="p-3.5 rounded-lg bg-status-mounted-bg dark:bg-dark-status-mounted-bg border border-status-mounted-border dark:border-dark-status-mounted-border overflow-x-auto">
            <FormulaRenderer :content="mistake.question.answer" class="mistake-detail-formula text-ink-primary dark:text-dark-ink-primary font-medium" />
          </div>
        </div>

        <div
          class="space-y-1.5 overflow-x-auto"
          :class="mistake.question?.answer ? 'pt-3 border-t border-border-subtle dark:border-dark-border-subtle' : ''"
        >
          <h3 class="text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">推导解析</h3>
          <FormulaRenderer
            :content="mistake.custom_answer || mistake.question?.analysis || '暂无详细推导解析'"
            class="mistake-detail-formula text-ink-primary dark:text-dark-ink-primary leading-relaxed"
          />
        </div>

        <div
          v-if="mistake.question?.answer_image"
          class="pt-3 border-t border-border-subtle dark:border-dark-border-subtle"
        >
          <button
            type="button"
            class="inline-flex items-center gap-3 p-2 pr-4 rounded-lg border border-border-subtle dark:border-dark-border-subtle bg-surface-canvas dark:bg-dark-surface-inset hover:border-border-strong dark:hover:border-dark-border-strong text-xs text-ink-secondary dark:text-dark-ink-secondary transition-colors cursor-zoom-in"
            @click="$emit('preview-image', mistake.question.answer_image, '参考答案配图')"
          >
            <img
              :src="mistake.question.answer_image"
              alt="参考答案配图"
              class="max-h-36 object-contain rounded bg-surface-card dark:bg-dark-surface-card p-1"
            />
            <span>点击放大答案配图</span>
          </button>
        </div>

        <div
          v-if="mistake.question?.trap_analysis"
          class="pt-3 border-t border-border-subtle dark:border-dark-border-subtle space-y-1.5"
        >
          <h3 class="text-xs font-semibold text-status-draft-text dark:text-dark-status-draft-text inline-flex items-center gap-1.5">
            <AlertTriangle class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
            <span>命题陷阱与考场警示</span>
          </h3>
          <div class="p-3.5 rounded-lg bg-status-draft-bg dark:bg-dark-status-draft-bg border border-status-draft-border dark:border-dark-status-draft-border overflow-x-auto">
            <FormulaRenderer :content="mistake.question.trap_analysis" class="mistake-detail-formula text-ink-primary dark:text-dark-ink-primary leading-relaxed" />
          </div>
        </div>
      </div>
    </section>

    <!-- 关联题库原题直达条 -->
    <div
      v-if="mistake.question"
      class="px-4 py-3 rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle flex flex-wrap items-center justify-between gap-2 text-xs"
    >
      <div class="flex items-center gap-2 text-ink-secondary dark:text-dark-ink-secondary">
        <span>关联题库原题</span>
        <span class="font-mono tabular-nums font-semibold text-ink-primary dark:text-dark-ink-primary">
          #{{ mistake.question.id }}
        </span>
        <span v-if="paperLabel(mistake.question)" class="font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">
          {{ paperLabel(mistake.question) }}
        </span>
      </div>
      <router-link
        :to="`/questions/${mistake.question.id}`"
        class="inline-flex items-center gap-1 font-medium text-ink-primary dark:text-dark-ink-primary hover:underline"
      >
        <span>查看原卷题解</span>
        <ArrowRight class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
      </router-link>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { AlertTriangle, ArrowRight, Eye, EyeOff } from 'lucide-vue-next'
import type { MistakeRecord } from '@/types'
import { paperLabel } from '@/utils/paper'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'

const props = defineProps<{
  mistake: MistakeRecord
  modelValue?: boolean
}>()

const emit = defineEmits<{
  'preview-image': [url: string, title: string]
  'update:modelValue': [val: boolean]
}>()

const localOpen = ref(false)
const isControlled = computed(() => typeof props.modelValue === 'boolean')
const isOpen = computed(() => (isControlled.value ? Boolean(props.modelValue) : localOpen.value))

function setOpen(next: boolean) {
  localOpen.value = next
  emit('update:modelValue', next)
}

function toggle() {
  setOpen(!isOpen.value)
}

watch(
  () => props.mistake.id,
  () => {
    setOpen(false)
  }
)
</script>

<style scoped>
.mistake-detail-formula :deep(p) {
  margin-bottom: 0.45rem;
}

.mistake-detail-formula :deep(p:last-child) {
  margin-bottom: 0;
}
</style>
