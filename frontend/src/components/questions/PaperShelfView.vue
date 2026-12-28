<template>
  <!-- 加载骨架 -->
  <div v-if="loading" class="space-y-5">
    <div v-for="g in 2" :key="g" class="space-y-3">
      <div class="h-5 w-36 rounded bg-surface-inset dark:bg-dark-surface-inset animate-pulse"></div>
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3.5">
        <div
          v-for="i in 3"
          :key="i"
          class="h-28 rounded-[10px] bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle animate-pulse"
        ></div>
      </div>
    </div>
  </div>

  <!-- 空态：平实引导卡片 -->
  <div
    v-else-if="!activeCategory && sections.length === 0"
    class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl px-6 py-12 text-center space-y-4"
  >
    <div class="w-10 h-10 mx-auto rounded-lg bg-surface-inset dark:bg-dark-surface-inset flex items-center justify-center text-ink-secondary dark:text-dark-ink-secondary">
      <BookOpen class="w-5 h-5" :stroke-width="1.5" aria-hidden="true" />
    </div>
    <div class="space-y-1">
      <h2 class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary">试卷架还是空的</h2>
      <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary max-w-md mx-auto">
        前往卡带中心按需装入题库卡带，或通过 AI MCP 同步题目与试卷。
      </p>
    </div>
    <div class="flex flex-wrap items-center justify-center gap-2">
      <button
        type="button"
        class="inline-flex items-center gap-1.5 h-8 px-3.5 rounded-lg bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium transition-colors"
        @click="emit('go-cartridges')"
      >
        <Layers class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
        <span>前往卡带中心</span>
      </button>
      <button
        type="button"
        class="inline-flex items-center h-8 px-3 rounded-lg border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card text-xs font-medium text-ink-primary dark:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
        @click="emit('switch-to-questions')"
      >
        按题目浏览
      </button>
    </div>
  </div>

  <!-- 二级视图：选定合集后展示卷次卡片 -->
  <div v-else-if="activeCategory" class="space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-2.5">
      <div class="flex flex-wrap items-center gap-2 text-xs text-ink-secondary dark:text-dark-ink-secondary font-mono tabular-nums">
        <span>{{ activeCategory.papers.length }} 套试卷</span>
        <span class="text-border-strong dark:text-dark-border-strong">/</span>
        <span>{{ activeCategory.total_questions }} 题</span>
        <template v-if="activeCategory.sequence_range">
          <span class="text-border-strong dark:text-dark-border-strong">/</span>
          <span>{{ activeCategory.sequence_range }}</span>
        </template>
        <span
          class="inline-flex items-center px-2 py-0.5 rounded-md text-xs font-sans font-medium"
          :class="
            activeCategory.is_readonly
              ? 'bg-status-unmounted-bg text-status-unmounted-text dark:bg-dark-status-unmounted-bg dark:text-dark-status-unmounted-text'
              : 'bg-surface-inset text-ink-secondary dark:bg-dark-surface-inset dark:text-dark-ink-secondary'
          "
        >
          {{ activeCategory.is_readonly ? '卡带只读' : '个人' }}
        </span>
      </div>

      <div
        v-if="decadeGroups.length > 1"
        class="apple-segmented-container apple-segmented-sm overflow-x-auto no-scrollbar max-w-full"
        role="tablist"
        aria-label="年代筛选"
      >
        <button
          type="button"
          role="tab"
          :aria-selected="selectedDecade === 'all'"
          class="apple-segmented-btn"
          :class="selectedDecade === 'all' ? 'apple-segmented-btn-active' : ''"
          @click="selectedDecade = 'all'"
        >
          <span>全部</span>
          <span class="apple-segmented-badge">{{ activeCategory.papers.length }}</span>
        </button>
        <button
          v-for="group in decadeGroups"
          :key="group.key"
          type="button"
          role="tab"
          :aria-selected="selectedDecade === group.key"
          class="apple-segmented-btn"
          :class="selectedDecade === group.key ? 'apple-segmented-btn-active' : ''"
          @click="selectedDecade = group.key"
        >
          <span>{{ group.short_label }}</span>
          <span class="apple-segmented-badge">{{ group.papers.length }}</span>
        </button>
      </div>
    </div>

    <!-- 按年代分区 -->
    <div v-if="decadeGroups.length > 1 && selectedDecade === 'all'" class="space-y-5">
      <section v-for="group in decadeGroups" :key="group.key" class="space-y-2.5">
        <div class="flex items-center justify-between gap-2">
          <h3 class="text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary font-mono tabular-nums">
            {{ group.label }}
          </h3>
          <span class="text-xs text-ink-muted dark:text-dark-ink-muted font-mono tabular-nums shrink-0">
            {{ group.papers.length }} 套
          </span>
        </div>

        <div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
          <button
            v-for="paper in group.papers"
            :key="String(paper.id)"
            type="button"
            class="group bg-surface-card dark:bg-dark-surface-card rounded-xl p-4 text-left border border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong transition-colors"
            @click="emit('select-paper', paper)"
          >
            <div class="font-mono tabular-nums text-sm font-semibold text-ink-primary dark:text-dark-ink-primary truncate">
              {{ paper.display_sequence }}
            </div>
            <div class="mt-2 flex items-center justify-between text-xs">
              <span
                class="font-mono tabular-nums"
                :class="paper.question_count > 0 ? 'text-ink-secondary dark:text-dark-ink-secondary' : 'text-ink-muted dark:text-dark-ink-muted'"
              >
                {{ paper.question_count > 0 ? `${paper.question_count} 题` : '暂无题目' }}
              </span>
              <ArrowRight
                class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted group-hover:text-ink-primary dark:group-hover:text-dark-ink-primary shrink-0 transition-colors"
                :stroke-width="1.5"
                aria-hidden="true"
              />
            </div>
          </button>
        </div>
      </section>
    </div>

    <!-- 单年代 / 短合集平铺 -->
    <div v-else class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
      <button
        v-for="paper in visiblePapers"
        :key="String(paper.id)"
        type="button"
        class="group bg-surface-card dark:bg-dark-surface-card rounded-xl p-4 text-left border border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong transition-colors"
        @click="emit('select-paper', paper)"
      >
        <div class="font-mono tabular-nums text-sm font-semibold text-ink-primary dark:text-dark-ink-primary truncate">
          {{ paper.display_sequence }}
        </div>
        <div class="mt-2 flex items-center justify-between text-xs">
          <span
            class="font-mono tabular-nums"
            :class="paper.question_count > 0 ? 'text-ink-secondary dark:text-dark-ink-secondary' : 'text-ink-muted dark:text-dark-ink-muted'"
          >
            {{ paper.question_count > 0 ? `${paper.question_count} 题` : '暂无题目' }}
          </span>
          <ArrowRight
            class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted group-hover:text-ink-primary dark:group-hover:text-dark-ink-primary shrink-0 transition-colors"
            :stroke-width="1.5"
            aria-hidden="true"
          />
        </div>
      </button>
    </div>
  </div>

  <!-- 一级视图：按学科/卡带分组展示试卷合集卡片 -->
  <div v-else class="space-y-6">
    <section
      v-for="section in sections"
      :key="String(section.subject_id)"
      class="space-y-2.5"
    >
      <div v-if="!singleSubjectSelected" class="flex items-center justify-between gap-2">
        <div class="flex items-center gap-2 min-w-0">
          <h2 class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary truncate">
            {{ stripLeadingEmoji(section.subject_name) }}
          </h2>
          <span
            class="px-1.5 py-0.5 rounded-md text-xs font-medium shrink-0"
            :class="
              section.is_readonly
                ? 'bg-status-unmounted-bg text-status-unmounted-text dark:bg-dark-status-unmounted-bg dark:text-dark-status-unmounted-text'
                : 'bg-surface-inset text-ink-secondary dark:bg-dark-surface-inset dark:text-dark-ink-secondary'
            "
          >
            {{ section.is_readonly ? '卡带' : '个人' }}
          </span>
        </div>
        <span class="text-xs text-ink-muted dark:text-dark-ink-muted font-mono tabular-nums shrink-0">
          {{ section.categories.length }} 个合集 · {{ section.total_papers }} 套
        </span>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3.5">
        <button
          v-for="category in section.categories"
          :key="`${section.subject_id}-${category.category_name}`"
          type="button"
          class="group bg-surface-card dark:bg-dark-surface-card rounded-xl p-4 sm:p-5 text-left border border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong transition-colors flex flex-col justify-between gap-3.5"
          @click="emit('select-category', category)"
        >
          <div class="flex items-start justify-between gap-3 min-w-0">
            <div class="flex items-start gap-2.5 min-w-0">
              <span class="w-8 h-8 rounded-md bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary flex items-center justify-center shrink-0">
                <Layers v-if="category.is_readonly" class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
                <BookOpen v-else class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
              </span>
              <div class="min-w-0 space-y-0.5">
                <div class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary truncate">
                  {{ category.category_name }}
                </div>
                <div class="text-xs text-ink-secondary dark:text-dark-ink-secondary font-mono tabular-nums truncate">
                  {{ category.sequence_range || '暂无卷次' }}
                </div>
              </div>
            </div>

            <span class="px-2 py-0.5 rounded text-xs font-mono tabular-nums bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary shrink-0">
              {{ category.papers.length }} 套
            </span>
          </div>

          <div class="pt-2.5 border-t border-border-subtle dark:border-dark-border-subtle flex items-center justify-between gap-2 text-xs">
            <span class="text-ink-secondary dark:text-dark-ink-secondary font-mono tabular-nums truncate">
              {{ category.total_questions }} 题<template v-if="category.is_year_series && category.latest_sequence"> · 最新 {{ category.latest_sequence }}</template>
            </span>
            <span class="inline-flex items-center gap-1 font-medium text-ink-secondary dark:text-dark-ink-secondary group-hover:text-ink-primary dark:group-hover:text-dark-ink-primary shrink-0 transition-colors">
              <span>选卷</span>
              <ArrowRight class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
            </span>
          </div>
        </button>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { ArrowRight, BookOpen, Layers } from 'lucide-vue-next'
import { groupCategoryPapersByDecade } from '@/utils/paper'
import { stripLeadingEmoji } from '@/utils/choiceCheck'
import type {
  CompatShelfCategoryGroup,
  CompatShelfPaperItem,
  CompatShelfSubjectSection,
} from '@/utils/questionShelfCompat'

export type { CompatShelfCategoryGroup, CompatShelfPaperItem, CompatShelfSubjectSection }

const props = defineProps<{
  sections: CompatShelfSubjectSection[]
  activeCategory: CompatShelfCategoryGroup | null
  loading: boolean
  singleSubjectSelected: boolean
}>()

const emit = defineEmits<{
  'select-category': [category: CompatShelfCategoryGroup]
  'select-paper': [paper: CompatShelfPaperItem]
  'switch-to-questions': []
  'go-cartridges': []
}>()

const selectedDecade = ref<string>('all')

watch(
  () => `${props.activeCategory?.subject_id ?? ''}-${props.activeCategory?.category_name ?? ''}`,
  () => {
    selectedDecade.value = 'all'
  }
)

const decadeGroups = computed(() =>
  props.activeCategory ? groupCategoryPapersByDecade(props.activeCategory.papers as any) : []
)

const visiblePapers = computed(() => {
  if (!props.activeCategory) return []
  if (decadeGroups.value.length > 1 && selectedDecade.value !== 'all') {
    return (decadeGroups.value.find(g => g.key === selectedDecade.value)?.papers || []) as CompatShelfPaperItem[]
  }
  return props.activeCategory.papers
})
</script>
