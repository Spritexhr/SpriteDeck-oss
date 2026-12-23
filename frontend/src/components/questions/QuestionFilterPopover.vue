<template>
  <div class="relative shrink-0">
    <!-- 触发按钮 -->
    <button
      ref="triggerRef"
      type="button"
      class="inline-flex items-center gap-1.5 h-9 px-3 rounded-xl text-xs sm:text-sm font-medium border transition-all spring-press select-none whitespace-nowrap"
      :class="[
        open || activeCount > 0
          ? 'bg-apple-blue/10 border-apple-blue/30 text-apple-blue'
          : 'bg-white/80 hover:bg-white border-black/[0.08] text-apple-gray-700',
      ]"
      :aria-expanded="open"
      @click="toggle"
    >
      <svg class="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
        <path stroke-linecap="round" stroke-linejoin="round" d="M3 4a1 1 0 011-1h16a1 1 0 011 1v2.586a1 1 0 01-.293.707l-6.414 6.414a1 1 0 00-.293.707V17l-4 4v-6.586a1 1 0 00-.293-.707L3.293 7.293A1 1 0 013 6.586V4z" />
      </svg>
      <span>筛选</span>
      <span
        v-if="activeCount > 0"
        class="inline-flex items-center justify-center min-w-[18px] h-[18px] px-1 rounded-full bg-apple-blue text-white text-[10px] font-mono font-bold leading-none"
      >
        {{ activeCount }}
      </span>
    </button>

    <Teleport to="body">
      <!-- 遮罩关闭层 -->
      <div
        v-if="open"
        class="fixed inset-0 z-[90]"
        @click="close"
      ></div>

      <!-- 毛玻璃筛选浮层 -->
      <transition name="filter-pop">
        <div
          v-if="open"
          :style="panelStyle"
          class="fixed z-[100] overflow-y-auto glass-modal rounded-2xl border border-black/[0.08] p-4 space-y-4 text-left"
          role="dialog"
          aria-label="题目筛选"
        >
        <!-- 所属章节（仅选定学科后出现，消灭“先选学科”占位下拉） -->
        <div v-if="hasSubject && availableChapters.length > 0" class="space-y-1.5">
          <label class="block text-xs font-semibold text-apple-gray-600">所属章节</label>
          <select
            :value="filters.chapter"
            class="apple-select w-full text-xs sm:text-sm"
            @change="update('chapter', ($event.target as HTMLSelectElement).value)"
          >
            <option value="">全部章节</option>
            <option v-for="ch in availableChapters" :key="ch.id" :value="String(ch.id)">
              {{ ch.parent_name ? `└─ ${ch.name}` : ch.name }}
            </option>
          </select>
        </div>

        <!-- 题型 -->
        <div class="space-y-1.5">
          <label class="block text-xs font-semibold text-apple-gray-600">题型</label>
          <select
            :value="filters.type"
            class="apple-select w-full text-xs sm:text-sm"
            @change="update('type', ($event.target as HTMLSelectElement).value)"
          >
            <option value="">全部题型</option>
            <option v-for="t in availableTypes" :key="t.code" :value="t.code">
              {{ t.name }}{{ t.count !== undefined ? ` (${t.count}题)` : '' }}
            </option>
          </select>
        </div>

        <!-- 难度（1-5 星胶囊点选） -->
        <div class="space-y-1.5">
          <label class="block text-xs font-semibold text-apple-gray-600">难度</label>
          <div class="flex flex-wrap gap-1.5">
            <button
              v-for="lvl in difficultyOptions"
              :key="lvl"
              type="button"
              class="px-2.5 h-7 rounded-lg text-xs font-medium border transition-all spring-press"
              :class="String(filters.difficulty) === lvl
                ? 'bg-apple-blue text-white border-apple-blue font-semibold'
                : 'bg-white/80 hover:bg-black/[0.04] border-black/[0.08] text-apple-gray-700'"
              @click="toggleDifficulty(lvl)"
            >
              {{ lvl }}星
            </button>
          </div>
        </div>

        <!-- 排序 -->
        <div class="space-y-1.5">
          <label class="block text-xs font-semibold text-apple-gray-600">排序</label>
          <select
            :value="filters.order"
            class="apple-select w-full text-xs sm:text-sm"
            @change="update('order', ($event.target as HTMLSelectElement).value)"
          >
            <option value="-year">版本年由新到旧</option>
            <option value="year_asc">版本年由早到晚</option>
            <option value="difficulty_desc">难度由高到低</option>
            <option value="difficulty_asc">难度由低到高</option>
          </select>
        </div>

        <!-- 配图条件 -->
        <div class="space-y-1.5">
          <label class="block text-xs font-semibold text-apple-gray-600">配图条件</label>
          <div class="flex flex-wrap gap-2">
            <button
              type="button"
              class="px-3 h-7 rounded-lg text-xs font-medium border transition-all spring-press"
              :class="filters.has_raw_image
                ? 'bg-apple-blue/10 text-apple-blue border-apple-blue/30 font-semibold'
                : 'bg-white/80 hover:bg-black/[0.04] border-black/[0.08] text-apple-gray-700'"
              @click="update('has_raw_image', !filters.has_raw_image)"
            >
              仅看原卷切片
            </button>
            <button
              type="button"
              class="px-3 h-7 rounded-lg text-xs font-medium border transition-all spring-press"
              :class="filters.has_diagram
                ? 'bg-apple-blue/10 text-apple-blue border-apple-blue/30 font-semibold'
                : 'bg-white/80 hover:bg-black/[0.04] border-black/[0.08] text-apple-gray-700'"
              @click="update('has_diagram', !filters.has_diagram)"
            >
              含示意图/流程图
            </button>
          </div>
        </div>

        <!-- 底部操作 -->
        <div class="flex items-center justify-between gap-2 pt-2 border-t border-black/[0.06]">
          <button
            type="button"
            class="text-xs font-semibold text-apple-gray-500 hover:text-apple-gray-900 spring-press transition-colors"
            @click="emit('reset-popover')"
          >
            重置筛选
          </button>
          <button
            type="button"
            class="apple-btn-primary apple-btn-sm text-xs px-4"
            @click="close"
          >
            完成
          </button>
        </div>
      </div>
    </transition>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import type { Chapter } from '@/types'
import type { QuestionFilters } from '@/stores/questions'
import { useFloatingPopover } from '@/composables/useFloatingPopover'

const props = defineProps<{
  filters: QuestionFilters
  availableChapters: Chapter[]
  availableTypes: Array<{ code: string; name: string; count?: number }>
  hasSubject: boolean
  activeCount: number
}>()

const emit = defineEmits<{
  'update-filter': [patch: Partial<QuestionFilters>]
  apply: []
  'reset-popover': []
}>()

const triggerRef = ref<HTMLElement | null>(null)
const { open, panelStyle, toggle, close } = useFloatingPopover(triggerRef, { width: 356 })
const difficultyOptions = ['1', '2', '3', '4', '5']

function update<K extends keyof QuestionFilters>(key: K, value: QuestionFilters[K]) {
  emit('update-filter', { [key]: value })
  emit('apply')
}

function toggleDifficulty(level: string) {
  const next = String(props.filters.difficulty) === level ? '' : level
  update('difficulty', next)
}
</script>

<style scoped>
.filter-pop-enter-active {
  transition: opacity 0.16s ease, transform 0.2s cubic-bezier(0.16, 1, 0.3, 1);
}
.filter-pop-leave-active {
  transition: opacity 0.12s ease, transform 0.14s ease;
}
.filter-pop-enter-from,
.filter-pop-leave-to {
  opacity: 0;
  transform: translateY(-6px) scale(0.98);
}
</style>
