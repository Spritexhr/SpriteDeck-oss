<template>
  <div class="space-y-3">
    <!-- 顶部单行平实工具栏（无硬底边线） -->
    <div class="flex flex-wrap items-center justify-between gap-2.5">
      <!-- 左侧：4 态分段切换 -->
      <div
        class="apple-segmented-container overflow-x-auto no-scrollbar max-w-full min-w-0"
        role="tablist"
        aria-label="错题状态筛选"
      >
        <button
          v-for="tab in tabs"
          :key="tab.value"
          type="button"
          role="tab"
          :aria-selected="activeTab === tab.value"
          class="apple-segmented-btn"
          :class="activeTab === tab.value ? 'apple-segmented-btn-active' : ''"
          @click="emit('change-tab', tab.value)"
        >
          {{ tab.label }}
        </button>
      </div>

      <!-- 右侧：题数 + 筛选浮层按钮 -->
      <div class="flex items-center gap-2.5 ml-auto shrink-0">
        <span class="text-xs text-ink-secondary dark:text-dark-ink-secondary font-mono tabular-nums whitespace-nowrap">
          共 <b class="text-ink-primary dark:text-dark-ink-primary font-semibold">{{ totalCount }}</b> 题
        </span>

        <div class="relative shrink-0">
          <button
            ref="triggerRef"
            type="button"
            class="inline-flex items-center gap-1.5 h-9 px-3 rounded-md text-xs font-medium border transition-colors whitespace-nowrap"
            :class="[
              open || popoverActiveCount > 0
                ? 'bg-accent-subtle dark:bg-accent-dark-subtle border-accent/40 dark:border-accent-dark/50 text-accent dark:text-accent-dark'
                : 'bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset border-border-strong dark:border-dark-border-strong text-ink-primary dark:text-dark-ink-primary',
            ]"
            :aria-expanded="open"
            @click="toggle"
          >
            <SlidersHorizontal class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
            <span>筛选</span>
            <span
              v-if="popoverActiveCount > 0"
              class="inline-flex items-center justify-center min-w-[18px] h-[18px] px-1 rounded bg-surface-card dark:bg-dark-surface-card border border-accent/30 dark:border-accent-dark/40 text-accent dark:text-accent-dark text-xs font-mono tabular-nums font-semibold leading-none"
            >
              {{ popoverActiveCount }}
            </span>
          </button>

          <Teleport to="body">
            <div v-if="open" class="fixed inset-0 z-[90]" @click="close"></div>

            <transition name="filter-pop">
              <div
                v-if="open"
                :style="panelStyle"
                class="fixed z-[100] overflow-y-auto bg-surface-card dark:bg-dark-surface-card rounded-xl border border-border-strong dark:border-dark-border-strong shadow-overlay-light dark:shadow-overlay-dark p-4 space-y-4 text-left"
                role="dialog"
                aria-label="错题筛选"
              >
                <!-- 学科 -->
                <div class="space-y-1.5">
                  <label class="block text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">学科</label>
                  <div class="flex flex-wrap gap-1.5">
                    <button
                      type="button"
                      class="px-2.5 h-8 rounded-md text-xs font-medium border transition-colors"
                      :class="
                        !filters.subject
                          ? 'bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark border-accent/40 dark:border-accent-dark/50 font-semibold'
                          : 'bg-surface-canvas dark:bg-dark-surface-inset hover:bg-surface-inset dark:hover:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary'
                      "
                      @click="onSelectAndSearch('subject', '')"
                    >
                      全部
                    </button>
                    <button
                      v-for="s in subjectsList"
                      :key="s.id"
                      type="button"
                      class="px-2.5 h-8 rounded-md text-xs font-medium border transition-colors"
                      :class="
                        String(filters.subject) === String(s.id)
                          ? 'bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark border-accent/40 dark:border-accent-dark/50 font-semibold'
                          : 'bg-surface-canvas dark:bg-dark-surface-inset hover:bg-surface-inset dark:hover:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary'
                      "
                      @click="onSelectAndSearch('subject', String(filters.subject) === String(s.id) ? '' : String(s.id))"
                    >
                      {{ stripLeadingEmoji(s.name) }}
                    </button>
                  </div>
                </div>

                <!-- 备考周次 -->
                <div class="space-y-1.5">
                  <label class="block text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">备考周次</label>
                  <select
                    :value="filters.week ?? ''"
                    class="apple-select w-full text-xs"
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
                  <label class="block text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">题源分类</label>
                  <select
                    :value="filters.source_category"
                    class="apple-select w-full text-xs"
                    @change="onSelectAndSearch('source_category', ($event.target as HTMLSelectElement).value)"
                  >
                    <option value="">全部题源分类</option>
                    <option v-for="sc in sourceCategoriesList" :key="sc.code" :value="sc.code">
                      {{ stripLeadingEmoji(sc.name) }}
                    </option>
                  </select>
                </div>

                <!-- 错因类型 -->
                <div class="space-y-1.5">
                  <label class="block text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">错因类型</label>
                  <select
                    :value="filters.reason"
                    class="apple-select w-full text-xs"
                    @change="onSelectAndSearch('reason', ($event.target as HTMLSelectElement).value)"
                  >
                    <option value="">全部错因</option>
                    <option v-for="r in errorReasonsList" :key="r.code" :value="r.code">
                      {{ r.name }}
                    </option>
                  </select>
                </div>

                <!-- 掌握度 -->
                <div class="space-y-1.5">
                  <label class="block text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">掌握度</label>
                  <div class="flex flex-wrap gap-1.5">
                    <button
                      type="button"
                      class="px-2.5 h-8 rounded-md text-xs font-medium border transition-colors"
                      :class="
                        !hasValue(filters.mastery)
                          ? 'bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark border-accent/40 dark:border-accent-dark/50 font-semibold'
                          : 'bg-surface-canvas dark:bg-dark-surface-inset hover:bg-surface-inset dark:hover:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary'
                      "
                      @click="onSelectAndSearch('mastery', '')"
                    >
                      全部
                    </button>
                    <button
                      v-for="m in masteryLevelsList"
                      :key="m.level"
                      type="button"
                      class="px-2.5 h-8 rounded-md text-xs font-medium border transition-colors"
                      :class="
                        String(filters.mastery) === String(m.level)
                          ? 'bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark border-accent/40 dark:border-accent-dark/50 font-semibold'
                          : 'bg-surface-canvas dark:bg-dark-surface-inset hover:bg-surface-inset dark:hover:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary'
                      "
                      @click="onSelectAndSearch('mastery', String(filters.mastery) === String(m.level) ? '' : String(m.level))"
                    >
                      {{ stripLeadingEmoji(m.name) }}
                    </button>
                  </div>
                </div>

                <!-- 底部操作 -->
                <div class="flex items-center justify-between gap-2 pt-3 border-t border-border-subtle dark:border-dark-border-subtle">
                  <button
                    type="button"
                    class="text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary transition-colors"
                    @click="resetAll"
                  >
                    重置筛选
                  </button>
                  <button
                    type="button"
                    class="h-8 px-3.5 rounded-md border border-border-strong dark:border-dark-border-strong bg-surface-inset dark:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary hover:bg-border-subtle dark:hover:bg-dark-border-subtle transition-colors"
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
    </div>

    <!-- 已激活条件芯片条 -->
    <div v-if="activeChips.length > 0" class="flex flex-wrap items-center gap-2">
      <button
        v-for="chip in activeChips"
        :key="chip.key"
        type="button"
        class="inline-flex items-center gap-1.5 h-7 px-2.5 rounded-md bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-ink-primary dark:text-dark-ink-primary text-xs font-medium hover:border-border-strong dark:hover:border-dark-border-strong transition-colors"
        :title="`移除筛选：${chip.label}`"
        @click="chip.clear()"
      >
        <span>{{ chip.label }}</span>
        <X class="w-3 h-3 text-ink-muted dark:text-dark-ink-muted shrink-0" :stroke-width="1.75" aria-hidden="true" />
      </button>
      <button
        type="button"
        class="text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary px-1.5 py-1 transition-colors"
        @click="resetAll"
      >
        一键清空
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { SlidersHorizontal, X } from 'lucide-vue-next'
import type { MistakeFilters, MistakeTab } from '@/stores/mistakes'
import type { WeekOption } from '@/types'
import { stripLeadingEmoji } from '@/utils/choiceCheck'
import { useFloatingPopover } from '@/composables/useFloatingPopover'

const props = defineProps<{
  activeTab: MistakeTab
  tabs: Array<{ value: MistakeTab; label: string }>
  filters: MistakeFilters
  totalCount: number
  weeksList: WeekOption[]
  sourceCategoriesList: Array<{ code: string; name: string }>
  subjectsList: Array<{ id: number | string; name: string }>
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
    chips.push({ key: 'search', label: `搜索: "${props.filters.search.trim()}"`, clear: () => emit('clear-search') })
  }
  if (hasValue(props.filters.subject)) {
    const sub = props.subjectsList.find(s => String(s.id) === String(props.filters.subject))
    chips.push({ key: 'subject', label: `学科: ${stripLeadingEmoji(sub ? sub.name : String(props.filters.subject))}`, clear: () => onSelectAndSearch('subject', '') })
  }
  if (hasValue(props.filters.week)) {
    const w = props.weeksList.find(item => String(item.week) === String(props.filters.week))
    chips.push({ key: 'week', label: `周次: ${w ? w.name : `第 ${props.filters.week} 周`}`, clear: () => onSelectAndSearch('week', '') })
  }
  if (hasValue(props.filters.source_category)) {
    const sc = props.sourceCategoriesList.find(item => item.code === props.filters.source_category)
    chips.push({ key: 'source_category', label: `题源: ${stripLeadingEmoji(sc ? sc.name : props.filters.source_category)}`, clear: () => onSelectAndSearch('source_category', '') })
  }
  if (hasValue(props.filters.reason)) {
    const r = props.errorReasonsList.find(item => item.code === props.filters.reason)
    chips.push({ key: 'reason', label: `错因: ${r ? r.name : props.filters.reason}`, clear: () => onSelectAndSearch('reason', '') })
  }
  if (hasValue(props.filters.mastery)) {
    const m = props.masteryLevelsList.find(item => String(item.level) === String(props.filters.mastery))
    chips.push({ key: 'mastery', label: `掌握度: ${stripLeadingEmoji(m ? m.name : String(props.filters.mastery))}`, clear: () => onSelectAndSearch('mastery', '') })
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
  transition: opacity 0.16s ease, transform 0.18s cubic-bezier(0.16, 1, 0.3, 1);
}
.filter-pop-leave-active {
  transition: opacity 0.12s ease, transform 0.14s ease;
}
.filter-pop-enter-from,
.filter-pop-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
</style>
