<template>
  <GlassCard padding="md" class="h-full flex flex-col justify-between gap-4">
    <!-- 顶行：标题 + 今日轮次 + 提醒铃铛 -->
    <div class="flex items-center justify-between gap-2">
      <div class="flex items-center gap-2 min-w-0">
        <svg viewBox="0 0 24 24" class="w-4 h-4 shrink-0" aria-hidden="true">
          <path fill="#FF3B30" d="M12 21.2c-4.3 0-7.2-2.7-7.2-6.3 0-4.2 3-7.1 7.2-7.1s7.2 2.9 7.2 7.1c0 3.6-2.9 6.3-7.2 6.3z" />
          <path fill="#34C759" d="M12.2 8.4c.4-1.7 1.5-3 3.1-3.6-.4 1.6-1.3 2.8-3.1 3.6z" />
          <path d="M11.6 8.6c-.8-2.2-.4-3.8 1-5" fill="none" stroke="#248A3D" stroke-width="1.3" stroke-linecap="round" />
        </svg>
        <h2 class="text-sm font-bold text-apple-gray-900 tracking-tight">番茄专注</h2>
        <span
          class="px-2 py-0.5 rounded-full text-[10px] font-semibold border"
          :style="{
            color: pomodoro.phaseColor,
            backgroundColor: `${pomodoro.phaseColor}14`,
            borderColor: `${pomodoro.phaseColor}33`,
          }"
        >
          {{ pomodoro.phaseLabel }}
        </span>
      </div>

      <div class="flex items-center gap-2 shrink-0">
        <span
          class="text-xs font-mono text-apple-gray-500 tabular-nums"
          :title="pomodoro.todayTitle"
        >
          今日 {{ pomodoro.doneToday }} 轮
        </span>
        <button
          type="button"
          class="w-7 h-7 rounded-lg flex items-center justify-center spring-press transition-colors"
          :class="pomodoro.notifyWanted ? 'text-apple-red bg-apple-red/10' : 'text-apple-gray-400 hover:text-apple-gray-700 hover:bg-black/[0.04]'"
          :title="pomodoro.notifyTitle"
          :aria-pressed="pomodoro.notifyWanted"
          @click="pomodoro.toggleNotify()"
        >
          <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.75">
            <path stroke-linecap="round" stroke-linejoin="round" d="M15 17h5l-1.4-1.4A2 2 0 0118 14.2V11a6 6 0 10-12 0v3.2c0 .5-.2 1-.6 1.4L4 17h5m6 0a3 3 0 11-6 0" />
          </svg>
        </button>
      </div>
    </div>

    <!-- 阶段分段切换 -->
    <div class="grid grid-cols-3 gap-1 p-1 rounded-xl bg-black/[0.04]" role="radiogroup" aria-label="番茄阶段">
      <button
        v-for="item in pomodoro.phaseOptions"
        :key="item.id"
        type="button"
        role="radio"
        :aria-checked="pomodoro.phase === item.id"
        :disabled="pomodoro.runState === 'running'"
        class="h-7 rounded-lg text-xs font-medium spring-press disabled:opacity-40 disabled:pointer-events-none transition-all"
        :class="pomodoro.phase === item.id ? 'bg-white shadow-apple-sm text-apple-gray-900 font-semibold' : 'text-apple-gray-500 hover:text-apple-gray-800'"
        @click="pomodoro.setPhase(item.id)"
      >
        {{ item.label }}
      </button>
    </div>

    <!-- 中央大号倒计时与进度条 -->
    <div class="text-center space-y-2 py-1">
      <div
        class="text-4xl sm:text-5xl leading-none font-bold font-mono tracking-tight tabular-nums"
        :style="{ color: pomodoro.phaseColor }"
        :aria-label="`剩余 ${pomodoro.minutesText} 分 ${pomodoro.secondsText} 秒`"
      >
        {{ pomodoro.minutesText }}:{{ pomodoro.secondsText }}
      </div>
      <p class="text-xs text-apple-gray-500 truncate">
        {{ pomodoro.hintText }}
      </p>
      <div class="h-1.5 rounded-full bg-black/[0.06] overflow-hidden" aria-hidden="true">
        <div
          class="h-full rounded-full transition-[width] duration-200"
          :style="{ width: `${pomodoro.progress}%`, background: pomodoro.phaseColor }"
        />
      </div>
    </div>

    <!-- 科目与专注时长配置 -->
    <div class="space-y-2.5">
      <div
        class="grid gap-1 p-1 rounded-xl bg-black/[0.04]"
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
          class="h-7 px-1.5 rounded-lg text-xs font-medium truncate spring-press transition-all"
          :class="pomodoro.subjectId === item.key ? 'bg-white text-apple-gray-900 shadow-apple-sm font-semibold' : 'text-apple-gray-500 hover:text-apple-gray-800'"
          @click="pomodoro.setSubject(item.key)"
        >
          {{ item.short_label || item.name }}
        </button>
      </div>

      <div class="flex items-center justify-between gap-2 min-h-[28px]">
        <span class="text-xs text-apple-gray-500 shrink-0">
          {{ pomodoro.phase === 'focus' ? '专注时长' : '休息时长' }}
        </span>
        <div v-if="pomodoro.phase === 'focus'" class="flex items-center gap-1.5">
          <button
            v-for="mins in pomodoro.focusPresets"
            :key="mins"
            type="button"
            :disabled="pomodoro.runState !== 'idle'"
            class="px-2.5 h-7 rounded-lg text-xs font-mono font-semibold spring-press transition-all disabled:opacity-45 disabled:pointer-events-none"
            :class="pomodoro.focusPreset === mins ? 'bg-apple-red/10 text-apple-red border border-apple-red/20' : 'text-apple-gray-500 hover:bg-black/[0.04] border border-transparent'"
            @click="pomodoro.setFocusPreset(mins)"
          >
            {{ mins }} 分钟
          </button>
        </div>
        <span v-else class="text-xs font-mono font-semibold text-apple-gray-700">
          {{ pomodoro.phase === 'short' ? '5 分钟' : '15 分钟' }}
        </span>
      </div>
    </div>

    <!-- 底部主操作 -->
    <div class="flex items-center gap-2 pt-1">
      <button
        type="button"
        class="flex-1 h-9 rounded-xl text-xs sm:text-sm font-semibold text-white spring-press shadow-xs transition-colors"
        :class="pomodoro.runState === 'running' ? 'bg-apple-gray-800 hover:bg-apple-gray-900' : pomodoro.phaseButtonClass"
        @click="pomodoro.toggle()"
      >
        {{ pomodoro.primaryLabel }}
      </button>
      <button
        type="button"
        class="h-9 px-4 rounded-xl text-xs sm:text-sm font-medium text-apple-gray-600 bg-black/[0.05] hover:bg-black/[0.08] spring-press transition-colors"
        @click="pomodoro.reset()"
      >
        重置
      </button>
    </div>
  </GlassCard>
</template>

<script setup lang="ts">
import { usePomodoroStore } from '@/stores/pomodoro'
import { subjectGridColsClass } from '@/utils/pomodoroSubjects'
import GlassCard from '@/components/common/GlassCard.vue'

const pomodoro = usePomodoroStore()
</script>
