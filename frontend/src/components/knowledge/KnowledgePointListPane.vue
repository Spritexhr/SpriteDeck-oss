<template>
  <!-- 第 2 栏：章节考点清单 -->
  <section
    class="w-full lg:w-[256px] xl:w-[280px] shrink-0 border-r border-border-subtle dark:border-dark-border-subtle flex flex-col bg-surface-canvas dark:bg-dark-surface-canvas min-h-0"
    :class="visibleOnMobile ? 'flex' : 'hidden lg:flex'"
  >
    <!-- 栏头 -->
    <div class="px-4 h-[52px] border-b border-border-subtle dark:border-dark-border-subtle flex items-center justify-between gap-2 shrink-0">
      <div class="min-w-0 space-y-0.5">
        <span class="text-xs text-ink-muted dark:text-dark-ink-muted block truncate">
          {{ stripLeadingEmoji(currentSubjectName) || '考点清单' }}
        </span>
        <h2 class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary truncate">
          {{ stripLeadingEmoji(selectedChapter?.name) || '请选择章节' }}
        </h2>
      </div>
      <span class="text-xs px-2 py-0.5 rounded-md bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary font-mono tabular-nums shrink-0">
        {{ currentChapterKps.length }} 考点
      </span>
    </div>

    <!-- 空章节状态 -->
    <div
      v-if="!selectedChapter"
      class="flex-1 flex flex-col items-center justify-center p-6 text-center space-y-1.5 text-xs text-ink-muted dark:text-dark-ink-muted"
    >
      <p class="font-medium text-ink-secondary dark:text-dark-ink-secondary">请在左侧选择章节</p>
      <p>查看本节考点与关联考题</p>
    </div>

    <!-- 筛选后无考点 -->
    <div
      v-else-if="currentChapterKps.length === 0"
      class="flex-1 flex flex-col items-center justify-center p-6 text-center space-y-3 text-xs text-ink-secondary dark:text-dark-ink-secondary"
    >
      <div class="space-y-1">
        <p class="font-medium text-ink-primary dark:text-dark-ink-primary">当前筛选条件下暂无考点</p>
        <p class="text-ink-muted dark:text-dark-ink-muted">可尝试在左侧切换星级为“全部”</p>
      </div>
      <AppButton
        v-if="chapterQuestionsCount > 0"
        variant="secondary"
        size="xs"
        @click="emit('open-questions')"
      >
        <span>查看本节关联考题 ({{ chapterQuestionsCount }})</span>
        <ChevronRight class="w-3.5 h-3.5" :stroke-width="1.5" />
      </AppButton>
    </div>

    <!-- 考点卡片清单 -->
    <div v-else class="flex-1 min-h-0 overflow-y-auto p-3 space-y-2 pb-12">
      <button
        v-for="(kp, idx) in currentChapterKps"
        :key="String(kp.id)"
        type="button"
        class="w-full text-left p-3 rounded-xl border transition-colors relative space-y-1.5"
        :class="isKpActive(kp)
          ? 'bg-surface-card dark:bg-dark-surface-card border-accent/60 dark:border-accent-dark/60 ring-1 ring-accent/15 dark:ring-accent-dark/20'
          : 'bg-surface-card dark:bg-dark-surface-card border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong'"
        @click="emit('select-kp', kp)"
      >
        <!-- 激活态左侧细竖线 -->
        <span
          v-if="isKpActive(kp)"
          class="absolute left-0 top-3 bottom-3 w-[2px] rounded-full bg-accent dark:bg-accent-dark"
          aria-hidden="true"
        ></span>

        <div class="flex items-start justify-between gap-2">
          <div class="flex items-baseline gap-2 min-w-0">
            <span
              class="text-xs font-mono tabular-nums shrink-0"
              :class="isKpActive(kp)
                ? 'text-accent dark:text-accent-dark font-semibold'
                : 'text-ink-muted dark:text-dark-ink-muted'"
            >
              {{ idx + 1 }}
            </span>
            <h3 class="text-sm font-medium text-ink-primary dark:text-dark-ink-primary leading-snug line-clamp-2">
              {{ stripLeadingEmoji(kp.name) }}
            </h3>
          </div>
          <span class="inline-flex items-center gap-0.5 text-xs font-mono tabular-nums text-status-draft-text dark:text-dark-status-draft-text shrink-0 pt-0.5">
            <Star class="w-3 h-3" :stroke-width="1.5" aria-hidden="true" />
            <span>{{ kp.importance }}</span>
          </span>
        </div>

        <div class="flex items-center gap-1.5 flex-wrap pl-4 text-xs text-ink-muted dark:text-dark-ink-muted">
          <span v-if="kp.frequency" class="tabular-nums">{{ kp.frequency }} 次考查</span>
          <span v-if="kp.frequency && kp.is_readonly" class="opacity-50" aria-hidden="true">·</span>
          <span v-if="kp.is_readonly" class="inline-flex items-center gap-1">
            <Disc3 class="w-3 h-3" :stroke-width="1.5" aria-hidden="true" />
            <span>只读</span>
          </span>
        </div>
      </button>

      <!-- 本节关联考题专区入口 -->
      <button
        v-if="chapterQuestionsCount > 0"
        type="button"
        class="w-full text-left p-3 rounded-xl border transition-colors mt-3 flex items-center justify-between gap-2"
        :class="activeMode === 'questions'
          ? 'bg-ink-primary text-surface-canvas dark:bg-dark-ink-primary dark:text-dark-surface-sidebar border-transparent'
          : 'bg-surface-inset/70 dark:bg-dark-surface-inset/70 hover:bg-surface-inset dark:hover:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle text-ink-primary dark:text-dark-ink-primary'"
        @click="emit('open-questions')"
      >
        <span class="flex items-center gap-2 min-w-0 text-xs font-medium">
          <FileText class="w-4 h-4 shrink-0 opacity-80" :stroke-width="1.5" aria-hidden="true" />
          <span class="truncate">本节关联考题专区</span>
        </span>
        <span
          class="text-xs font-mono tabular-nums shrink-0"
          :class="activeMode === 'questions'
            ? 'opacity-85'
            : 'text-ink-secondary dark:text-dark-ink-secondary'"
        >
          {{ chapterQuestionsCount }} 题
        </span>
      </button>
    </div>

    <!-- 桌面端键盘导航提示 -->
    <div class="hidden xl:flex items-center justify-between px-4 py-2 border-t border-border-subtle dark:border-dark-border-subtle text-xs text-ink-muted dark:text-dark-ink-muted shrink-0">
      <span>切换考点</span>
      <span class="inline-flex items-center gap-1 font-mono">
        <kbd class="px-1.5 py-0.5 rounded bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary leading-none">↑</kbd>
        <kbd class="px-1.5 py-0.5 rounded bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary leading-none">↓</kbd>
      </span>
    </div>
  </section>
</template>

<script setup lang="ts">
import { ChevronRight, Disc3, FileText, Star } from 'lucide-vue-next'
import type { KnowledgePoint } from '@/types'
import { stripLeadingEmoji } from '@/utils/choiceCheck'
import AppButton from '@/components/common/AppButton.vue'

const props = defineProps<{
  currentSubjectName: string
  selectedChapter: any | null
  currentChapterKps: any[]
  chapterQuestionsCount: number
  activeKpDetail: KnowledgePoint | null
  activeMode: 'kp' | 'questions'
  visibleOnMobile: boolean
}>()

const emit = defineEmits<{
  'select-kp': [kp: any]
  'open-questions': []
}>()

function isKpActive(kp: any): boolean {
  return props.activeMode === 'kp' && String(props.activeKpDetail?.id) === String(kp.id)
}
</script>
