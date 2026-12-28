<template>
  <div class="pt-5 border-t border-border-subtle dark:border-dark-border-subtle space-y-5">
    <div class="flex items-center justify-between gap-2">
      <h3 class="text-sm font-medium text-ink-primary dark:text-dark-ink-primary flex items-center gap-1.5">
        <Link2 class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted" :stroke-width="1.5" />
        <span>关联知识与例题</span>
        <span
          v-if="totalCount > 0"
          class="text-xs text-ink-muted dark:text-dark-ink-muted font-mono tabular-nums"
        >
          {{ totalCount }}
        </span>
      </h3>
      <button
        v-if="!readonly"
        type="button"
        class="text-xs text-accent dark:text-accent-dark hover:underline font-medium spring-press"
        @click="emit('edit')"
      >
        + 管理绑定
      </button>
    </div>

    <!-- 关联考点 -->
    <div v-if="knowledgePoints.length" class="space-y-2">
      <div class="text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary flex items-center gap-1.5">
        <Target class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted" :stroke-width="1.5" />
        <span>关联考点</span>
        <span class="font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">{{ knowledgePoints.length }}</span>
      </div>
      <div class="flex flex-wrap gap-2">
        <router-link
          v-for="kp in knowledgePoints"
          :key="String(kp.id)"
          :to="getBindingDetailRoute('kp', kp) || '/knowledge-tree'"
          class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium bg-surface-inset dark:bg-dark-surface-inset text-ink-primary dark:text-dark-ink-primary border border-border-subtle dark:border-dark-border-subtle hover:border-accent/50 dark:hover:border-accent-dark/50 hover:text-accent dark:hover:text-accent-dark transition-colors"
        >
          <span>{{ stripLeadingEmoji(kp.name) }}</span>
          <span v-if="kp.chapter_name" class="text-ink-muted dark:text-dark-ink-muted font-normal truncate max-w-[140px]">
            · {{ stripLeadingEmoji(kp.chapter_name) }}
          </span>
        </router-link>
      </div>
    </div>

    <!-- 关联错题 -->
    <div v-if="!readonly && mistakes.length" class="space-y-2">
      <div class="text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary flex items-center gap-1.5">
        <Pin class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted" :stroke-width="1.5" />
        <span>实战错题例证</span>
        <span class="font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">{{ mistakes.length }}</span>
      </div>
      <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div
          v-for="m in mistakes"
          :key="m.id"
          class="p-3.5 rounded-lg bg-surface-canvas/80 dark:bg-dark-surface-canvas/70 border border-border-subtle dark:border-dark-border-subtle space-y-2 flex flex-col justify-between hover:border-border-strong dark:hover:border-dark-border-strong transition-colors"
        >
          <div class="space-y-1.5">
            <div class="flex items-center justify-between gap-2">
              <span class="text-xs font-medium text-ink-primary dark:text-dark-ink-primary font-mono">错题 #{{ m.id }}</span>
              <span
                v-if="m.error_reason_type_display"
                class="text-xs px-2 py-0.5 rounded-md bg-status-draft-bg text-status-draft-text dark:bg-dark-status-draft-bg dark:text-dark-status-draft-text"
              >
                {{ stripLeadingEmoji(m.error_reason_type_display) }}
              </span>
            </div>
            <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary line-clamp-3 leading-relaxed">{{ m.preview }}</p>
            <div v-if="m.image" class="pt-1">
              <img
                :src="m.image"
                class="h-20 rounded-md object-contain bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle"
                alt="错题缩略图"
              />
            </div>
          </div>
          <div class="flex items-center justify-between pt-2 border-t border-border-subtle dark:border-dark-border-subtle text-xs text-ink-muted dark:text-dark-ink-muted">
            <span class="truncate max-w-[140px]">{{ stripLeadingEmoji(m.source_name || '') }}</span>
            <router-link
              :to="getBindingDetailRoute('mistake', m) || '/mistakes'"
              class="text-accent dark:text-accent-dark hover:underline font-medium inline-flex items-center gap-0.5 shrink-0"
            >
              <span>复盘错题</span>
              <ArrowRight class="w-3 h-3" :stroke-width="1.5" />
            </router-link>
          </div>
        </div>
      </div>
    </div>

    <!-- 关联试卷题目 -->
    <div v-if="!readonly && questions.length" class="space-y-2">
      <div class="text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary flex items-center gap-1.5">
        <FileText class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted" :stroke-width="1.5" />
        <span>关联试卷题目</span>
        <span class="font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">{{ questions.length }}</span>
      </div>
      <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div
          v-for="q in questions"
          :key="String(q.id)"
          class="p-3.5 rounded-lg bg-surface-canvas/80 dark:bg-dark-surface-canvas/70 border border-border-subtle dark:border-dark-border-subtle space-y-2 flex flex-col justify-between hover:border-border-strong dark:hover:border-dark-border-strong transition-colors"
        >
          <div class="space-y-1.5">
            <div class="flex items-center justify-between gap-2">
              <span class="text-xs font-medium text-ink-primary dark:text-dark-ink-primary truncate">
                {{ formatQuestionPaperLabel(q) }}
              </span>
              <span
                v-if="q.is_installed === false"
                class="text-[11px] px-1.5 py-0.5 rounded bg-surface-inset text-ink-muted dark:bg-dark-surface-inset dark:text-dark-ink-muted shrink-0"
              >
                卡带已卸载
              </span>
              <span
                v-else-if="q.is_readonly"
                class="text-[11px] px-1.5 py-0.5 rounded bg-surface-inset text-ink-secondary dark:bg-dark-surface-inset dark:text-dark-ink-secondary shrink-0"
              >
                卡带
              </span>
              <span
                v-else-if="q.question_type_display"
                class="text-[11px] px-1.5 py-0.5 rounded bg-surface-inset text-ink-secondary dark:bg-dark-surface-inset dark:text-dark-ink-secondary shrink-0 truncate max-w-[90px]"
              >
                {{ q.question_type_display }}
              </span>
            </div>
            <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary line-clamp-3 leading-relaxed">{{ q.preview }}</p>
            <div v-if="q.image" class="pt-1">
              <img
                :src="q.image"
                class="h-20 rounded-md object-contain bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle"
                alt="题目缩略图"
              />
            </div>
          </div>
          <div class="flex items-center justify-between pt-2 border-t border-border-subtle dark:border-dark-border-subtle text-xs text-ink-muted dark:text-dark-ink-muted">
            <span class="truncate max-w-[140px]">{{ stripLeadingEmoji(q.subject_name || '') }}</span>
            <router-link
              v-if="getBindingDetailRoute('question', q)"
              :to="getBindingDetailRoute('question', q)!"
              class="text-accent dark:text-accent-dark hover:underline font-medium inline-flex items-center gap-0.5 shrink-0"
            >
              <span>查看原题</span>
              <ArrowRight class="w-3 h-3" :stroke-width="1.5" />
            </router-link>
            <span v-else class="text-ink-muted dark:text-dark-ink-muted shrink-0">暂不可打开</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 全空提示（仅个人笔记显示） -->
    <div
      v-if="!readonly && totalCount === 0"
      class="px-4 py-6 text-center rounded-lg bg-surface-canvas/60 dark:bg-dark-surface-canvas/40 border border-dashed border-border-strong dark:border-dark-border-strong text-xs text-ink-muted dark:text-dark-ink-muted"
    >
      本篇笔记暂未绑定考点、错题或试卷题目。点击上方「编辑」或「管理绑定」即可从库中挑选关联。
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { ArrowRight, FileText, Link2, Pin, Target } from 'lucide-vue-next'
import type {
  NoteRelatedKnowledgePoint,
  NoteRelatedMistake,
  NoteRelatedQuestion,
} from '@/types'
import {
  formatQuestionPaperLabel,
  getBindingDetailRoute,
} from '@/utils/sparkBindings'
import { stripLeadingEmoji } from '@/utils/choiceCheck'

const props = withDefaults(
  defineProps<{
    knowledgePoints?: NoteRelatedKnowledgePoint[]
    mistakes?: NoteRelatedMistake[]
    questions?: NoteRelatedQuestion[]
    readonly?: boolean
  }>(),
  {
    knowledgePoints: () => [],
    mistakes: () => [],
    questions: () => [],
    readonly: false,
  },
)

const emit = defineEmits<{
  (e: 'edit'): void
}>()

const totalCount = computed(() =>
  props.knowledgePoints.length +
  (props.readonly ? 0 : props.mistakes.length + props.questions.length),
)
</script>
