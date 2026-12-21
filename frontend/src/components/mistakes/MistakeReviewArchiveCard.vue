<template>
  <GlassCard padding="sm" class="space-y-4 text-xs sm:text-sm">
    <div class="flex items-center justify-between border-b border-black/[0.05] pb-2.5">
      <h4 class="font-bold text-sm text-apple-gray-900 tracking-tight flex items-center gap-2">
        <span class="w-2 h-2 rounded-full bg-emerald-500"></span>
        周度复盘攻坚档案
      </h4>
      <div class="flex items-center gap-2 text-xs font-mono">
        <span class="px-2 py-0.5 rounded-md bg-indigo-500/10 text-apple-indigo font-semibold">
          {{ mistake.week_label || '周度错题' }}
        </span>
        <span class="text-apple-gray-400">#{{ mistake.id }}</span>
      </div>
    </div>

    <!-- 掌握度阶梯选择器 -->
    <div class="space-y-2">
      <div class="flex items-center justify-between">
        <span class="text-xs text-apple-gray-500 font-medium">当前掌握程度:</span>
        <span class="text-xs font-bold text-apple-gray-900">{{ mistake.mastery_level_display }}</span>
      </div>
      <div class="grid grid-cols-4 gap-1.5">
        <button
          v-for="lvl in MASTERY_OPTIONS"
          :key="lvl.level"
          type="button"
          @click="$emit('update-mastery', lvl.level)"
          class="px-2 py-1.5 rounded-xl text-xs font-semibold text-center transition-all spring-press border"
          :class="mistake.mastery_level === lvl.level ? lvl.activeClass : 'bg-black/[0.02] border-black/[0.05] text-apple-gray-600 hover:bg-black/[0.05]'"
        >
          {{ lvl.shortLabel }}
        </button>
      </div>
    </div>

    <!-- 复习统计数据流 -->
    <div class="grid grid-cols-2 gap-3 pt-2 border-t border-black/[0.05]">
      <div class="p-2.5 rounded-xl bg-black/[0.02] border border-black/[0.04]">
        <span class="text-[11px] text-apple-gray-500 block">累计做错次数</span>
        <span class="text-base font-bold text-rose-600 font-mono">{{ mistake.error_count }} 次</span>
      </div>
      <div class="p-2.5 rounded-xl bg-black/[0.02] border border-black/[0.04]">
        <span class="text-[11px] text-apple-gray-500 block">累计复习次数</span>
        <span class="text-base font-bold text-apple-blue font-mono">{{ mistake.review_count }} 次</span>
      </div>
      <div class="p-2.5 rounded-xl bg-black/[0.02] border border-black/[0.04]">
        <span class="text-[11px] text-apple-gray-500 block">最近复盘时间</span>
        <span class="text-xs font-semibold text-apple-gray-800 font-mono">{{ mistake.last_reviewed_at || '尚未打卡' }}</span>
      </div>
      <div class="p-2.5 rounded-xl bg-black/[0.02] border border-black/[0.04]">
        <span class="text-[11px] text-apple-gray-500 block">推荐复查 (周末复盘)</span>
        <span class="text-xs font-semibold text-apple-indigo font-mono">{{ mistake.next_review_at || '待周末复查' }}</span>
      </div>
    </div>

    <!-- 周末复盘打卡按钮区 -->
    <div class="pt-2 border-t border-black/[0.05] space-y-2">
      <span class="text-[11px] text-apple-gray-500 block font-medium">周末复盘打卡:</span>
      <div class="grid grid-cols-2 gap-2">
        <button
          type="button"
          @click="$emit('review', true)"
          :disabled="reviewing"
          class="apple-btn-primary text-xs !py-2 flex items-center justify-center gap-1.5"
        >
          <svg class="w-3.5 h-3.5" viewBox="0 0 20 20" fill="currentColor">
            <path fill-rule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clip-rule="evenodd" />
          </svg>
          <span>已掌握 (+1星并排期周末)</span>
        </button>
        <button
          type="button"
          @click="$emit('review', false)"
          :disabled="reviewing"
          class="apple-btn-secondary text-xs !py-2 flex items-center justify-center gap-1.5"
        >
          <svg class="w-3.5 h-3.5 text-amber-600" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
          </svg>
          <span>仍反复 (保留星级)</span>
        </button>
      </div>
    </div>
  </GlassCard>
</template>

<script setup lang="ts">
import type { MistakeRecord } from '@/types'
import GlassCard from '@/components/common/GlassCard.vue'

defineProps<{
  mistake: MistakeRecord
  reviewing: boolean
}>()

defineEmits<{
  'update-mastery': [level: number]
  review: [mastered: boolean]
}>()

const MASTERY_OPTIONS = [
  { level: 0, shortLabel: '0星 重做', activeClass: 'bg-rose-500/15 border-rose-500/40 text-apple-red' },
  { level: 1, shortLabel: '1星 易反复', activeClass: 'bg-amber-500/15 border-amber-500/40 text-amber-700' },
  { level: 2, shortLabel: '2星 基本掌握', activeClass: 'bg-blue-500/15 border-blue-500/40 text-apple-blue' },
  { level: 3, shortLabel: '3星 彻底攻克', activeClass: 'bg-emerald-500/15 border-emerald-500/40 text-apple-green' },
]
</script>
