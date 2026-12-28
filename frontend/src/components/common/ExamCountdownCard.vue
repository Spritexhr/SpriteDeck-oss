<template>
  <section
    aria-label="备考进度与倒计时"
    class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl p-5 sm:p-6"
  >
    <!-- 加载骨架 -->
    <div v-if="loading" class="space-y-5 animate-pulse" aria-busy="true">
      <div class="flex items-center justify-between gap-4">
        <div class="h-6 w-44 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
        <div class="h-9 w-32 rounded-md bg-surface-inset dark:bg-dark-surface-inset"></div>
      </div>
      <div class="flex items-end justify-between gap-6">
        <div class="h-12 w-36 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
        <div class="hidden sm:flex gap-6">
          <div class="h-10 w-16 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
          <div class="h-10 w-16 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
          <div class="h-10 w-16 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
        </div>
      </div>
      <div class="space-y-2">
        <div class="h-2 w-full rounded-full bg-surface-inset dark:bg-dark-surface-inset"></div>
        <div class="flex justify-between">
          <div class="h-4 w-28 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
          <div class="h-4 w-28 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
        </div>
      </div>
    </div>

    <!-- 未配置倒计时兜底态 -->
    <div v-else-if="!countdown" class="space-y-5">
      <div class="flex flex-wrap items-start justify-between gap-4">
        <div class="space-y-1">
          <span class="inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium bg-status-unmounted-bg text-status-unmounted-text border border-status-unmounted-border dark:bg-dark-status-unmounted-bg dark:text-dark-status-unmounted-text dark:border-dark-status-unmounted-border">
            未设置目标日期
          </span>
          <p class="text-sm text-ink-secondary dark:text-dark-ink-secondary pt-1">
            暂未配置目标考试日期，配置后将自动展示倒计时与周期进度。
          </p>
        </div>

        <router-link
          :to="primaryAction.to"
          class="inline-flex items-center gap-1.5 h-9 px-4 rounded-lg bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-sm font-medium transition-colors shrink-0"
        >
          <span>{{ primaryAction.label }}</span>
          <ArrowRight class="w-4 h-4 shrink-0" :stroke-width="1.5" aria-hidden="true" />
        </router-link>
      </div>

      <div class="grid grid-cols-3 gap-4 pt-4 border-t border-border-subtle dark:border-dark-border-subtle">
        <div>
          <div class="text-xs text-ink-secondary dark:text-dark-ink-secondary">待复盘错题</div>
          <div class="text-lg font-semibold font-mono tabular-nums text-ink-primary dark:text-dark-ink-primary mt-0.5">
            {{ stats?.due_mistakes ?? 0 }}
          </div>
        </div>
        <div>
          <div class="text-xs text-ink-secondary dark:text-dark-ink-secondary">本周新增</div>
          <div class="text-lg font-semibold font-mono tabular-nums text-ink-primary dark:text-dark-ink-primary mt-0.5">
            {{ stats?.this_week_mistakes ?? 0 }}
          </div>
        </div>
        <div>
          <div class="text-xs text-ink-secondary dark:text-dark-ink-secondary">题库题量</div>
          <div class="text-lg font-semibold font-mono tabular-nums text-ink-primary dark:text-dark-ink-primary mt-0.5">
            {{ stats?.total_questions ?? 0 }}
          </div>
        </div>
      </div>
    </div>

    <!-- 正常主卡内容 -->
    <div v-else class="space-y-6">
      <!-- 顶行：状态徽章 + 目标日期 + 页面唯一实心主按钮 -->
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex flex-wrap items-center gap-2.5 min-w-0">
          <span
            class="inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium border shrink-0"
            :class="statusBadgeClass"
          >
            {{ statusMeta.label }}
          </span>
          <span class="inline-flex items-center gap-1.5 text-xs text-ink-secondary dark:text-dark-ink-secondary font-mono tabular-nums">
            <Calendar class="w-3.5 h-3.5 shrink-0 text-ink-muted dark:text-dark-ink-muted" :stroke-width="1.5" aria-hidden="true" />
            <span>目标日期 {{ dateRangeText }}</span>
          </span>
        </div>

        <router-link
          :to="primaryAction.to"
          class="inline-flex items-center gap-1.5 h-9 px-4 rounded-lg bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-sm font-medium transition-colors shrink-0"
        >
          <span>{{ primaryAction.label }}</span>
          <ArrowRight class="w-4 h-4 shrink-0" :stroke-width="1.5" aria-hidden="true" />
        </router-link>
      </div>

      <!-- 中段：安静大号剩余天数 + 3 项平实分栏摘要 -->
      <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-5">
        <div class="space-y-1">
          <div class="text-xs text-ink-secondary dark:text-dark-ink-secondary">距目标日期</div>
          <div class="flex items-baseline gap-2">
            <span class="text-4xl sm:text-5xl font-semibold tracking-tight font-mono tabular-nums text-ink-primary dark:text-dark-ink-primary leading-none">
              {{ countdown.days_remaining }}
            </span>
            <span class="text-sm font-medium text-ink-secondary dark:text-dark-ink-secondary">天</span>
          </div>
        </div>

        <dl class="grid grid-cols-3 gap-4 sm:gap-6 sm:pl-6 sm:border-l border-t sm:border-t-0 pt-4 sm:pt-0 border-border-subtle dark:border-dark-border-subtle">
          <div>
            <dt class="text-xs text-ink-secondary dark:text-dark-ink-secondary whitespace-nowrap">待复盘错题</dt>
            <dd class="text-base font-semibold font-mono tabular-nums text-ink-primary dark:text-dark-ink-primary mt-0.5">
              {{ stats?.due_mistakes ?? 0 }}
            </dd>
          </div>
          <div>
            <dt class="text-xs text-ink-secondary dark:text-dark-ink-secondary whitespace-nowrap">本周新增</dt>
            <dd class="text-base font-semibold font-mono tabular-nums text-ink-primary dark:text-dark-ink-primary mt-0.5">
              {{ stats?.this_week_mistakes ?? 0 }}
            </dd>
          </div>
          <div>
            <dt class="text-xs text-ink-secondary dark:text-dark-ink-secondary whitespace-nowrap">题库题量</dt>
            <dd class="text-base font-semibold font-mono tabular-nums text-ink-primary dark:text-dark-ink-primary mt-0.5">
              {{ stats?.total_questions ?? 0 }}
            </dd>
          </div>
        </dl>
      </div>

      <!-- 底部：单色周期总进度条与动态起止日期 -->
      <div class="space-y-2 pt-1">
        <div class="flex items-center justify-between gap-2 text-xs">
          <span class="font-medium text-ink-secondary dark:text-dark-ink-secondary">备考周期进度</span>
          <span class="font-mono tabular-nums font-semibold text-ink-primary dark:text-dark-ink-primary">
            {{ progressPercent }}%
          </span>
        </div>

        <div
          role="progressbar"
          aria-label="备考周期进度"
          :aria-valuenow="progressPercent"
          aria-valuemin="0"
          aria-valuemax="100"
          class="h-2 w-full rounded-full bg-surface-inset dark:bg-dark-surface-inset overflow-hidden"
        >
          <div
            class="h-full rounded-full bg-accent dark:bg-accent-dark transition-[width] duration-300"
            :style="{ width: `${progressPercent}%` }"
          ></div>
        </div>

        <div class="flex items-center justify-between gap-3 text-xs text-ink-muted dark:text-dark-ink-muted font-mono tabular-nums">
          <span>起点 {{ startDateShort }} · 第 1 周</span>
          <span>目标 {{ targetDateShort }} · 第 {{ countdown.total_weeks }} 周</span>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { ArrowRight, Calendar } from 'lucide-vue-next'
import type { DashboardStats, ExamCountdownData } from '@/types'
import {
  formatExamDateRange,
  formatShortDate,
  getCountdownStatusMeta,
  resolveDashboardPrimaryAction,
} from '@/utils/dashboardDisplay'

const props = defineProps<{
  countdown: ExamCountdownData | null
  stats?: DashboardStats | null
  loading?: boolean
}>()

const statusMeta = computed(() => getCountdownStatusMeta(props.countdown?.status))

const statusBadgeClass = computed(() => {
  switch (statusMeta.value.tone) {
    case 'mounted':
      return 'bg-status-mounted-bg text-status-mounted-text border-status-mounted-border dark:bg-dark-status-mounted-bg dark:text-dark-status-mounted-text dark:border-dark-status-mounted-border'
    case 'draft':
      return 'bg-status-draft-bg text-status-draft-text border-status-draft-border dark:bg-dark-status-draft-bg dark:text-dark-status-draft-text dark:border-dark-status-draft-border'
    case 'danger':
      return 'bg-danger-bg text-danger-text border-danger-text/30 dark:bg-dark-danger-bg dark:text-dark-danger-text dark:border-dark-danger-text/30'
    default:
      return 'bg-status-unmounted-bg text-status-unmounted-text border-status-unmounted-border dark:bg-dark-status-unmounted-bg dark:text-dark-status-unmounted-text dark:border-dark-status-unmounted-border'
  }
})

const primaryAction = computed(() => resolveDashboardPrimaryAction(props.stats))

const dateRangeText = computed(() =>
  formatExamDateRange(props.countdown?.exam_date_start, props.countdown?.exam_date_end)
)

const startDateShort = computed(() => formatShortDate(props.countdown?.first_week_start))
const targetDateShort = computed(() => formatShortDate(props.countdown?.exam_date_start))

const progressPercent = computed(() => {
  const raw = Number(props.countdown?.progress_percentage ?? 0)
  if (!Number.isFinite(raw)) return 0
  return Math.max(0, Math.min(100, Math.round(raw)))
})
</script>
