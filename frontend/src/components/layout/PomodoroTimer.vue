<template>
  <!-- 收起态：简洁进度环，点击启停 -->
  <button
    v-if="collapsed"
    type="button"
    class="mx-auto w-9 h-9 relative rounded-full flex items-center justify-center hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
    :title="pomodoro.collapsedTitle"
    :aria-label="pomodoro.collapsedTitle"
    @click="pomodoro.toggle()"
  >
    <svg viewBox="0 0 36 36" class="w-9 h-9 -rotate-90" aria-hidden="true">
      <circle cx="18" cy="18" r="15" fill="none" stroke="currentColor" class="text-border-subtle dark:text-dark-border-subtle" stroke-width="2" />
      <circle
        cx="18"
        cy="18"
        r="15"
        fill="none"
        :stroke="pomodoro.phaseColor"
        stroke-width="2"
        stroke-linecap="round"
        :stroke-dasharray="pomodoro.ringLength"
        :stroke-dashoffset="pomodoro.ringOffset"
      />
    </svg>
    <span class="absolute inset-0 flex items-center justify-center text-xs font-mono font-medium text-ink-primary dark:text-dark-ink-primary tabular-nums">
      {{ pomodoro.compactLabel }}
    </span>
  </button>

  <!-- 展开态：贴合侧栏的无边框暖底块 -->
  <section
    v-else
    class="rounded-lg bg-surface-inset/75 dark:bg-dark-surface-inset/75 px-3 py-2"
    aria-label="番茄钟快捷控制"
  >
    <div class="flex items-center justify-between gap-2">
      <button
        type="button"
        class="min-w-0 flex-1 text-left group rounded-md"
        title="前往学习日志调整科目与时长"
        @click="router.push('/daily-log')"
      >
        <div class="flex items-center gap-1.5 min-w-0">
          <span
            class="w-1.5 h-1.5 rounded-full shrink-0"
            :class="pomodoro.runState === 'running' ? 'animate-pulse' : ''"
            :style="{ backgroundColor: pomodoro.phaseColor }"
          ></span>
          <span class="text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary group-hover:text-ink-primary dark:group-hover:text-dark-ink-primary truncate transition-colors">
            {{ pomodoro.currentSubjectLabel }} · {{ pomodoro.phaseLabel }}
          </span>
        </div>
        <div
          class="mt-0.5 text-sm leading-tight font-medium font-mono tabular-nums tracking-tight"
          :class="pomodoro.runState === 'idle' ? 'text-ink-primary dark:text-dark-ink-primary' : ''"
          :style="{ color: pomodoro.runState === 'idle' ? undefined : pomodoro.phaseColor }"
        >
          {{ pomodoro.minutesText }}:{{ pomodoro.secondsText }}
        </div>
      </button>

      <button
        type="button"
        class="w-7 h-7 rounded-md hover:bg-surface-card dark:hover:bg-dark-surface-card text-ink-primary dark:text-dark-ink-primary flex items-center justify-center shrink-0 transition-colors"
        :title="pomodoro.primaryLabel"
        :aria-label="pomodoro.primaryLabel"
        @click="pomodoro.toggle()"
      >
        <Pause v-if="pomodoro.runState === 'running'" class="w-3.5 h-3.5" :stroke-width="1.75" aria-hidden="true" />
        <Play v-else class="w-3.5 h-3.5" :stroke-width="1.75" aria-hidden="true" />
      </button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { Pause, Play } from 'lucide-vue-next'
import { usePomodoroStore } from '@/stores/pomodoro'

defineProps<{
  collapsed?: boolean
}>()

const router = useRouter()
const pomodoro = usePomodoroStore()
</script>
