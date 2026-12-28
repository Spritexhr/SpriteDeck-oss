<template>
  <section
    aria-label="本周节奏"
    class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl p-5"
  >
    <div v-if="loading" class="space-y-4 animate-pulse" aria-busy="true">
      <div class="h-4 w-24 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
      <div class="h-8 w-36 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
      <div class="grid grid-cols-7 gap-1.5">
        <div v-for="i in 7" :key="i" class="h-12 rounded-md bg-surface-inset dark:bg-dark-surface-inset"></div>
      </div>
    </div>

    <div v-else-if="!countdown" class="space-y-2">
      <div class="flex items-center justify-between">
        <h2 class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary">本周节奏</h2>
        <CalendarDays class="w-4 h-4 text-ink-muted dark:text-dark-ink-muted shrink-0" :stroke-width="1.5" aria-hidden="true" />
      </div>
      <p class="text-xs text-ink-muted dark:text-dark-ink-muted pt-1">
        未配置周期起点，暂无法生成周节奏视图。
      </p>
    </div>

    <div v-else class="space-y-4">
      <div class="flex items-center justify-between gap-2">
        <h2 class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary">本周节奏</h2>
        <CalendarDays class="w-4 h-4 text-ink-muted dark:text-dark-ink-muted shrink-0" :stroke-width="1.5" aria-hidden="true" />
      </div>

      <div class="space-y-1">
        <div class="text-2xl font-semibold tracking-tight text-ink-primary dark:text-dark-ink-primary tabular-nums">
          <template v-if="countdown.status === 'in_progress'">
            <span class="font-mono">第 {{ countdown.current_week }} / {{ countdown.total_weeks }} 周</span>
          </template>
          <template v-else-if="countdown.status === 'upcoming'">
            <span class="font-mono">距第 1 周 {{ countdown.days_until_first_week }} 天</span>
          </template>
          <template v-else-if="countdown.status === 'exam_day'">
            考试进行中
          </template>
          <template v-else>
            本轮已结束
          </template>
        </div>
        <div class="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-secondary dark:text-dark-ink-secondary">
          <span class="font-mono tabular-nums">
            <template v-if="countdown.status === 'upcoming'">
              起点 {{ startDateShort }}
            </template>
            <template v-else>
              {{ countdown.current_week_range }}
            </template>
          </span>
          <span>今日 {{ countdown.current_week_day_name }}</span>
        </div>
      </div>

      <!-- 周一至周日 7 天推进格（今日采用描边浅底，避免与主按钮竞争） -->
      <div class="grid grid-cols-7 gap-1.5 pt-1" role="list" aria-label="周一至周日进度">
        <div
          v-for="(label, idx) in WEEK_DAYS"
          :key="label"
          role="listitem"
          :aria-current="idx + 1 === countdown.current_week_day ? 'date' : undefined"
          class="h-12 rounded-md border flex flex-col items-center justify-center gap-1 text-xs transition-colors"
          :class="dayCellClass(idx + 1)"
        >
          <span class="leading-none">{{ label }}</span>
          <span
            v-if="idx + 1 === countdown.current_week_day"
            class="w-1.5 h-1.5 rounded-full bg-accent dark:bg-accent-dark"
            aria-label="今日"
          ></span>
          <Check
            v-else-if="idx + 1 < countdown.current_week_day"
            class="w-3.5 h-3.5 text-status-mounted-text dark:text-dark-status-mounted-text"
            :stroke-width="2"
            aria-hidden="true"
          />
          <span
            v-else
            class="w-1.5 h-1.5 rounded-full bg-border-strong dark:bg-dark-border-strong"
            aria-hidden="true"
          ></span>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { CalendarDays, Check } from 'lucide-vue-next'
import type { ExamCountdownData } from '@/types'
import { formatShortDate } from '@/utils/dashboardDisplay'

const props = defineProps<{
  countdown: ExamCountdownData | null
  loading?: boolean
}>()

const WEEK_DAYS = ['一', '二', '三', '四', '五', '六', '日']

const startDateShort = computed(() => formatShortDate(props.countdown?.first_week_start))

function dayCellClass(dayIndex: number): string {
  const today = props.countdown?.current_week_day ?? 0
  if (dayIndex === today) {
    return 'bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark border-accent/40 dark:border-accent-dark/50 font-semibold'
  }
  if (dayIndex < today) {
    return 'bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary border-transparent'
  }
  return 'bg-transparent text-ink-muted dark:text-dark-ink-muted border-border-subtle dark:border-dark-border-subtle'
}
</script>
