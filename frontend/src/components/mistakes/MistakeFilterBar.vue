<template>
  <GlassCard padding="sm" class="space-y-3.5">
    <!-- 第一层：关键词搜索输入与全局统计/重置栏 -->
    <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
      <div class="flex items-center gap-2 w-full sm:max-w-lg flex-1">
        <div class="relative flex-1">
          <input
            :value="filters.search"
            @input="onFieldChange('search', ($event.target as HTMLInputElement).value)"
            @keyup.enter="$emit('search')"
            type="text"
            placeholder="搜索错题题干、做题卡点、避坑心得、归类考点..."
            class="apple-input apple-input-search w-full text-xs sm:text-sm"
          />
          <svg class="w-4 h-4 text-apple-gray-400 absolute left-3 top-2.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
          <button
            v-if="filters.search"
            type="button"
            @click="$emit('clear-search')"
            class="absolute right-2.5 top-2.5 text-apple-gray-400 hover:text-apple-gray-600 text-xs p-0.5 spring-press"
            title="清空搜索"
          >
            <svg class="w-3.5 h-3.5" viewBox="0 0 20 20" fill="currentColor">
              <path fill-rule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clip-rule="evenodd" />
            </svg>
          </button>
        </div>
        <button
          type="button"
          @click="$emit('search')"
          class="apple-btn-primary shrink-0"
        >
          查找
        </button>
      </div>

      <!-- 右侧：统计胶囊徽标与重置操作 -->
      <div class="flex items-center justify-between sm:justify-end gap-3 shrink-0">
        <div class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-black/[0.04] text-xs font-medium text-apple-gray-600 select-none">
          <span class="w-1.5 h-1.5 rounded-full bg-apple-blue shrink-0"></span>
          <span>共筛选出 <b class="text-apple-gray-900 font-semibold font-mono">{{ totalCount }}</b> 道错题</span>
        </div>

        <button
          v-if="hasActiveFilters"
          type="button"
          @click="$emit('reset')"
          class="text-xs sm:text-sm text-apple-blue hover:text-apple-blue-hover font-semibold transition-colors spring-press flex items-center gap-1 shrink-0"
          title="一键恢复默认筛选"
        >
          <svg class="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.5">
            <path stroke-linecap="round" stroke-linejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
          </svg>
          <span>重置筛选</span>
        </button>
      </div>
    </div>

    <!-- 第二层：5 大维度筛选网格 -->
    <div class="border-t border-black/[0.06] pt-3">
      <div class="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-5 gap-2.5">
        <div class="relative">
          <select
            :value="filters.week ?? ''"
            @change="onSelectAndSearch('week', ($event.target as HTMLSelectElement).value)"
            class="apple-select text-xs sm:text-sm w-full truncate"
          >
            <option value="">全部备考周次</option>
            <option
              v-for="w in weeksList"
              :key="w.week"
              :value="String(w.week)"
              :title="w.range_display || undefined"
            >
              {{ w.name }}
            </option>
          </select>
        </div>

        <div class="relative">
          <select
            :value="filters.source_category"
            @change="onSelectAndSearch('source_category', ($event.target as HTMLSelectElement).value)"
            class="apple-select text-xs sm:text-sm w-full truncate"
          >
            <option value="">全部题源分类</option>
            <option v-for="sc in sourceCategoriesList" :key="sc.code" :value="sc.code">
              {{ sc.name }}
            </option>
          </select>
        </div>

        <div class="relative">
          <select
            :value="filters.subject"
            @change="onSelectAndSearch('subject', ($event.target as HTMLSelectElement).value)"
            class="apple-select text-xs sm:text-sm w-full truncate"
          >
            <option value="">全部学科</option>
            <option v-for="s in subjectsList" :key="s.id" :value="String(s.id)">
              {{ s.name }}
            </option>
          </select>
        </div>

        <div class="relative">
          <select
            :value="filters.reason"
            @change="onSelectAndSearch('reason', ($event.target as HTMLSelectElement).value)"
            class="apple-select text-xs sm:text-sm w-full truncate"
          >
            <option value="">全部错因</option>
            <option v-for="r in errorReasonsList" :key="r.code" :value="r.code">
              {{ r.name }}
            </option>
          </select>
        </div>

        <div class="relative">
          <select
            :value="filters.mastery ?? ''"
            @change="onSelectAndSearch('mastery', ($event.target as HTMLSelectElement).value)"
            class="apple-select text-xs sm:text-sm w-full truncate"
          >
            <option value="">全部掌握度</option>
            <option v-for="m in masteryLevelsList" :key="m.level" :value="String(m.level)">
              {{ m.name }}
            </option>
          </select>
        </div>
      </div>
    </div>
  </GlassCard>
</template>

<script setup lang="ts">
import type { MistakeFilters } from '@/stores/mistakes'
import type { WeekOption } from '@/types'
import GlassCard from '@/components/common/GlassCard.vue'

defineProps<{
  filters: MistakeFilters
  totalCount: number
  hasActiveFilters: boolean
  weeksList: WeekOption[]
  sourceCategoriesList: Array<{ code: string; name: string }>
  subjectsList: Array<{ id: number; name: string }>
  errorReasonsList: Array<{ code: string; name: string }>
  masteryLevelsList: Array<{ level: number; name: string }>
}>()

const emit = defineEmits<{
  'update-filter': [patch: Partial<MistakeFilters>]
  search: []
  'clear-search': []
  reset: []
}>()

function onFieldChange<K extends keyof MistakeFilters>(key: K, value: MistakeFilters[K]) {
  emit('update-filter', { [key]: value })
}

function onSelectAndSearch<K extends keyof MistakeFilters>(key: K, value: MistakeFilters[K]) {
  emit('update-filter', { [key]: value })
  emit('search')
}
</script>
