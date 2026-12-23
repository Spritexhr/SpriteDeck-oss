<template>
  <!-- 加载骨架 -->
  <div v-if="loading" class="space-y-5">
    <div v-for="g in 2" :key="g" class="space-y-3">
      <div class="h-5 w-36 rounded-lg bg-black/[0.06] animate-pulse"></div>
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3.5">
        <div v-for="i in 3" :key="i" class="h-28 rounded-2xl glass-card animate-pulse"></div>
      </div>
    </div>
  </div>

  <!-- 空态 -->
  <EmptyState
    v-else-if="!activeCategory && sections.length === 0"
    icon="📚"
    title="暂无试卷"
    description="当前学科下暂未收录试卷，可切换至「按题目」视图查看"
  >
    <template #action>
      <AppButton variant="secondary" size="sm" @click="emit('switch-to-questions')">
        切换至按题目浏览
      </AppButton>
    </template>
  </EmptyState>

  <!-- 二级视图：选定合集后展示卷次卡片（长年份序列自动提供年代快筛） -->
  <div v-else-if="activeCategory" class="space-y-4">
    <!-- 顶部摘要与年代快筛条 -->
    <div class="flex flex-wrap items-center justify-between gap-2.5 px-0.5">
      <div class="text-xs sm:text-sm text-apple-gray-500 font-mono">
        <span>{{ activeCategory.papers.length }} 套试卷</span>
        <span class="mx-1.5 text-black/15">·</span>
        <span>{{ activeCategory.total_questions }} 题</span>
        <template v-if="activeCategory.sequence_range">
          <span class="mx-1.5 text-black/15">·</span>
          <span>{{ activeCategory.sequence_range }}</span>
        </template>
      </div>

      <div
        v-if="decadeGroups.length > 1"
        class="apple-segmented-container overflow-x-auto no-scrollbar max-w-full"
        role="tablist"
        aria-label="年代筛选"
      >
        <button
          type="button"
          role="tab"
          :aria-selected="selectedDecade === 'all'"
          class="apple-segmented-btn shrink-0"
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
          class="apple-segmented-btn shrink-0"
          :class="selectedDecade === group.key ? 'apple-segmented-btn-active' : ''"
          @click="selectedDecade = group.key"
        >
          <span>{{ group.short_label }}</span>
          <span class="apple-segmented-badge">{{ group.papers.length }}</span>
        </button>
      </div>
    </div>

    <!-- 按年代分区（长年份序列且未筛选单个年代时） -->
    <div v-if="decadeGroups.length > 1 && selectedDecade === 'all'" class="space-y-5">
      <section v-for="group in decadeGroups" :key="group.key" class="space-y-2.5">
        <div class="flex items-center justify-between gap-2 px-0.5">
          <h3 class="text-xs sm:text-sm font-semibold text-apple-gray-600 font-mono">
            {{ group.label }}
          </h3>
          <span class="text-[11px] text-apple-gray-400 font-mono shrink-0">
            {{ group.papers.length }} 套
          </span>
        </div>

        <div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
          <button
            v-for="paper in group.papers"
            :key="paper.id"
            type="button"
            class="group glass-card rounded-2xl p-3.5 text-left border border-black/[0.06] hover:border-apple-blue/40 spring-hover spring-press transition-all cursor-pointer"
            :class="paper.question_count === 0 ? 'opacity-60' : ''"
            @click="emit('select-paper', paper)"
          >
            <div class="font-mono text-sm sm:text-base font-bold text-apple-gray-900 group-hover:text-apple-blue truncate transition-colors">
              {{ paper.display_sequence }}
            </div>
            <div class="mt-2 flex items-center justify-between text-xs text-apple-gray-500">
              <span class="font-mono">
                {{ paper.question_count > 0 ? `${paper.question_count} 题` : '暂无题目' }}
              </span>
              <span class="text-apple-gray-400 group-hover:text-apple-blue group-hover:translate-x-0.5 transition-all">
                →
              </span>
            </div>
          </button>
        </div>
      </section>
    </div>

    <!-- 单年代筛选结果 / 短合集直接平铺网格 -->
    <div v-else class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
      <button
        v-for="paper in visiblePapers"
        :key="paper.id"
        type="button"
        class="group glass-card rounded-2xl p-3.5 text-left border border-black/[0.06] hover:border-apple-blue/40 spring-hover spring-press transition-all cursor-pointer"
        :class="paper.question_count === 0 ? 'opacity-60' : ''"
        @click="emit('select-paper', paper)"
      >
        <div class="font-mono text-sm sm:text-base font-bold text-apple-gray-900 group-hover:text-apple-blue truncate transition-colors">
          {{ paper.display_sequence }}
        </div>
        <div class="mt-2 flex items-center justify-between text-xs text-apple-gray-500">
          <span class="font-mono">
            {{ paper.question_count > 0 ? `${paper.question_count} 题` : '暂无题目' }}
          </span>
          <span class="text-apple-gray-400 group-hover:text-apple-blue group-hover:translate-x-0.5 transition-all">
            →
          </span>
        </div>
      </button>
    </div>
  </div>

  <!-- 一级视图：按学科分组展示试卷合集卡片 -->
  <div v-else class="space-y-5">
    <section
      v-for="(section, sIdx) in sections"
      :key="section.subject_id"
      class="space-y-2.5"
    >
      <!-- 全部学科模式下显示学科分组标题 -->
      <div
        v-if="!singleSubjectSelected"
        class="flex items-center justify-between gap-2 px-0.5"
      >
        <div class="flex items-center gap-2 min-w-0">
          <span
            class="w-2 h-2 rounded-full shrink-0"
            :style="{ backgroundColor: subjectDotColor(sIdx) }"
          ></span>
          <h2 class="text-sm sm:text-base font-bold text-apple-gray-900 tracking-tight truncate">
            {{ section.subject_name }}
          </h2>
        </div>
        <span class="text-xs text-apple-gray-500 font-mono shrink-0">
          {{ section.categories.length }} 个合集 · {{ section.total_papers }} 套
        </span>
      </div>

      <!-- 试卷合集卡片网格 -->
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3.5">
        <button
          v-for="category in section.categories"
          :key="`${section.subject_id}-${category.category_name}`"
          type="button"
          class="group glass-card rounded-2xl p-3.5 text-left border border-black/[0.06] hover:border-apple-blue/40 spring-hover spring-press transition-all cursor-pointer flex flex-col justify-between gap-2.5"
          @click="emit('select-category', category)"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="flex items-start gap-2.5 min-w-0">
              <span
                class="w-8 h-8 rounded-xl text-white flex items-center justify-center shrink-0 shadow-apple-sm"
                :style="{ backgroundColor: subjectDotColor(sIdx) }"
              >
                <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.9">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2" />
                </svg>
              </span>
              <div class="min-w-0 space-y-0.5">
                <div class="text-sm font-bold text-apple-gray-900 group-hover:text-apple-blue line-clamp-1 transition-colors">
                  {{ category.category_name }}
                </div>
                <div class="text-xs text-apple-gray-500 font-mono truncate">
                  {{ category.sequence_range || '暂无卷次' }}
                </div>
              </div>
            </div>

            <span class="px-2 py-0.5 rounded-lg text-[11px] font-bold font-mono bg-apple-blue/10 text-apple-blue shrink-0">
              {{ category.papers.length }} 套
            </span>
          </div>

          <div class="pt-2 border-t border-black/[0.05] flex items-center justify-between gap-2 text-xs">
            <span class="text-apple-gray-500 font-mono truncate">
              {{ category.total_questions }} 题<template v-if="category.is_year_series && category.latest_sequence"> · 最新 {{ category.latest_sequence }}</template>
            </span>
            <span class="inline-flex items-center gap-1 font-semibold text-apple-gray-500 group-hover:text-apple-blue shrink-0 transition-colors">
              <span>进入选卷</span>
              <span class="group-hover:translate-x-0.5 transition-transform">→</span>
            </span>
          </div>
        </button>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import {
  groupCategoryPapersByDecade,
  type ShelfCategoryGroup,
  type ShelfPaperItem,
  type ShelfSubjectSection,
} from '@/utils/paper'
import EmptyState from '@/components/common/EmptyState.vue'
import AppButton from '@/components/common/AppButton.vue'

const SUBJECT_PALETTE = ['#0071E3', '#0D9488', '#D97706', '#E11D48', '#059669', '#0284C7']

function subjectDotColor(index: number): string {
  return SUBJECT_PALETTE[index % SUBJECT_PALETTE.length]
}

const props = defineProps<{
  sections: ShelfSubjectSection[]
  activeCategory: ShelfCategoryGroup | null
  loading: boolean
  singleSubjectSelected: boolean
}>()

const emit = defineEmits<{
  'select-category': [category: ShelfCategoryGroup]
  'select-paper': [paper: ShelfPaperItem]
  'switch-to-questions': []
}>()

const selectedDecade = ref<string>('all')

watch(
  () => `${props.activeCategory?.subject_id ?? ''}-${props.activeCategory?.category_name ?? ''}`,
  () => {
    selectedDecade.value = 'all'
  },
)

const decadeGroups = computed(() =>
  props.activeCategory ? groupCategoryPapersByDecade(props.activeCategory.papers) : [],
)

const visiblePapers = computed(() => {
  if (!props.activeCategory) return []
  if (decadeGroups.value.length > 1 && selectedDecade.value !== 'all') {
    return decadeGroups.value.find(g => g.key === selectedDecade.value)?.papers || []
  }
  return props.activeCategory.papers
})
</script>
