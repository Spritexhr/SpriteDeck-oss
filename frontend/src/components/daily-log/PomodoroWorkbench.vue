<template>
  <GlassCard padding="md" class="h-full flex flex-col justify-between gap-5">
    <!-- 顶行：标题 + 阶段状态 + 今日轮次 + 提醒铃铛 -->
    <div class="flex items-center justify-between gap-2">
      <div class="flex items-center gap-2 min-w-0">
        <Timer
          class="w-4 h-4 shrink-0 text-accent dark:text-accent-dark"
          :stroke-width="1.5"
          aria-hidden="true"
        />
        <h2 class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary tracking-tight">
          番茄专注
        </h2>
        <span
          class="px-2 py-0.5 rounded-md text-xs font-medium border"
          :class="phaseBadgeClass"
        >
          {{ pomodoro.phaseLabel }}
        </span>
      </div>

      <div class="flex items-center gap-2 shrink-0">
        <span
          class="text-xs font-mono text-ink-muted dark:text-dark-ink-muted tabular-nums"
          :title="pomodoro.todayTitle"
        >
          今日 {{ pomodoro.doneToday }} 轮
        </span>
        <button
          type="button"
          class="w-7 h-7 rounded-lg flex items-center justify-center spring-press transition-colors"
          :class="pomodoro.notifyWanted
            ? 'text-accent bg-accent-subtle dark:text-accent-dark dark:bg-accent-dark-subtle'
            : 'text-ink-muted hover:text-ink-primary hover:bg-surface-inset dark:text-dark-ink-muted dark:hover:text-dark-ink-primary dark:hover:bg-dark-surface-inset'"
          :title="pomodoro.notifyTitle"
          :aria-label="pomodoro.notifyTitle"
          :aria-pressed="pomodoro.notifyWanted"
          @click="pomodoro.toggleNotify()"
        >
          <Bell v-if="pomodoro.notifyWanted" class="w-4 h-4" :stroke-width="1.5" />
          <BellOff v-else class="w-4 h-4" :stroke-width="1.5" />
        </button>
      </div>
    </div>

    <!-- 阶段分段切换 -->
    <div
      class="apple-segmented-container apple-segmented-grid apple-segmented-sm grid-cols-3"
      role="radiogroup"
      aria-label="番茄阶段"
    >
      <button
        v-for="item in pomodoro.phaseOptions"
        :key="item.id"
        type="button"
        role="radio"
        :aria-checked="pomodoro.phase === item.id"
        :disabled="pomodoro.runState === 'running'"
        class="apple-segmented-btn spring-press"
        :class="pomodoro.phase === item.id ? 'apple-segmented-btn-active' : ''"
        @click="pomodoro.setPhase(item.id)"
      >
        {{ item.label }}
      </button>
    </div>

    <!-- 中央大号倒计时与进度条 -->
    <div class="text-center space-y-2.5 py-2">
      <div
        class="text-5xl leading-none font-medium font-mono tracking-tight tabular-nums"
        :class="phaseTextClass"
        :aria-label="`剩余 ${pomodoro.minutesText} 分 ${pomodoro.secondsText} 秒`"
      >
        {{ pomodoro.minutesText }}:{{ pomodoro.secondsText }}
      </div>
      <p class="text-xs text-ink-muted dark:text-dark-ink-muted truncate">
        {{ pomodoro.hintText }}
      </p>
      <div class="h-1.5 rounded-full bg-surface-inset dark:bg-dark-surface-inset overflow-hidden" aria-hidden="true">
        <div
          class="h-full rounded-full transition-[width] duration-200"
          :class="phaseBarClass"
          :style="{ width: `${pomodoro.progress}%` }"
        />
      </div>
    </div>

    <!-- 科目与专注时长配置 -->
    <div class="space-y-3">
      <div
        class="apple-segmented-container apple-segmented-grid apple-segmented-sm"
        :class="subjectGridColsClass(pomodoro.subjects.length)"
        role="radiogroup"
        aria-label="专注科目"
      >
        <button
          v-for="item in pomodoro.subjects"
          :key="item.key"
          type="button"
          role="radio"
          :aria-checked="pomodoro.subjectId === item.key"
          :title="item.name"
          class="apple-segmented-btn spring-press px-1.5"
          :class="pomodoro.subjectId === item.key ? 'apple-segmented-btn-active' : ''"
          @click="pomodoro.setSubject(item.key)"
        >
          <span class="truncate">{{ item.short_label || item.name }}</span>
        </button>
      </div>

      <div class="flex items-center justify-between gap-2 min-h-[28px]">
        <span class="text-xs text-ink-secondary dark:text-dark-ink-secondary shrink-0">
          {{ pomodoro.phase === 'focus' ? '专注时长' : '休息时长' }}
        </span>
        <div v-if="pomodoro.phase === 'focus'" class="flex items-center gap-1.5">
          <button
            v-for="mins in pomodoro.focusPresets"
            :key="mins"
            type="button"
            :disabled="pomodoro.runState !== 'idle'"
            class="px-2.5 h-7 rounded-lg text-xs font-mono font-medium spring-press transition-colors border disabled:opacity-45 disabled:pointer-events-none"
            :class="pomodoro.focusPreset === mins
              ? 'bg-accent-subtle text-accent border-accent/25 dark:bg-accent-dark-subtle dark:text-accent-dark dark:border-accent-dark/30'
              : 'border-transparent text-ink-secondary dark:text-dark-ink-secondary hover:bg-surface-inset dark:hover:bg-dark-surface-inset'"
            @click="pomodoro.setFocusPreset(mins)"
          >
            {{ mins }} 分钟
          </button>
        </div>
        <span v-else class="text-xs font-mono font-medium text-ink-primary dark:text-dark-ink-primary">
          {{ pomodoro.phase === 'short' ? '5 分钟' : '15 分钟' }}
        </span>
      </div>
    </div>

    <!-- 底部主操作 -->
    <div class="flex items-center gap-2 pt-1">
      <button
        type="button"
        class="flex-1 h-9 rounded-lg text-sm font-medium spring-press transition-colors inline-flex items-center justify-center gap-1.5"
        :class="pomodoro.runState === 'running'
          ? 'bg-surface-card hover:bg-surface-inset text-ink-primary border border-border-strong dark:bg-dark-surface-card dark:hover:bg-dark-surface-inset dark:text-dark-ink-primary dark:border-dark-border-strong'
          : 'bg-ink-primary hover:bg-btn-primary-hover text-surface-canvas dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover dark:text-dark-surface-sidebar'"
        @click="pomodoro.toggle()"
      >
        <Pause v-if="pomodoro.runState === 'running'" class="w-4 h-4" :stroke-width="1.75" />
        <Play v-else class="w-4 h-4" :stroke-width="1.75" />
        <span>{{ pomodoro.primaryLabel }}</span>
      </button>
      <button
        type="button"
        class="h-9 px-3.5 rounded-lg text-sm font-medium text-ink-secondary hover:text-ink-primary bg-surface-card hover:bg-surface-inset border border-border-strong dark:bg-dark-surface-card dark:hover:bg-dark-surface-inset dark:text-dark-ink-secondary dark:hover:text-dark-ink-primary dark:border-dark-border-strong spring-press transition-colors inline-flex items-center gap-1.5"
        @click="pomodoro.reset()"
      >
        <RotateCcw class="w-3.5 h-3.5" :stroke-width="1.5" />
        <span>重置</span>
      </button>
    </div>
  </GlassCard>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Timer, Bell, BellOff, Play, Pause, RotateCcw } from 'lucide-vue-next'
import { usePomodoroStore } from '@/stores/pomodoro'
import { subjectGridColsClass } from '@/utils/pomodoroSubjects'
import GlassCard from '@/components/common/GlassCard.vue'

const pomodoro = usePomodoroStore()

const phaseBadgeClass = computed(() => {
  if (pomodoro.phase === 'short') {
    return 'bg-status-mounted-bg text-status-mounted-text border-status-mounted-border dark:bg-dark-status-mounted-bg dark:text-dark-status-mounted-text dark:border-dark-status-mounted-border'
  }
  if (pomodoro.phase === 'long') {
    return 'bg-status-draft-bg text-status-draft-text border-status-draft-border dark:bg-dark-status-draft-bg dark:text-dark-status-draft-text dark:border-dark-status-draft-border'
  }
  return 'bg-accent-subtle text-accent border-accent/20 dark:bg-accent-dark-subtle dark:text-accent-dark dark:border-accent-dark/30'
})

const phaseTextClass = computed(() => {
  if (pomodoro.phase === 'short') return 'text-status-mounted-text dark:text-dark-status-mounted-text'
  if (pomodoro.phase === 'long') return 'text-status-draft-text dark:text-dark-status-draft-text'
  return 'text-accent dark:text-accent-dark'
})

const phaseBarClass = computed(() => {
  if (pomodoro.phase === 'short') return 'bg-status-mounted-text dark:bg-dark-status-mounted-text'
  if (pomodoro.phase === 'long') return 'bg-status-draft-text dark:bg-dark-status-draft-text'
  return 'bg-accent dark:bg-accent-dark'
})
</script>
