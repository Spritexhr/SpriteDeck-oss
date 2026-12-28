<template>
  <div class="relative shrink-0">
    <!-- 筛选触发按钮 -->
    <button
      ref="triggerRef"
      type="button"
      class="inline-flex items-center gap-1.5 h-9 px-3 rounded-md text-xs font-medium border transition-colors whitespace-nowrap"
      :class="[
        open || activeCount > 0
          ? 'bg-accent-subtle dark:bg-accent-dark-subtle border-accent/40 dark:border-accent-dark/50 text-accent dark:text-accent-dark'
          : 'bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset border-border-strong dark:border-dark-border-strong text-ink-primary dark:text-dark-ink-primary',
      ]"
      :aria-expanded="open"
      @click="toggle"
    >
      <SlidersHorizontal class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
      <span>筛选</span>
      <span
        v-if="activeCount > 0"
        class="inline-flex items-center justify-center min-w-[18px] h-[18px] px-1 rounded bg-surface-card dark:bg-dark-surface-card border border-accent/30 dark:border-accent-dark/40 text-accent dark:text-accent-dark text-xs font-mono tabular-nums font-semibold leading-none"
      >
        {{ activeCount }}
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
          aria-label="题目筛选"
        >
          <!-- 所属章节（仅选定学科后出现） -->
          <div v-if="hasSubject && availableChapters.length > 0" class="space-y-1.5">
            <label class="block text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">
              所属章节
            </label>
            <select
              :value="filters.chapter"
              class="apple-select w-full text-xs"
              @change="update('chapter', ($event.target as HTMLSelectElement).value)"
            >
              <option value="">全部章节</option>
              <option v-for="ch in availableChapters" :key="ch.id" :value="String(ch.id)">
                {{ ch.parent_name ? `└ ${ch.name}` : ch.name }}
              </option>
            </select>
          </div>

          <!-- 题型 -->
          <div class="space-y-1.5">
            <label class="block text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">
              题型
            </label>
            <select
              :value="filters.type"
              class="apple-select w-full text-xs"
              @change="update('type', ($event.target as HTMLSelectElement).value)"
            >
              <option value="">全部题型</option>
              <option v-for="t in availableTypes" :key="t.code" :value="t.code">
                {{ t.name }}{{ t.count !== undefined ? ` (${t.count}题)` : '' }}
              </option>
            </select>
          </div>

          <!-- 难度（1-5 星浅底描边点选） -->
          <div class="space-y-1.5">
            <label class="block text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">
              难度
            </label>
            <div class="flex flex-wrap gap-1.5">
              <button
                v-for="lvl in difficultyOptions"
                :key="lvl"
                type="button"
                class="px-2.5 h-8 rounded-md text-xs font-medium border transition-colors"
                :class="
                  String(filters.difficulty) === lvl
                    ? 'bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark border-accent/40 dark:border-accent-dark/50 font-semibold'
                    : 'bg-surface-canvas dark:bg-dark-surface-inset hover:bg-surface-inset dark:hover:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary'
                "
                @click="toggleDifficulty(lvl)"
              >
                {{ lvl }} 星
              </button>
            </div>
          </div>

          <!-- 排序 -->
          <div class="space-y-1.5">
            <label class="block text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">
              排序
            </label>
            <select
              :value="filters.order"
              class="apple-select w-full text-xs"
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
            <label class="block text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">
              配图条件
            </label>
            <div class="flex flex-wrap gap-2">
              <button
                type="button"
                class="px-3 h-8 rounded-md text-xs font-medium border transition-colors"
                :class="
                  filters.has_raw_image
                    ? 'bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark border-accent/40 dark:border-accent-dark/50 font-semibold'
                    : 'bg-surface-canvas dark:bg-dark-surface-inset hover:bg-surface-inset dark:hover:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary'
                "
                @click="update('has_raw_image', !filters.has_raw_image)"
              >
                仅看原卷切片
              </button>
              <button
                type="button"
                class="px-3 h-8 rounded-md text-xs font-medium border transition-colors"
                :class="
                  filters.has_diagram
                    ? 'bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark border-accent/40 dark:border-accent-dark/50 font-semibold'
                    : 'bg-surface-canvas dark:bg-dark-surface-inset hover:bg-surface-inset dark:hover:bg-dark-surface-inset border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary'
                "
                @click="update('has_diagram', !filters.has_diagram)"
              >
                含示意图/流程图
              </button>
            </div>
          </div>

          <!-- 底部操作 -->
          <div class="flex items-center justify-between gap-2 pt-3 border-t border-border-subtle dark:border-dark-border-subtle">
            <button
              type="button"
              class="text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary transition-colors"
              @click="emit('reset-popover')"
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
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { SlidersHorizontal } from 'lucide-vue-next'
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
