<template>
  <div class="max-w-6xl mx-auto space-y-5">
    <!-- 左对齐页头 + 整卷刷题态右侧工具组 -->
    <PageHeader
      :title="
        isPaperMode
          ? paperHeadingLabel
          : isCategoryMode && activeShelfCategory
            ? activeShelfCategory.category_name
            : '题库试卷'
      "
      :subtitle="
        !isPaperMode && !isCategoryMode
          ? '按学科归档个人与卡带试卷，支持按试卷或按题目切换刷题'
          : ''
      "
    >
      <template v-if="isPaperMode || (isCategoryMode && activeShelfCategory)" #prefix>
        <!-- 整卷刷题态面包屑 -->
        <nav v-if="isPaperMode" aria-label="试卷路径" class="flex flex-wrap items-center gap-1.5 text-xs text-ink-secondary dark:text-dark-ink-secondary">
          <button
            type="button"
            class="inline-flex items-center gap-1 hover:text-ink-primary dark:hover:text-dark-ink-primary transition-colors"
            @click="backToShelf"
          >
            <ChevronLeft class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
            <span>题库试卷</span>
          </button>
          <span class="text-border-strong dark:text-dark-border-strong">/</span>
          <button
            type="button"
            class="truncate max-w-[200px] hover:text-ink-primary dark:hover:text-dark-ink-primary transition-colors"
            @click="backToCategory"
          >
            {{ filters.paper_category }}
          </button>
        </nav>

        <!-- 二级合集选卷态面包屑 -->
        <nav v-else-if="isCategoryMode && activeShelfCategory" aria-label="合集路径" class="flex flex-wrap items-center gap-1.5 text-xs text-ink-secondary dark:text-dark-ink-secondary">
          <button
            type="button"
            class="inline-flex items-center gap-1 hover:text-ink-primary dark:hover:text-dark-ink-primary transition-colors"
            @click="backToCategories"
          >
            <ChevronLeft class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
            <span>题库试卷</span>
          </button>
          <span class="text-border-strong dark:text-dark-border-strong">/</span>
          <button
            type="button"
            class="truncate max-w-[180px] hover:text-ink-primary dark:hover:text-dark-ink-primary transition-colors"
            @click="backToSubjectCategories(activeShelfCategory.subject_id)"
          >
            {{ stripLeadingEmoji(activeShelfCategory.subject_name) }}
          </button>
        </nav>
      </template>

      <template v-if="isPaperMode && !loading" #badge>
        <span class="text-xs font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted whitespace-nowrap shrink-0">
          共 {{ totalCount }} 题
        </span>
      </template>

      <!-- 整卷刷题态右侧工具组：切换卷次 + 筛选 + 刷新（与标题同行对齐，避免标题下方重复下拉） -->
      <template v-if="isPaperMode" #actions>
        <label
          v-if="availableSequences.length > 1"
          class="inline-flex items-center gap-2 text-xs text-ink-secondary dark:text-dark-ink-secondary"
        >
          <span class="hidden sm:inline text-ink-muted dark:text-dark-ink-muted whitespace-nowrap">切换卷次</span>
          <select
            :value="filters.paper_sequence"
            class="apple-select text-xs font-mono h-9"
            aria-label="切换卷次"
            @change="onQuickSequenceChange(($event.target as HTMLSelectElement).value)"
          >
            <option
              v-for="paper in availableSequences"
              :key="String(paper.id)"
              :value="paper.sequence"
            >
              {{ sequenceOptionLabel(filters.paper_category, paper.sequence) }} ({{ paper.question_count }}题)
            </option>
          </select>
        </label>
        <QuestionFilterPopover
          :filters="filters"
          :available-chapters="availableChapters"
          :available-types="availableTypes"
          :has-subject="Boolean(filters.subject)"
          :active-count="popoverActiveCount"
          @update-filter="onUpdateFilter"
          @apply="handleSearch"
          @reset-popover="resetPopoverFilters"
        />
        <button
          type="button"
          class="w-9 h-9 inline-flex items-center justify-center rounded-md bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset border border-border-strong dark:border-dark-border-strong text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary transition-colors shrink-0"
          title="刷新题目数据"
          aria-label="刷新"
          @click="refreshData"
        >
          <RefreshCw class="w-4 h-4" :class="loading ? 'animate-spin' : ''" :stroke-width="1.5" aria-hidden="true" />
        </button>
      </template>
    </PageHeader>

    <!-- 暖纸单行筛选工具栏（非整卷刷题态） -->
    <div v-if="!isPaperMode" class="flex flex-wrap items-center justify-between gap-2.5">
      <!-- 左侧：同科合集快切或学科分段 -->
      <div v-if="isCategoryMode && activeShelfCategory" class="flex flex-wrap items-center gap-2 min-w-0">
        <select
          v-if="siblingShelfCategories.length > 1"
          :value="activeShelfCategory.category_name"
          class="apple-select text-xs h-9"
          aria-label="切换同科合集"
          @change="onQuickCategoryChange(($event.target as HTMLSelectElement).value)"
        >
          <option
            v-for="cat in siblingShelfCategories"
            :key="cat.category_name"
            :value="cat.category_name"
          >
            {{ cat.category_name }} ({{ cat.papers.length }}套)
          </option>
        </select>
      </div>

      <div
        v-else
        class="apple-segmented-container overflow-x-auto no-scrollbar max-w-full min-w-0"
        role="tablist"
        aria-label="学科筛选"
      >
        <button
          type="button"
          role="tab"
          :aria-selected="String(filters.subject) === ''"
          class="apple-segmented-btn"
          :class="String(filters.subject) === '' ? 'apple-segmented-btn-active' : ''"
          @click="selectSubject('')"
        >
          全部
        </button>
        <button
          v-for="s in subjectsList"
          :key="String(s.id)"
          type="button"
          role="tab"
          :aria-selected="String(filters.subject) === String(s.id)"
          class="apple-segmented-btn"
          :class="String(filters.subject) === String(s.id) ? 'apple-segmented-btn-active' : ''"
          @click="selectSubject(String(s.id))"
        >
          {{ stripLeadingEmoji(s.name) }}
        </button>
      </div>

      <!-- 右侧：浏览模式切换 + 计数 + 筛选 + 刷新 -->
      <div class="flex items-center gap-2 ml-auto shrink-0">
        <div
          v-if="!isPaperMode"
          class="apple-segmented-container shrink-0"
          role="tablist"
          aria-label="浏览模式"
        >
          <button
            type="button"
            role="tab"
            :aria-selected="viewMode === 'shelf'"
            class="apple-segmented-btn"
            :class="viewMode === 'shelf' ? 'apple-segmented-btn-active' : ''"
            @click="switchViewMode('shelf')"
          >
            按试卷
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="viewMode === 'questions'"
            class="apple-segmented-btn"
            :class="viewMode === 'questions' ? 'apple-segmented-btn-active' : ''"
            @click="switchViewMode('questions')"
          >
            按题目
          </button>
        </div>

        <template v-if="showQuestionsStream">
          <span v-if="!isPaperMode && !loading" class="text-xs text-ink-secondary dark:text-dark-ink-secondary font-mono tabular-nums whitespace-nowrap hidden md:inline">
            {{ totalCount }} 题
          </span>
          <QuestionFilterPopover
            :filters="filters"
            :available-chapters="availableChapters"
            :available-types="availableTypes"
            :has-subject="Boolean(filters.subject)"
            :active-count="popoverActiveCount"
            @update-filter="onUpdateFilter"
            @apply="handleSearch"
            @reset-popover="resetPopoverFilters"
          />
          <button
            type="button"
            class="w-9 h-9 inline-flex items-center justify-center rounded-md bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset border border-border-strong dark:border-dark-border-strong text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary transition-colors shrink-0"
            title="刷新题目数据"
            aria-label="刷新"
            @click="refreshData"
          >
            <RefreshCw class="w-4 h-4" :class="loading ? 'animate-spin' : ''" :stroke-width="1.5" aria-hidden="true" />
          </button>
        </template>
      </div>
    </div>

    <!-- 已激活条件芯片条 -->
    <div v-if="showQuestionsStream && activeChips.length > 0" class="flex flex-wrap items-center gap-2">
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
        @click="resetPopoverAndSearch"
      >
        清空筛选
      </button>
    </div>

    <!-- 视图 1：试卷架 -->
    <PaperShelfView
      v-if="!showQuestionsStream"
      :sections="shelfSections"
      :active-category="activeShelfCategory"
      :loading="metaLoading"
      :single-subject-selected="Boolean(filters.subject)"
      @select-category="openCategory"
      @select-paper="openPaper"
      @switch-to-questions="switchViewMode('questions')"
      @go-cartridges="goToCartridges"
    />

    <!-- 视图 2：Claude 暖纸独立卡片流 -->
    <template v-else>
      <div v-if="loading" class="space-y-3.5">
        <div
          v-for="i in 4"
          :key="i"
          class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl p-5 sm:p-6 space-y-3 animate-pulse"
        >
          <div class="h-4 w-48 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
          <div class="h-4 w-full max-w-2xl rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
          <div class="h-4 w-3/4 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
        </div>
      </div>

      <div
        v-else-if="questions.length === 0"
        class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl px-6 py-12 text-center space-y-4"
      >
        <div class="w-10 h-10 mx-auto rounded-lg bg-surface-inset dark:bg-dark-surface-inset flex items-center justify-center text-ink-secondary dark:text-dark-ink-secondary">
          <Search class="w-5 h-5" :stroke-width="1.5" aria-hidden="true" />
        </div>
        <div class="space-y-1">
          <h2 class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary">
            {{ hasActiveFilters ? '未找到符合条件的题目' : '题库还是空的' }}
          </h2>
          <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary">
            {{ hasActiveFilters ? '尝试调整搜索词或清空筛选条件。' : '前往卡带中心装入题库卡带，或通过 AI MCP 同步题目数据。' }}
          </p>
        </div>
        <div class="flex flex-wrap items-center justify-center gap-2">
          <button
            v-if="hasActiveFilters"
            type="button"
            class="h-8 px-3 rounded-lg border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary transition-colors"
            @click="resetFilters"
          >
            清空筛选条件
          </button>
          <button
            type="button"
            class="h-8 px-3 rounded-lg border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary transition-colors"
            @click="goToCartridges"
          >
            前往卡带中心
          </button>
        </div>
      </div>

      <section
        v-else
        aria-label="题目列表"
        class="space-y-3.5"
      >
        <QuestionListCard
          v-for="q in questions"
          :key="String((q as any).ref_id || q.id)"
          :question="q"
          :highlighted="String(highlightedCardId ?? '') === String((q as any).ref_id || q.id)"
          :answer-expanded="Boolean(expandedAnswers[String((q as any).ref_id || q.id)])"
          :in-paper-mode="isPaperMode"
          @navigate-detail="navigateToDetail"
          @toggle-answer="toggleAnswerPreview"
          @preview-image="(url, title) => lightbox.open(url, title)"
        />
      </section>

      <PaginationBar
        :page="currentPage"
        :total-pages="totalPages"
        :total="totalCount"
        @change="changePage"
      />
    </template>

    <!-- 全站统一大图灯箱 -->
    <ImageLightbox :lightbox="lightbox" />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, nextTick, watch } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import { ChevronLeft, RefreshCw, Search, X } from 'lucide-vue-next'
import { api } from '@/api/client'
import { useQuestionsStore, type QuestionFilters } from '@/stores/questions'
import { useCartridgesStore } from '@/stores/cartridges'
import { compareSequence, sequenceOptionLabel } from '@/utils/paper'
import { stripLeadingEmoji } from '@/utils/choiceCheck'
import {
  ORDER_LABELS,
  findShelfCategoryCompat,
  groupPapersCompat,
  type CompatShelfCategoryGroup,
  type CompatShelfPaperItem,
} from '@/utils/questionShelfCompat'
import { useImageLightbox } from '@/composables/useImageLightbox'
import PageHeader from '@/components/common/PageHeader.vue'
import PaginationBar from '@/components/common/PaginationBar.vue'
import ImageLightbox from '@/components/common/ImageLightbox.vue'
import PaperShelfView from '@/components/questions/PaperShelfView.vue'
import QuestionFilterPopover from '@/components/questions/QuestionFilterPopover.vue'
import QuestionListCard from '@/components/questions/QuestionListCard.vue'

const route = useRoute()
const router = useRouter()
const store = useQuestionsStore()
const cartridgesStore = useCartridgesStore()
const lightbox = useImageLightbox()

const metaLoading = ref(!store.isMetaLoaded)
const loading = ref(true)
const highlightedCardId = ref<string | number | null>(null)
const expandedAnswers = reactive<Record<string, boolean>>({})
const shelfReturnSubject = ref<string | null>(null)
let isSyncingUrl = false

const filters = store.filters
const viewMode = computed(() => store.viewMode)
const currentPage = computed({
  get: () => store.currentPage,
  set: (val: number) => {
    store.currentPage = val
  },
})
const totalPages = computed(() => store.totalPages)
const totalCount = computed(() => store.totalCount)
const questions = computed(() => store.questions)

const subjectsList = computed(() => store.subjectsList)
const allChaptersList = computed(() => store.allChaptersList)
const papersList = computed(() => store.papersList)
const typesList = computed(() => store.typesList)

const isPaperMode = computed(() =>
  Boolean(filters.subject && filters.paper_category && filters.paper_sequence)
)

const paperHeadingLabel = computed(() => {
  const seq = sequenceOptionLabel(filters.paper_category, filters.paper_sequence)
  const cat = String(filters.paper_category || '').trim()
  if (!cat) return seq
  if (!seq) return cat
  return `${cat} · ${seq}`
})

const showQuestionsStream = computed(() => isPaperMode.value || viewMode.value === 'questions')

const hasActiveFilters = computed(() =>
  Boolean(
    filters.search.trim() ||
      filters.subject ||
      filters.chapter ||
      filters.paper_category ||
      filters.type ||
      filters.difficulty ||
      filters.has_raw_image ||
      filters.has_diagram
  )
)

const allShelfSections = computed(() => groupPapersCompat(papersList.value, subjectsList.value, ''))
const shelfSections = computed(() => groupPapersCompat(papersList.value, subjectsList.value, filters.subject))

const activeShelfCategory = computed(() => {
  if (showQuestionsStream.value || !filters.paper_category) return null
  return findShelfCategoryCompat(allShelfSections.value, filters.subject, filters.paper_category)
})

const isCategoryMode = computed(() => !showQuestionsStream.value && Boolean(activeShelfCategory.value))

const siblingShelfCategories = computed(() => {
  if (!activeShelfCategory.value) return []
  return (
    allShelfSections.value.find(s => String(s.subject_id) === String(activeShelfCategory.value!.subject_id))
      ?.categories || []
  )
})

const availableChapters = computed(() => {
  if (!filters.subject) return allChaptersList.value
  const subKey = String(filters.subject)
  return allChaptersList.value.filter(c => String(c.subject_id) === subKey)
})

const subjectPapers = computed(() => {
  if (!filters.subject) return []
  const subKey = String(filters.subject)
  return papersList.value.filter(paper => String(paper.subject_id) === subKey)
})

const availableSequences = computed(() => {
  if (!filters.paper_category) return []
  return subjectPapers.value
    .filter(paper => paper.category_name === filters.paper_category)
    .slice()
    .sort((left, right) => compareSequence(left.sequence, right.sequence))
})

const availableTypes = computed(() => {
  if (!filters.subject) {
    const map = new Map<string, { code: string; name: string; count: number }>()
    for (const t of typesList.value) {
      if (map.has(t.code)) {
        map.get(t.code)!.count += t.count || 0
      } else {
        map.set(t.code, { code: t.code, name: t.name, count: t.count || 0 })
      }
    }
    return Array.from(map.values())
  }
  const subKey = String(filters.subject)
  return typesList.value.filter(t => String(t.subject_id) === subKey)
})

const popoverActiveCount = computed(() => {
  let count = 0
  if (filters.chapter) count += 1
  if (filters.type) count += 1
  if (filters.difficulty) count += 1
  if (filters.order && filters.order !== '-year') count += 1
  if (filters.has_raw_image) count += 1
  if (filters.has_diagram) count += 1
  return count
})

const activeChips = computed(() => {
  const chips: Array<{ key: string; label: string; clear: () => void }> = []
  if (!isPaperMode.value && filters.paper_category) {
    chips.push({ key: 'paper_category', label: `合集: ${filters.paper_category}`, clear: () => { filters.paper_category = ''; handleSearch() } })
  }
  if (filters.search && filters.search.trim()) {
    chips.push({ key: 'search', label: `搜索: "${filters.search.trim()}"`, clear: () => { filters.search = ''; handleSearch() } })
  }
  if (filters.chapter) {
    const ch = availableChapters.value.find(c => String(c.id) === String(filters.chapter))
    chips.push({ key: 'chapter', label: `章节: ${ch ? ch.name : filters.chapter}`, clear: () => { filters.chapter = ''; handleSearch() } })
  }
  if (filters.type) {
    const t = availableTypes.value.find(item => item.code === filters.type)
    chips.push({ key: 'type', label: `题型: ${t ? t.name : filters.type}`, clear: () => { filters.type = ''; handleSearch() } })
  }
  if (filters.difficulty) {
    chips.push({ key: 'difficulty', label: `难度: ${filters.difficulty} 星`, clear: () => { filters.difficulty = ''; handleSearch() } })
  }
  if (filters.order && filters.order !== '-year') {
    chips.push({ key: 'order', label: `排序: ${ORDER_LABELS[filters.order] || filters.order}`, clear: () => { filters.order = '-year'; handleSearch() } })
  }
  if (filters.has_raw_image) {
    chips.push({ key: 'has_raw_image', label: '仅看原卷切片', clear: () => { filters.has_raw_image = false; handleSearch() } })
  }
  if (filters.has_diagram) {
    chips.push({ key: 'has_diagram', label: '含示意图/流程图', clear: () => { filters.has_diagram = false; handleSearch() } })
  }
  return chips
})

function goToCartridges() {
  router.push('/cartridges')
}

function toggleAnswerPreview(refId: string) {
  expandedAnswers[refId] = !expandedAnswers[refId]
}

function clearExpandedAnswers() {
  for (const key of Object.keys(expandedAnswers)) delete expandedAnswers[key]
}

function onUpdateFilter(patch: Partial<QuestionFilters>) {
  Object.assign(filters, patch)
  store.persistState()
}

function getMainContainer(): HTMLElement | null {
  return document.getElementById('main-scroll-container') || document.querySelector('main')
}

function saveScrollPosition() {
  const container = getMainContainer()
  if (container) store.setScrollPosition(container.scrollTop)
}

function navigateToDetail(refId: string | number) {
  saveScrollPosition()
  store.setLastViewedId(refId)
  const detailQuery: Record<string, any> = {}
  if (route.query.from) detailQuery.from = route.query.from
  if (route.query.subject) detailQuery.subject = route.query.subject
  if (route.query.chapter) detailQuery.chapter = route.query.chapter
  if (route.query.kp) detailQuery.kp = route.query.kp
  router.push({
    path: `/questions/${refId}`,
    query: Object.keys(detailQuery).length > 0 ? detailQuery : undefined,
  })
}

onBeforeRouteLeave(() => {
  saveScrollPosition()
})

function hasQuestionLevelQuery(q: Record<string, any>): boolean {
  return Boolean(
    q.paper_sequence || q.search || q.chapter || q.type || q.difficulty ||
    q.has_raw_image || q.has_diagram || q.page || q.mode === 'questions'
  )
}

function syncUrlQuery(historyMode: 'replace' | 'push' = 'replace') {
  const query: Record<string, string> = {}
  if (filters.subject) query.subject = String(filters.subject)
  if (filters.paper_category) query.paper_category = String(filters.paper_category)
  if (showQuestionsStream.value) {
    if (!isPaperMode.value && viewMode.value === 'questions') query.mode = 'questions'
    if (filters.search && filters.search.trim()) query.search = filters.search.trim()
    if (filters.chapter) query.chapter = String(filters.chapter)
    if (filters.paper_sequence) query.paper_sequence = String(filters.paper_sequence)
    if (filters.type) query.type = String(filters.type)
    if (filters.difficulty) query.difficulty = String(filters.difficulty)
    if (filters.order && filters.order !== '-year') query.order = String(filters.order)
    if (filters.has_raw_image) query.has_raw_image = '1'
    if (filters.has_diagram) query.has_diagram = '1'
    if (currentPage.value > 1) query.page = String(currentPage.value)
  }

  const currentQuery = route.query
  const isSame =
    Object.keys(query).length === Object.keys(currentQuery).length &&
    Object.keys(query).every(key => String(query[key]) === String(currentQuery[key]))

  if (!isSame) {
    isSyncingUrl = true
    const nav = historyMode === 'push' ? router.push({ query }) : router.replace({ query })
    nav.catch(() => {}).finally(() => {
      nextTick(() => {
        isSyncingUrl = false
      })
    })
  }
}

function loadFiltersFromRouteQuery(): boolean {
  const q = route.query
  let matched = false
  if (q.search !== undefined) { filters.search = String(q.search); matched = true }
  if (q.subject !== undefined) { filters.subject = String(q.subject); matched = true }
  if (q.chapter !== undefined) { filters.chapter = String(q.chapter); matched = true }
  if (q.paper_category !== undefined) { filters.paper_category = String(q.paper_category); matched = true }
  if (q.paper_sequence !== undefined) { filters.paper_sequence = String(q.paper_sequence); matched = true }
  if (q.type !== undefined) { filters.type = String(q.type); matched = true }
  if (q.difficulty !== undefined) { filters.difficulty = String(q.difficulty); matched = true }
  if (q.order !== undefined) { filters.order = String(q.order); matched = true }
  if (q.has_raw_image !== undefined) { filters.has_raw_image = q.has_raw_image === '1' || q.has_raw_image === 'true'; matched = true }
  if (q.has_diagram !== undefined) { filters.has_diagram = q.has_diagram === '1' || q.has_diagram === 'true'; matched = true }
  if (q.page !== undefined) {
    const p = parseInt(String(q.page), 10)
    if (!isNaN(p) && p > 0) {
      currentPage.value = p
      matched = true
    }
  }
  return matched
}

function restoreScrollPosition() {
  const targetScroll = store.scrollTop
  const lastId = store.lastViewedQuestionId
  if (lastId) {
    highlightedCardId.value = lastId
    setTimeout(() => {
      if (highlightedCardId.value === lastId) highlightedCardId.value = null
    }, 2500)
  }
  if (targetScroll <= 0 && !lastId) return

  const applyScroll = () => {
    const container = getMainContainer()
    if (!container) return
    if (targetScroll > 0) container.scrollTop = targetScroll
    if (lastId) {
      const card = document.getElementById(`question-card-${lastId}`)
      if (card) {
        const rect = card.getBoundingClientRect()
        const containerRect = container.getBoundingClientRect()
        if (rect.top < containerRect.top || rect.bottom > containerRect.bottom) {
          card.scrollIntoView({ block: 'center', behavior: 'smooth' })
        }
      }
    }
  }
  nextTick(applyScroll)
  setTimeout(applyScroll, 80)
  setTimeout(applyScroll, 280)
}

async function fetchMeta(force = false) {
  if (!force && store.isMetaLoaded) {
    metaLoading.value = false
    return
  }
  try {
    metaLoading.value = true
    const meta = await api.getMeta(cartridgesStore.scopeQueryParams)
    store.setMetaData(meta)
    if (filters.subject && !meta.subjects.some(s => String(s.id) === String(filters.subject))) {
      filters.subject = ''
      filters.chapter = ''
      filters.paper_category = ''
      filters.paper_sequence = ''
      store.persistState()
    }
  } catch (e) {
    console.error('Failed to load filter metadata:', e)
  } finally {
    metaLoading.value = false
  }
}

async function fetchQuestions(page = 1, scrollToTop = false) {
  try {
    loading.value = true
    currentPage.value = page
    const params: Record<string, any> = {
      page,
      page_size: 10,
      ...(cartridgesStore.scopeQueryParams || {}),
    }
    if (filters.search.trim()) params.search = filters.search.trim()
    if (filters.subject) params.subject = filters.subject
    if (filters.chapter) params.chapter = filters.chapter
    if (filters.paper_category) params.paper_category = filters.paper_category
    if (filters.paper_sequence) params.paper_sequence = filters.paper_sequence
    if (filters.type) params.type = filters.type
    if (filters.difficulty) params.difficulty = filters.difficulty
    if (filters.order) params.order = filters.order
    if (filters.has_raw_image) params.has_raw_image = 1
    if (filters.has_diagram) params.has_diagram = 1

    const res = await api.getQuestions(params)
    store.setQuestionsData(res)
    if (scrollToTop) getMainContainer()?.scrollTo({ top: 0, behavior: 'smooth' })
  } catch (e) {
    console.error('Failed to load questions:', e)
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  clearExpandedAnswers()
  currentPage.value = 1
  store.setScrollPosition(0)
  store.setLastViewedId(null)
  store.persistState()
  syncUrlQuery()
  fetchQuestions(1, true)
}

function refreshData() {
  void fetchMeta(true)
  if (showQuestionsStream.value) void fetchQuestions(currentPage.value, false)
}

function selectSubject(subjectId: string) {
  if (String(filters.subject) === subjectId) return
  filters.subject = subjectId
  filters.chapter = ''
  filters.paper_category = ''
  filters.paper_sequence = ''
  if (filters.type && !availableTypes.value.some(t => t.code === filters.type)) filters.type = ''
  store.persistState()
  if (showQuestionsStream.value) handleSearch()
  else syncUrlQuery()
}

function clearQuestionLevelFilters() {
  filters.search = ''
  filters.chapter = ''
  filters.type = ''
  filters.difficulty = ''
  filters.order = '-year'
  filters.has_raw_image = false
  filters.has_diagram = false
}

function switchViewMode(mode: 'shelf' | 'questions') {
  if (mode === 'shelf') {
    clearExpandedAnswers()
    clearQuestionLevelFilters()
    filters.paper_sequence = ''
    store.setViewMode('shelf')
    store.persistState()
    currentPage.value = 1
    store.setScrollPosition(0)
    store.setLastViewedId(null)
    loading.value = false
    syncUrlQuery('replace')
    return
  }
  store.setViewMode('questions')
  syncUrlQuery('replace')
  fetchQuestions(1, true)
}

function openCategory(category: CompatShelfCategoryGroup) {
  if (!isCategoryMode.value && !isPaperMode.value && shelfReturnSubject.value === null) {
    shelfReturnSubject.value = String(filters.subject || '')
  }
  clearExpandedAnswers()
  clearQuestionLevelFilters()
  filters.subject = String(category.subject_id)
  filters.paper_category = category.category_name
  filters.paper_sequence = ''
  store.setViewMode('shelf')
  store.persistState()
  currentPage.value = 1
  store.setScrollPosition(0)
  store.setLastViewedId(null)
  loading.value = false
  syncUrlQuery('push')
  getMainContainer()?.scrollTo({ top: 0, behavior: 'smooth' })
}

function onQuickCategoryChange(nextCategoryName: string) {
  if (!nextCategoryName || nextCategoryName === filters.paper_category) return
  filters.paper_category = nextCategoryName
  filters.paper_sequence = ''
  store.setViewMode('shelf')
  store.persistState()
  syncUrlQuery('replace')
  getMainContainer()?.scrollTo({ top: 0, behavior: 'smooth' })
}

function backToCategories() {
  clearExpandedAnswers()
  clearQuestionLevelFilters()
  filters.subject = shelfReturnSubject.value ?? ''
  shelfReturnSubject.value = null
  filters.paper_category = ''
  filters.paper_sequence = ''
  store.setViewMode('shelf')
  store.persistState()
  currentPage.value = 1
  store.setScrollPosition(0)
  store.setLastViewedId(null)
  loading.value = false
  syncUrlQuery('replace')
}

function backToSubjectCategories(subjectId: number | string) {
  clearExpandedAnswers()
  clearQuestionLevelFilters()
  filters.subject = String(subjectId)
  shelfReturnSubject.value = null
  filters.paper_category = ''
  filters.paper_sequence = ''
  store.setViewMode('shelf')
  store.persistState()
  currentPage.value = 1
  store.setScrollPosition(0)
  store.setLastViewedId(null)
  loading.value = false
  syncUrlQuery('replace')
}

function backToCategory() {
  clearExpandedAnswers()
  clearQuestionLevelFilters()
  filters.paper_sequence = ''
  store.setViewMode('shelf')
  store.persistState()
  currentPage.value = 1
  store.setScrollPosition(0)
  store.setLastViewedId(null)
  loading.value = false
  syncUrlQuery('replace')
}

function openPaper(paper: CompatShelfPaperItem) {
  clearExpandedAnswers()
  clearQuestionLevelFilters()
  filters.subject = String(paper.subject_id)
  filters.paper_category = paper.category_name
  filters.paper_sequence = paper.sequence
  store.setViewMode('questions')
  store.persistState()
  currentPage.value = 1
  store.setScrollPosition(0)
  store.setLastViewedId(null)
  syncUrlQuery('push')
  fetchQuestions(1, true)
}

function onQuickSequenceChange(nextSeq: string) {
  filters.paper_sequence = nextSeq
  handleSearch()
}

function backToShelf() {
  clearExpandedAnswers()
  clearQuestionLevelFilters()
  filters.paper_category = ''
  filters.paper_sequence = ''
  if (shelfReturnSubject.value !== null) {
    filters.subject = shelfReturnSubject.value
    shelfReturnSubject.value = null
  }
  store.setViewMode('shelf')
  store.persistState()
  currentPage.value = 1
  store.setScrollPosition(0)
  store.setLastViewedId(null)
  loading.value = false
  syncUrlQuery('replace')
}

function resetPopoverFilters() {
  filters.chapter = ''
  filters.type = ''
  filters.difficulty = ''
  filters.order = '-year'
  filters.has_raw_image = false
  filters.has_diagram = false
  handleSearch()
}

function resetPopoverAndSearch() {
  filters.search = ''
  resetPopoverFilters()
}

function resetFilters() {
  clearExpandedAnswers()
  shelfReturnSubject.value = null
  store.resetFilters()
  store.setViewMode('questions')
  syncUrlQuery('replace')
  fetchQuestions(1, true)
}

function changePage(p: number) {
  clearExpandedAnswers()
  currentPage.value = p
  store.setScrollPosition(0)
  store.setLastViewedId(null)
  syncUrlQuery()
  fetchQuestions(p, true)
}

watch(
  () => cartridgesStore.revision,
  async () => {
    clearExpandedAnswers()
    store.clearCache({ keepFilters: true })
    await fetchMeta(true)
    if (showQuestionsStream.value) await fetchQuestions(1, false)
  }
)

watch(
  () => route.query,
  q => {
    if (isSyncingUrl || route.name !== 'questions') return
    if (!hasQuestionLevelQuery(q)) {
      filters.subject = q.subject !== undefined ? String(q.subject) : ''
      filters.paper_category = q.paper_category !== undefined ? String(q.paper_category) : ''
      filters.paper_sequence = ''
      store.setViewMode('shelf')
      store.persistState()
      loading.value = false
      return
    }
    filters.search = q.search !== undefined ? String(q.search) : ''
    filters.subject = q.subject !== undefined ? String(q.subject) : ''
    filters.chapter = q.chapter !== undefined ? String(q.chapter) : ''
    filters.paper_category = q.paper_category !== undefined ? String(q.paper_category) : ''
    filters.paper_sequence = q.paper_sequence !== undefined ? String(q.paper_sequence) : ''
    filters.type = q.type !== undefined ? String(q.type) : ''
    filters.difficulty = q.difficulty !== undefined ? String(q.difficulty) : ''
    filters.order = q.order !== undefined ? String(q.order) : '-year'
    filters.has_raw_image = q.has_raw_image === '1' || q.has_raw_image === 'true'
    filters.has_diagram = q.has_diagram === '1' || q.has_diagram === 'true'
    const page = q.page ? parseInt(String(q.page), 10) : 1
    store.setViewMode('questions')
    store.persistState()
    fetchQuestions(Number.isFinite(page) && page > 0 ? page : 1, true)
  }
)

onMounted(async () => {
  await fetchMeta()
  const qLevel = hasQuestionLevelQuery(route.query)
  const hasQuery = loadFiltersFromRouteQuery()

  if (qLevel) {
    store.setViewMode('questions')
    await fetchQuestions(currentPage.value)
    syncUrlQuery()
    restoreScrollPosition()
    return
  }

  if (hasQuery && !qLevel) {
    filters.paper_sequence = ''
    store.setViewMode('shelf')
    store.persistState()
    loading.value = false
    syncUrlQuery('replace')
    return
  }

  if (showQuestionsStream.value) {
    if (store.isInitialized && store.questions.length > 0 && !hasQuery) {
      loading.value = false
      syncUrlQuery()
      restoreScrollPosition()
    } else {
      await fetchQuestions(currentPage.value)
      syncUrlQuery()
      restoreScrollPosition()
    }
  } else {
    loading.value = false
    syncUrlQuery()
  }
})
</script>
