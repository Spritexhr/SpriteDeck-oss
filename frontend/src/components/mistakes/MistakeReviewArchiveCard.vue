<template>
  <section
    aria-label="复盘状态与掌握度"
    class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl p-5 space-y-4 text-xs"
  >
    <!-- 顶行：掌握度阶梯切换 + 统计数字 -->
    <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
      <div class="space-y-1.5">
        <div class="flex items-center gap-2">
          <span class="font-semibold text-ink-primary dark:text-dark-ink-primary">掌握度</span>
          <span class="text-ink-secondary dark:text-dark-ink-secondary">{{ stripLeadingEmoji(mistake.mastery_level_display) }}</span>
          <span class="font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">#{{ mistake.id }}</span>
        </div>

        <div class="flex flex-wrap items-center gap-1.5">
          <button
            v-for="lvl in MASTERY_OPTIONS"
            :key="lvl.level"
            type="button"
            class="h-8 px-2.5 rounded-md border font-medium transition-colors whitespace-nowrap"
            :class="
              mistake.mastery_level === lvl.level
                ? lvl.activeClass
                : 'bg-surface-canvas dark:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary hover:bg-surface-inset dark:hover:bg-dark-surface-inset hover:text-ink-primary dark:hover:text-dark-ink-primary'
            "
            @click="$emit('update-mastery', lvl.level)"
          >
            {{ lvl.shortLabel }}
          </button>
        </div>
      </div>

      <dl class="flex flex-wrap items-center gap-5 lg:pl-5 lg:border-l border-border-subtle dark:border-dark-border-subtle">
        <div>
          <dt class="text-ink-muted dark:text-dark-ink-muted">做错</dt>
          <dd class="font-mono tabular-nums font-semibold text-sm text-ink-primary dark:text-dark-ink-primary mt-0.5">
            {{ mistake.error_count }} 次
          </dd>
        </div>
        <div>
          <dt class="text-ink-muted dark:text-dark-ink-muted">复习</dt>
          <dd class="font-mono tabular-nums font-semibold text-sm text-ink-primary dark:text-dark-ink-primary mt-0.5">
            {{ mistake.review_count }} 次
          </dd>
        </div>
        <div>
          <dt class="text-ink-muted dark:text-dark-ink-muted">最近复盘</dt>
          <dd class="font-mono tabular-nums font-medium text-ink-primary dark:text-dark-ink-primary mt-0.5">
            {{ mistake.last_reviewed_at || '尚未打卡' }}
          </dd>
        </div>
      </dl>
    </div>

    <!-- 底行：复盘打卡 + 关联考点 -->
    <div class="pt-3 border-t border-border-subtle dark:border-dark-border-subtle flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-1.5 min-w-0">
        <template v-if="mistake.knowledge_points && mistake.knowledge_points.length > 0">
          <span class="text-ink-muted dark:text-dark-ink-muted mr-0.5">考点</span>
          <router-link
            v-for="kp in mistake.knowledge_points"
            :key="kp.id"
            :to="`/knowledge-tree?kp=${kp.id}`"
            class="px-2 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary transition-colors"
          >
            {{ kp.name }}
          </router-link>
        </template>
        <span v-else class="text-ink-muted dark:text-dark-ink-muted font-mono tabular-nums">
          {{ mistake.next_review_at ? `下次复查 ${mistake.next_review_at}` : '按需复盘' }}
        </span>
      </div>

      <div class="flex items-center gap-2 shrink-0">
        <button
          type="button"
          :disabled="reviewing"
          class="inline-flex items-center gap-1 h-8 px-3 rounded-md border border-status-mounted-border dark:border-dark-status-mounted-border bg-status-mounted-bg dark:bg-dark-status-mounted-bg text-status-mounted-text dark:text-dark-status-mounted-text font-medium disabled:opacity-60 transition-colors"
          @click="$emit('review', true)"
        >
          <Check class="w-3.5 h-3.5 shrink-0" :stroke-width="2" aria-hidden="true" />
          <span>已掌握 (+1星)</span>
        </button>

        <button
          type="button"
          :disabled="reviewing"
          class="inline-flex items-center gap-1 h-8 px-3 rounded-md border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary font-medium disabled:opacity-60 transition-colors"
          @click="$emit('review', false)"
        >
          <RotateCcw class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>仍反复</span>
        </button>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { Check, RotateCcw } from 'lucide-vue-next'
import type { MistakeRecord } from '@/types'
import { stripLeadingEmoji } from '@/utils/choiceCheck'

defineProps<{
  mistake: MistakeRecord
  reviewing: boolean
}>()

defineEmits<{
  'update-mastery': [level: number]
  review: [mastered: boolean]
}>()

const MASTERY_OPTIONS = [
  {
    level: 0,
    shortLabel: '0星 重做',
    activeClass:
      'bg-danger-bg dark:bg-dark-danger-bg border-danger-text/40 dark:border-dark-danger-text/40 text-danger-text dark:text-dark-danger-text font-semibold',
  },
  {
    level: 1,
    shortLabel: '1星 易反复',
    activeClass:
      'bg-status-draft-bg dark:bg-dark-status-draft-bg border-status-draft-border dark:border-dark-status-draft-border text-status-draft-text dark:text-dark-status-draft-text font-semibold',
  },
  {
    level: 2,
    shortLabel: '2星 基本掌握',
    activeClass:
      'bg-accent-subtle dark:bg-accent-dark-subtle border-accent/40 dark:border-accent-dark/50 text-accent dark:text-accent-dark font-semibold',
  },
  {
    level: 3,
    shortLabel: '3星 彻底攻克',
    activeClass:
      'bg-status-mounted-bg dark:bg-dark-status-mounted-bg border-status-mounted-border dark:border-dark-status-mounted-border text-status-mounted-text dark:text-dark-status-mounted-text font-semibold',
  },
]
</script>
