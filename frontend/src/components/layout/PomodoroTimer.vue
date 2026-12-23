<template>
  <!-- 收起态：只留一枚进度环，点击即开始或暂停 -->
  <button
    v-if="collapsed"
    type="button"
    class="mx-auto w-11 h-11 relative rounded-full spring-press"
    :title="pomodoro.collapsedTitle"
    :aria-label="pomodoro.collapsedTitle"
    @click="pomodoro.toggle()"
  >
    <svg viewBox="0 0 36 36" class="w-11 h-11 -rotate-90">
      <circle cx="18" cy="18" r="15" fill="none" stroke="rgba(0,0,0,0.08)" stroke-width="2.5" />
      <circle
        cx="18"
        cy="18"
        r="15"
        fill="none"
        :stroke="pomodoro.phaseColor"
        stroke-width="2.5"
        stroke-linecap="round"
        :stroke-dasharray="pomodoro.ringLength"
        :stroke-dashoffset="pomodoro.ringOffset"
      />
    </svg>
    <span class="absolute inset-0 flex items-center justify-center text-[10px] font-mono font-bold text-apple-gray-800 tabular-nums">
      {{ pomodoro.compactLabel }}
    </span>
  </button>

  <!-- 展开态：极简展示与启停条（完整设置位于学习日常记） -->
  <section
    v-else
    class="rounded-2xl bg-white/90 border border-black/[0.06] shadow-apple-sm p-2.5"
    aria-label="番茄钟快捷控制"
  >
    <div class="flex items-center justify-between gap-2.5">
      <button
        type="button"
        class="min-w-0 flex-1 text-left cursor-pointer group spring-press"
        title="前往学习日常记调整科目与时长"
        @click="router.push('/daily-log')"
      >
        <div class="flex items-center gap-1.5 min-w-0">
          <span
            class="w-1.5 h-1.5 rounded-full shrink-0"
            :class="pomodoro.runState === 'running' ? 'animate-pulse' : ''"
            :style="{ backgroundColor: pomodoro.phaseColor }"
          ></span>
          <span class="text-[11px] font-medium text-apple-gray-500 group-hover:text-apple-blue truncate transition-colors">
            {{ pomodoro.currentSubjectLabel }} · {{ pomodoro.phaseLabel }}
          </span>
        </div>
        <div
          class="mt-0.5 text-lg leading-tight font-semibold font-mono tabular-nums tracking-tight"
          :style="{ color: pomodoro.runState === 'idle' ? undefined : pomodoro.phaseColor }"
          :class="pomodoro.runState === 'idle' ? 'text-apple-gray-900' : ''"
        >
          {{ pomodoro.minutesText }}:{{ pomodoro.secondsText }}
        </div>
      </button>

      <button
        type="button"
        class="w-8 h-8 rounded-full flex items-center justify-center text-white shrink-0 spring-press shadow-xs transition-colors"
        :class="pomodoro.runState === 'running' ? 'bg-apple-gray-800 hover:bg-apple-gray-900' : pomodoro.phaseButtonClass"
        :title="pomodoro.primaryLabel"
        :aria-label="pomodoro.primaryLabel"
        @click="pomodoro.toggle()"
      >
        <svg v-if="pomodoro.runState === 'running'" class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="currentColor">
          <rect x="6" y="5" width="4" height="14" rx="1" />
          <rect x="14" y="5" width="4" height="14" rx="1" />
        </svg>
        <svg v-else class="w-3.5 h-3.5 translate-x-[0.5px]" viewBox="0 0 24 24" fill="currentColor">
          <path d="M8 5.14v13.72a1 1 0 001.5.86l11-6.86a1 1 0 000-1.72l-11-6.86A1 1 0 008 5.14z" />
        </svg>
      </button>
    </div>

    <div class="mt-2 h-1 rounded-full bg-black/[0.06] overflow-hidden" aria-hidden="true">
      <div
        class="h-full rounded-full transition-[width] duration-200"
        :style="{ width: `${pomodoro.progress}%`, background: pomodoro.phaseColor }"
      />
    </div>
  </section>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { usePomodoroStore } from '@/stores/pomodoro'

defineProps<{
  collapsed?: boolean
}>()

const router = useRouter()
const pomodoro = usePomodoroStore()
</script>
