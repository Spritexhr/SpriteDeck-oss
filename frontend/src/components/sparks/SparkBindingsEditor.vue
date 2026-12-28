<template>
  <div class="p-4 rounded-lg bg-surface-inset/60 dark:bg-dark-surface-inset/60 border border-border-subtle dark:border-dark-border-subtle space-y-4">
    <!-- 1. 考点绑定 -->
    <div class="space-y-2">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <span class="text-xs font-medium text-ink-primary dark:text-dark-ink-primary inline-flex items-center gap-1.5">
          <Target class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted" :stroke-width="1.5" />
          <span>关联考点</span>
          <span v-if="knowledgePoints.length" class="font-mono tabular-nums text-status-mounted-text dark:text-dark-status-mounted-text">
            {{ knowledgePoints.length }}
          </span>
        </span>
        <button
          type="button"
          class="text-xs font-medium text-accent dark:text-accent-dark hover:underline inline-flex items-center gap-1 spring-press"
          @click="emit('open-picker', 'kp')"
        >
          <Plus class="w-3 h-3" :stroke-width="1.75" />
          <span>选择考点</span>
        </button>
      </div>

      <div v-if="knowledgePoints.length" class="flex flex-wrap gap-1.5">
        <span
          v-for="kp in knowledgePoints"
          :key="String(kp.id)"
          class="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-xs bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle text-ink-primary dark:text-dark-ink-primary"
        >
          <span>{{ stripLeadingEmoji(kp.name) }}</span>
          <span v-if="kp.chapter_name" class="text-ink-muted dark:text-dark-ink-muted truncate max-w-[120px]">
            · {{ stripLeadingEmoji(kp.chapter_name) }}
          </span>
          <button
            type="button"
            class="ml-0.5 text-ink-muted hover:text-danger-text dark:text-dark-ink-muted dark:hover:text-dark-danger-text"
            :aria-label="`移除考点 ${kp.name}`"
            @click="emit('remove-kp', kp.id)"
          >
            <X class="w-3 h-3" :stroke-width="1.75" />
          </button>
        </span>
      </div>
      <p v-else class="text-xs text-ink-muted dark:text-dark-ink-muted">
        未绑定考点
      </p>
    </div>

    <!-- 2. 错题绑定 -->
    <div class="pt-3 border-t border-border-subtle dark:border-dark-border-subtle space-y-2">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <span class="text-xs font-medium text-ink-primary dark:text-dark-ink-primary inline-flex items-center gap-1.5">
          <Pin class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted" :stroke-width="1.5" />
          <span>关联错题例子</span>
          <span v-if="mistakes.length" class="font-mono tabular-nums text-status-mounted-text dark:text-dark-status-mounted-text">
            {{ mistakes.length }}
          </span>
        </span>
        <button
          type="button"
          class="text-xs font-medium text-accent dark:text-accent-dark hover:underline inline-flex items-center gap-1 spring-press"
          @click="emit('open-picker', 'mistake')"
        >
          <Plus class="w-3 h-3" :stroke-width="1.75" />
          <span>从错题库选择</span>
        </button>
      </div>

      <input
        id="spark-mistake-ids"
        :value="mistakeIdsStr"
        type="text"
        placeholder="也可直接输入错题 ID 快速绑定，如: 12, 19, 34"
        class="apple-input w-full text-xs font-mono"
        @input="emit('update:mistakeIdsStr', ($event.target as HTMLInputElement).value)"
      />

      <div v-if="mistakes.length" class="grid grid-cols-1 sm:grid-cols-2 gap-2">
        <div
          v-for="m in mistakes"
          :key="m.id"
          class="p-2.5 rounded-lg bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle flex items-start gap-2"
        >
          <div class="w-9 h-9 rounded-md bg-surface-inset dark:bg-dark-surface-inset overflow-hidden shrink-0 flex items-center justify-center">
            <img v-if="m.image" :src="m.image" class="w-full h-full object-cover" alt="错题缩略图" />
            <span v-else class="text-[11px] text-ink-muted dark:text-dark-ink-muted font-mono">#{{ m.id }}</span>
          </div>
          <div class="min-w-0 flex-1">
            <div class="flex items-center justify-between gap-1.5">
              <span class="text-xs font-medium text-ink-primary dark:text-dark-ink-primary font-mono">错题 #{{ m.id }}</span>
              <button
                type="button"
                class="text-ink-muted hover:text-danger-text dark:text-dark-ink-muted dark:hover:text-dark-danger-text shrink-0"
                :aria-label="`移除错题 #${m.id}`"
                @click="emit('remove-mistake', m.id)"
              >
                <X class="w-3.5 h-3.5" :stroke-width="1.75" />
              </button>
            </div>
            <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary truncate mt-0.5">{{ m.preview }}</p>
          </div>
        </div>
      </div>
    </div>

    <!-- 3. 试卷题目绑定 -->
    <div class="pt-3 border-t border-border-subtle dark:border-dark-border-subtle space-y-2">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <span class="text-xs font-medium text-ink-primary dark:text-dark-ink-primary inline-flex items-center gap-1.5">
          <FileText class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted" :stroke-width="1.5" />
          <span>关联试卷题目</span>
          <span v-if="questions.length" class="font-mono tabular-nums text-status-mounted-text dark:text-dark-status-mounted-text">
            {{ questions.length }}
          </span>
        </span>
        <button
          type="button"
          class="text-xs font-medium text-accent dark:text-accent-dark hover:underline inline-flex items-center gap-1 spring-press"
          @click="emit('open-picker', 'question')"
        >
          <Plus class="w-3 h-3" :stroke-width="1.75" />
          <span>从试卷挑题</span>
        </button>
      </div>

      <div v-if="questions.length" class="grid grid-cols-1 sm:grid-cols-2 gap-2">
        <div
          v-for="q in questions"
          :key="String(q.id)"
          class="p-2.5 rounded-lg bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle flex items-start gap-2"
        >
          <div class="min-w-0 flex-1">
            <div class="flex items-center justify-between gap-1.5">
              <div class="flex items-center gap-1.5 min-w-0">
                <span class="text-xs font-medium text-ink-primary dark:text-dark-ink-primary truncate">
                  {{ formatQuestionPaperLabel(q) }}
                </span>
                <span
                  v-if="q.is_installed === false"
                  class="text-[10px] px-1.5 py-0.5 rounded bg-surface-inset text-ink-muted dark:bg-dark-surface-inset dark:text-dark-ink-muted shrink-0"
                >
                  已卸载
                </span>
                <span
                  v-else-if="q.is_readonly"
                  class="text-[10px] px-1.5 py-0.5 rounded bg-surface-inset text-ink-secondary dark:bg-dark-surface-inset dark:text-dark-ink-secondary shrink-0"
                >
                  卡带
                </span>
              </div>
              <button
                type="button"
                class="text-ink-muted hover:text-danger-text dark:text-dark-ink-muted dark:hover:text-dark-danger-text shrink-0"
                :aria-label="`移除题目 ${formatQuestionPaperLabel(q)}`"
                @click="emit('remove-question', q.id)"
              >
                <X class="w-3.5 h-3.5" :stroke-width="1.75" />
              </button>
            </div>
            <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary truncate mt-0.5">{{ q.preview }}</p>
          </div>
        </div>
      </div>
      <p v-else class="text-xs text-ink-muted dark:text-dark-ink-muted">
        未绑定试卷题目（支持跨卷多选及已插卡带题目）
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { FileText, Pin, Plus, Target, X } from 'lucide-vue-next'
import type {
  NoteRelatedKnowledgePoint,
  NoteRelatedMistake,
  NoteRelatedQuestion,
} from '@/types'
import { formatQuestionPaperLabel } from '@/utils/sparkBindings'
import { stripLeadingEmoji } from '@/utils/choiceCheck'

defineProps<{
  knowledgePoints: NoteRelatedKnowledgePoint[]
  mistakes: NoteRelatedMistake[]
  questions: NoteRelatedQuestion[]
  mistakeIdsStr: string
}>()

const emit = defineEmits<{
  (e: 'open-picker', mode: 'kp' | 'mistake' | 'question'): void
  (e: 'update:mistakeIdsStr', value: string): void
  (e: 'remove-kp', id: number | string): void
  (e: 'remove-mistake', id: number): void
  (e: 'remove-question', id: number | string): void
}>()
</script>
