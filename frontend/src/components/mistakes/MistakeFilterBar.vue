<template>
  <div class="space-y-2.5">
    <!-- 极简单行工具栏 -->
    <GlassCard padding="none" class="p-2 sm:p-2.5 flex flex-wrap items-center justify-between gap-2.5">
      <!-- 左侧：精简 4 态分段切换 -->
      <div class="apple-segmented-container overflow-x-auto no-scrollbar max-w-full min-w-0">
        <button
          v-for="tab in tabs"
          :key="tab.value"
          type="button"
          class="apple-segmented-btn shrink-0"
          :class="activeTab === tab.value ? 'apple-segmented-btn-active' : ''"
          @click="emit('change-tab', tab.value)"
        >
          <span>{{ tab.label }}</span>
        </button>
      </div>

      <!-- 右侧：题数 + 筛选浮层按钮 -->
      <div class="flex items-center gap-2.5 ml-auto shrink-0">
        <span class="text-xs text-apple-gray-500 font-mono whitespace-nowrap">
          共 <b class="text-apple-gray-800 font-semibold">{{ totalCount }}</b> 题
        </span>

        <div class="relative shrink-0">
          <button
            ref="triggerRef"
            type="button"
            class="inline-flex items-center gap-1.5 h-9 px-3 rounded-xl text-xs sm:text-sm font-medium border transition-all spring-press select-none whitespace-nowrap"
            :class="[
              open || popoverActiveCount > 0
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
              v-if="popoverActiveCount > 0"
              class="inline-flex items-center justify-center min-w-[18px] h-[18px] px-1 rounded-full bg-apple-blue text-white text-[10px] font-mono font-bold leading-none"
            >
              {{ popoverActiveCount }}
            </span>
          </button>

          <Teleport to="body">
            <!-- 点击外部关闭遮罩 -->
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
                aria-label="错题筛选"
              >
              <!-- 学科胶囊 -->
              <div class="space-y-1.5">
                <label class="block text-xs font-semibold text-apple-gray-600">学科</label>
                <div class="flex flex-wrap gap-1.5">
                  <button
                    type="button"
                    class="px-2.5 h-7 rounded-lg text-xs font-medium border transition-all spring-press"
                    :class="!filters.subject
                      ? 'bg-apple-blue text-white border-apple-blue font-semibold'
                      : 'bg-white/80 hover:bg-black/[0.04] border-black/[0.08] text-apple-gray-700'"
                    @click="onSelectAndSearch('subject', '')"
                  >
                    全部
                  </button>
                  <button
                    v-for="s in subjectsList"
                    :key="s.id"
                    type="button"
                    class="px-2.5 h-7 rounded-lg text-xs font-medium border transition-all spring-press"
                    :class="String(filters.subject) === String(s.id)
                      ? 'bg-apple-blue text-white border-apple-blue font-semibold'
                      : 'bg-white/80 hover:bg-black/[0.04] border-black/[0.08] text-apple-gray-700'"
                    @click="onSelectAndSearch('subject', String(filters.subject) === String(s.id) ? '' : String(s.id))"
                  >
                    {{ s.name }}
                  </button>
                </div>
              </div>

              <!-- 备考周次 -->
              <div class="space-y-1.5">
                <label class="block text-xs font-semibold text-apple-gray-600">备考周次</label>
                <select
                  :value="filters.week ?? ''"
                  class="apple-select w-full text-xs sm:text-sm"
                  @change="onSelectAndSearch('week', ($event.target as HTMLSelectElement).value)"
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

              <!-- 题源分类 -->
              <div class="space-y-1.5">
                <label class="block text-xs font-semibold text-apple-gray-600">题源分类</label>
                <select
                  :value="filters.source_category"
                  class="apple-select w-full text-xs sm:text-sm"
                  @change="onSelectAndSearch('source_category', ($event.target as HTMLSelectElement).value)"
                >
                  <option value="">全部题源分类</option>
                  <option v-for="sc in sourceCategoriesList" :key="sc.code" :value="sc.code">
                    {{ sc.name }}
                  </option>
                </select>
              </div>

              <!-- 错因类型 -->
              <div class="space-y-1.5">
                <label class="block text-xs font-semibold text-apple-gray-600">错因类型</label>
                <select
                  :value="filters.reason"
                  class="apple-select w-full text-xs sm:text-sm"
                  @change="onSelectAndSearch('reason', ($event.target as HTMLSelectElement).value)"
                >
                  <option value="">全部错因</option>
                  <option v-for="r in errorReasonsList" :key="r.code" :value="r.code">
                    {{ r.name }}
                  </option>
                </select>
              </div>

              <!-- 掌握度胶囊 -->
              <div class="space-y-1.5">
                <label class="block text-xs font-semibold text-apple-gray-600">掌握度</label>
                <div class="flex flex-wrap gap-1.5">
                  <button
                    type="button"
                    class="px-2.5 h-7 rounded-lg text-xs font-medium border transition-all spring-press"
                    :class="filters.mastery === '' || filters.mastery === null || filters.mastery === undefined
                      ? 'bg-apple-blue text-white border-apple-blue font-semibold'
                      : 'bg-white/80 hover:bg-black/[0.04] border-black/[0.08] text-apple-gray-700'"
                    @click="onSelectAndSearch('mastery', '')"
                  >
                    全部
                  </button>
                  <button
                    v-for="m in masteryLevelsList"
                    :key="m.level"
                    type="button"
                    class="px-2.5 h-7 rounded-lg text-xs font-medium border transition-all spring-press"
                    :class="String(filters.mastery) === String(m.level)
                      ? 'bg-apple-blue text-white border-apple-blue font-semibold'
                      : 'bg-white/80 hover:bg-black/[0.04] border-black/[0.08] text-apple-gray-700'"
                    @click="onSelectAndSearch('mastery', String(filters.mastery) === String(m.level) ? '' : String(m.level))"
                  >
                    {{ m.name }}
                  </button>
                </div>
              </div>

              <!-- 底部操作 -->
              <div class="flex items-center justify-between gap-2 pt-2 border-t border-black/[0.06]">
                <button
                  type="button"
                  class="text-xs font-semibold text-apple-gray-500 hover:text-apple-gray-900 spring-press transition-colors"
                  @click="resetAll"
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
      </div>
    </GlassCard>

    <!-- 已激活条件芯片条（包含 Spotlight 带入的 search 关键词） -->
    <div
      v-if="activeChips.length > 0"
      class="flex flex-wrap items-center gap-2 px-0.5"
    >
      <button
        v-for="chip in activeChips"
        :key="chip.key"
        type="button"
        class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-apple-blue/10 hover:bg-apple-blue/15 text-apple-blue text-xs font-medium border border-apple-blue/20 spring-press transition-colors"
        :title="`移除筛选：${chip.label}`"
        @click="chip.clear()"
      >
        <span>{{ chip.label }}</span>
        <span class="opacity-70 font-bold leading-none">×</span>
      </button>
      <button
        type="button"
        class="text-xs font-semibold text-apple-gray-500 hover:text-apple-gray-800 px-1.5 py-1 spring-press transition-colors"
        @click="resetAll"
      >
        一键清空
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import type { MistakeFilters, MistakeTab } from '@/stores/mistakes'
import type { WeekOption } from '@/types'
import { useFloatingPopover } from '@/composables/useFloatingPopover'
import GlassCard from '@/components/common/GlassCard.vue'

const props = defineProps<{
  activeTab: MistakeTab
  tabs: Array<{ value: MistakeTab; label: string }>
  filters: MistakeFilters
  totalCount: number
  weeksList: WeekOption[]
  sourceCategoriesList: Array<{ code: string; name: string }>
  subjectsList: Array<{ id: number; name: string }>
  errorReasonsList: Array<{ code: string; name: string }>
  masteryLevelsList: Array<{ level: number; name: string }>
}>()

const emit = defineEmits<{
  'change-tab': [tab: MistakeTab]
  'update-filter': [patch: Partial<MistakeFilters>]
  search: []
  'clear-search': []
  reset: []
}>()

const triggerRef = ref<HTMLElement | null>(null)
const { open, panelStyle, toggle, close } = useFloatingPopover(triggerRef, { width: 376 })

const hasValue = (val: unknown) => val !== '' && val !== null && val !== undefined

const popoverActiveCount = computed(() => {
  let count = 0
  if (hasValue(props.filters.subject)) count += 1
  if (hasValue(props.filters.week)) count += 1
  if (hasValue(props.filters.source_category)) count += 1
  if (hasValue(props.filters.reason)) count += 1
  if (hasValue(props.filters.mastery)) count += 1
  return count
})

const activeChips = computed(() => {
  const chips: Array<{ key: string; label: string; clear: () => void }> = []
  if (props.filters.search && props.filters.search.trim()) {
    chips.push({
      key: 'search',
      label: `搜索: "${props.filters.search.trim()}"`,
      clear: () => emit('clear-search'),
    })
  }
  if (hasValue(props.filters.subject)) {
    const sub = props.subjectsList.find(s => String(s.id) === String(props.filters.subject))
    chips.push({
      key: 'subject',
      label: `学科: ${sub ? sub.name : props.filters.subject}`,
      clear: () => onSelectAndSearch('subject', ''),
    })
  }
  if (hasValue(props.filters.week)) {
    const w = props.weeksList.find(item => String(item.week) === String(props.filters.week))
    chips.push({
      key: 'week',
      label: `周次: ${w ? w.name : `第 ${props.filters.week} 周`}`,
      clear: () => onSelectAndSearch('week', ''),
    })
  }
  if (hasValue(props.filters.source_category)) {
    const sc = props.sourceCategoriesList.find(item => item.code === props.filters.source_category)
    chips.push({
      key: 'source_category',
      label: `题源: ${sc ? sc.name : props.filters.source_category}`,
      clear: () => onSelectAndSearch('source_category', ''),
    })
  }
  if (hasValue(props.filters.reason)) {
    const r = props.errorReasonsList.find(item => item.code === props.filters.reason)
    chips.push({
      key: 'reason',
      label: `错因: ${r ? r.name : props.filters.reason}`,
      clear: () => onSelectAndSearch('reason', ''),
    })
  }
  if (hasValue(props.filters.mastery)) {
    const m = props.masteryLevelsList.find(item => String(item.level) === String(props.filters.mastery))
    chips.push({
      key: 'mastery',
      label: `掌握度: ${m ? m.name : props.filters.mastery}`,
      clear: () => onSelectAndSearch('mastery', ''),
    })
  }
  return chips
})

function onSelectAndSearch<K extends keyof MistakeFilters>(key: K, value: MistakeFilters[K]) {
  emit('update-filter', { [key]: value })
  emit('search')
}

function resetAll() {
  emit('reset')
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
