<template>
  <div class="max-w-7xl mx-auto space-y-5">
    <!-- 顶部极简单行工具栏 -->
    <GlassCard padding="none" class="p-2 sm:p-2.5 flex flex-wrap items-center justify-between gap-2.5">
      <!-- 整卷刷题态：返回试卷架 + 面包屑 + 同类别卷次快切 -->
      <template v-if="isPaperMode">
        <div class="flex flex-wrap items-center gap-2 min-w-0">
          <button
            type="button"
            class="inline-flex items-center gap-1.5 h-9 px-3 rounded-xl bg-black/[0.04] hover:bg-black/[0.07] text-xs sm:text-sm font-semibold text-apple-gray-700 hover:text-apple-gray-900 spring-press transition-colors shrink-0"
            @click="backToShelf"
          >
            <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M15 19l-7-7 7-7" />
            </svg>
            <span>试卷架</span>
          </button>

          <span class="text-black/15 hidden sm:inline">/</span>

          <button
            type="button"
            class="text-xs sm:text-sm font-semibold text-apple-gray-600 hover:text-apple-blue truncate max-w-[200px] sm:max-w-[260px] spring-press transition-colors"
            title="返回该合集选卷页"
            @click="backToCategory"
          >
            {{ filters.paper_category }}
          </button>

          <select
            v-if="availableSequences.length > 1"
            :value="filters.paper_sequence"
            class="apple-select text-xs sm:text-sm font-mono h-9"
            title="快速切换同类别其他卷次"
            @change="onQuickSequenceChange(($event.target as HTMLSelectElement).value)"
          >
            <option
              v-for="paper in availableSequences"
              :key="paper.id"
              :value="paper.sequence"
            >
              {{ sequenceOptionLabel(filters.paper_category, paper.sequence) }} ({{ paper.question_count }}题)
            </option>
          </select>
          <span v-else class="text-xs sm:text-sm font-mono font-bold text-apple-gray-900">
            {{ sequenceOptionLabel(filters.paper_category, filters.paper_sequence) }}
          </span>
        </div>

        <div class="flex items-center gap-2 ml-auto shrink-0">
          <span v-if="!loading" class="text-xs text-apple-gray-500 font-mono whitespace-nowrap hidden sm:inline">
            共 {{ totalCount }} 题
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
            class="w-9 h-9 inline-flex items-center justify-center rounded-xl bg-white/80 hover:bg-white border border-black/[0.08] text-apple-gray-600 hover:text-apple-gray-900 spring-press transition-all shrink-0"
            title="刷新题目数据"
            aria-label="刷新"
            @click="refreshData"
          >
            <svg class="w-4 h-4" :class="loading ? 'animate-spin' : ''" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
          </button>
        </div>
      </template>

      <!-- 二级合集选卷态：返回试卷架 + 学科 + 同科合集快切 -->
      <template v-else-if="isCategoryMode && activeShelfCategory">
        <div class="flex flex-wrap items-center gap-2 min-w-0">
          <button
            type="button"
            class="inline-flex items-center gap-1.5 h-9 px-3 rounded-xl bg-black/[0.04] hover:bg-black/[0.07] text-xs sm:text-sm font-semibold text-apple-gray-700 hover:text-apple-gray-900 spring-press transition-colors shrink-0"
            @click="backToCategories"
          >
            <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M15 19l-7-7 7-7" />
            </svg>
            <span>试卷架</span>
          </button>

          <span class="text-black/15 hidden sm:inline">/</span>

          <button
            type="button"
            class="text-xs sm:text-sm font-semibold text-apple-gray-600 hover:text-apple-blue truncate max-w-[160px] sm:max-w-[220px] spring-press transition-colors"
            title="查看该学科下的全部合集"
            @click="backToSubjectCategories(activeShelfCategory.subject_id)"
          >
            {{ activeShelfCategory.subject_name }}
          </button>

          <span class="text-black/15 hidden sm:inline">/</span>

          <select
            v-if="siblingShelfCategories.length > 1"
            :value="activeShelfCategory.category_name"
            class="apple-select text-xs sm:text-sm font-semibold h-9"
            title="快速切换同科其他合集"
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
          <span v-else class="text-xs sm:text-sm font-bold text-apple-gray-900 truncate max-w-[200px] sm:max-w-[280px]">
            {{ activeShelfCategory.category_name }}
          </span>
        </div>

        <div class="flex items-center gap-2 ml-auto shrink-0">
          <div class="apple-segmented-container shrink-0" role="tablist" aria-label="浏览模式">
            <button
              type="button"
              role="tab"
              :aria-selected="viewMode === 'shelf'"
              class="apple-segmented-btn shrink-0"
              :class="viewMode === 'shelf' ? 'apple-segmented-btn-active' : ''"
              @click="switchViewMode('shelf')"
            >
              按试卷
            </button>
            <button
              type="button"
              role="tab"
              :aria-selected="viewMode === 'questions'"
              class="apple-segmented-btn shrink-0"
              :class="viewMode === 'questions' ? 'apple-segmented-btn-active' : ''"
              @click="switchViewMode('questions')"
            >
              按题目
            </button>
          </div>
        </div>
      </template>

      <!-- 一级合集总览 / 按题目检索态 -->
      <template v-else>
        <div class="apple-segmented-container overflow-x-auto no-scrollbar max-w-full min-w-0">
          <button
            type="button"
            class="apple-segmented-btn shrink-0"
            :class="String(filters.subject) === '' ? 'apple-segmented-btn-active' : ''"
            @click="selectSubject('')"
          >
            全部
          </button>
          <button
            v-for="s in subjectsList"
            :key="s.id"
            type="button"
            class="apple-segmented-btn shrink-0"
            :class="String(filters.subject) === String(s.id) ? 'apple-segmented-btn-active' : ''"
            @click="selectSubject(String(s.id))"
          >
            {{ s.name }}
          </button>
        </div>

        <div class="flex items-center gap-2 ml-auto shrink-0">
          <!-- 按试卷 / 按题目双态切换 -->
          <div class="apple-segmented-container shrink-0" role="tablist" aria-label="浏览模式">
            <button
              type="button"
              role="tab"
              :aria-selected="viewMode === 'shelf'"
              class="apple-segmented-btn shrink-0"
              :class="viewMode === 'shelf' ? 'apple-segmented-btn-active' : ''"
              @click="switchViewMode('shelf')"
            >
              按试卷
            </button>
            <button
              type="button"
              role="tab"
              :aria-selected="viewMode === 'questions'"
              class="apple-segmented-btn shrink-0"
              :class="viewMode === 'questions' ? 'apple-segmented-btn-active' : ''"
              @click="switchViewMode('questions')"
            >
              按题目
            </button>
          </div>

          <template v-if="viewMode === 'questions'">
            <span v-if="!loading" class="text-xs text-apple-gray-500 font-mono whitespace-nowrap hidden md:inline">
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
              class="w-9 h-9 inline-flex items-center justify-center rounded-xl bg-white/80 hover:bg-white border border-black/[0.08] text-apple-gray-600 hover:text-apple-gray-900 spring-press transition-all shrink-0"
              title="刷新题目数据"
              aria-label="刷新"
              @click="refreshData"
            >
              <svg class="w-4 h-4" :class="loading ? 'animate-spin' : ''" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
              </svg>
            </button>
          </template>
        </div>
      </template>
    </GlassCard>

    <!-- 已激活条件芯片条（仅按题目或整卷下有额外筛选时显示） -->
    <div
      v-if="showQuestionsStream && activeChips.length > 0"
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
        @click="resetPopoverAndSearch"
      >
        清空筛选
      </button>
    </div>

    <!-- 视图 1：试卷架（两级钻取：合集 → 卷次） -->
    <PaperShelfView
      v-if="!showQuestionsStream"
      :sections="shelfSections"
      :active-category="activeShelfCategory"
      :loading="metaLoading"
      :single-subject-selected="Boolean(filters.subject)"
      @select-category="openCategory"
      @select-paper="openPaper"
      @switch-to-questions="switchViewMode('questions')"
    />

    <!-- 视图 2：整卷 / 按题目列表流 -->
    <template v-else>
      <div v-if="loading" class="space-y-4">
        <div v-for="i in 5" :key="i" class="h-36 rounded-2xl glass-card animate-pulse"></div>
      </div>

      <EmptyState
        v-else-if="questions.length === 0"
        icon="🔍"
        title="未找到符合条件的题目"
        description="尝试调整搜索词或清空筛选条件"
      >
        <template #action>
          <AppButton variant="secondary" size="sm" @click="resetFilters">
            清空筛选条件
          </AppButton>
        </template>
      </EmptyState>

      <div v-else class="space-y-4">
        <QuestionListCard
          v-for="q in questions"
          :key="q.id"
          :question="q"
          :highlighted="highlightedCardId === q.id"
          :answer-expanded="Boolean(expandedAnswers[q.id])"
          @navigate-detail="navigateToDetail"
          @toggle-answer="toggleAnswerPreview"
          @preview-image="(url, title) => lightbox.open(url, title)"
        />
      </div>

      <!-- 分页导航 -->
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
import { api } from '@/api/client'
import { useQuestionsStore, type QuestionFilters } from '@/stores/questions'
import {
  compareSequence,
  findShelfCategory,
  groupPapersForShelf,
  sequenceOptionLabel,
  type ShelfCategoryGroup,
  type ShelfPaperItem,
} from '@/utils/paper'
import { useImageLightbox } from '@/composables/useImageLightbox'
import GlassCard from '@/components/common/GlassCard.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import AppButton from '@/components/common/AppButton.vue'
import PaginationBar from '@/components/common/PaginationBar.vue'
import ImageLightbox from '@/components/common/ImageLightbox.vue'
import PaperShelfView from '@/components/questions/PaperShelfView.vue'
import QuestionFilterPopover from '@/components/questions/QuestionFilterPopover.vue'
import QuestionListCard from '@/components/questions/QuestionListCard.vue'

const ORDER_LABELS: Record<string, string> = {
  '-year': '版本年由新到旧',
  year_asc: '版本年由早到晚',
  difficulty_desc: '难度由高到低',
  difficulty_asc: '难度由低到高',
}

const route = useRoute()
const router = useRouter()
const store = useQuestionsStore()
const lightbox = useImageLightbox()

const metaLoading = ref(!store.isMetaLoaded)
const loading = ref(true)
const highlightedCardId = ref<number | null>(null)
const expandedAnswers = reactive<Record<number, boolean>>({})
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
  Boolean(filters.subject && filters.paper_category && filters.paper_sequence),
)

const showQuestionsStream = computed(() =>
  isPaperMode.value || viewMode.value === 'questions',
)

const allShelfSections = computed(() =>
  groupPapersForShelf(papersList.value, subjectsList.value, ''),
)

const shelfSections = computed(() =>
  groupPapersForShelf(papersList.value, subjectsList.value, filters.subject),
)

const activeShelfCategory = computed(() => {
  if (showQuestionsStream.value || !filters.paper_category) return null
  return findShelfCategory(allShelfSections.value, filters.subject, filters.paper_category)
})

const isCategoryMode = computed(() =>
  !showQuestionsStream.value && Boolean(activeShelfCategory.value),
)

const siblingShelfCategories = computed(() => {
  if (!activeShelfCategory.value) return []
  return (
    allShelfSections.value.find(s => s.subject_id === activeShelfCategory.value!.subject_id)
      ?.categories || []
  )
})

const availableChapters = computed(() => {
  if (!filters.subject) return allChaptersList.value
  const subId = Number(filters.subject)
  return allChaptersList.value.filter(c => c.subject_id === subId)
})

const subjectPapers = computed(() => {
  if (!filters.subject) return []
  const subjectId = Number(filters.subject)
  return papersList.value.filter(paper => paper.subject_id === subjectId)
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
  const subId = Number(filters.subject)
  return typesList.value.filter(t => t.subject_id === subId)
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
    chips.push({
      key: 'paper_category',
      label: `合集: ${filters.paper_category}`,
      clear: () => {
        filters.paper_category = ''
        handleSearch()
      },
    })
  }
  if (filters.search && filters.search.trim()) {
    chips.push({
      key: 'search',
      label: `搜索: "${filters.search.trim()}"`,
      clear: () => {
        filters.search = ''
        handleSearch()
      },
    })
  }
  if (filters.chapter) {
    const ch = availableChapters.value.find(c => String(c.id) === String(filters.chapter))
    chips.push({
      key: 'chapter',
      label: `章节: ${ch ? ch.name : filters.chapter}`,
      clear: () => {
        filters.chapter = ''
        handleSearch()
      },
    })
  }
  if (filters.type) {
    const t = availableTypes.value.find(item => item.code === filters.type)
    chips.push({
      key: 'type',
      label: `题型: ${t ? t.name : filters.type}`,
      clear: () => {
        filters.type = ''
        handleSearch()
      },
    })
  }
  if (filters.difficulty) {
    chips.push({
      key: 'difficulty',
      label: `难度: ${filters.difficulty}星`,
      clear: () => {
        filters.difficulty = ''
        handleSearch()
      },
    })
  }
  if (filters.order && filters.order !== '-year') {
    chips.push({
      key: 'order',
      label: `排序: ${ORDER_LABELS[filters.order] || filters.order}`,
      clear: () => {
        filters.order = '-year'
        handleSearch()
      },
    })
  }
  if (filters.has_raw_image) {
    chips.push({
      key: 'has_raw_image',
      label: '仅看原卷切片',
      clear: () => {
        filters.has_raw_image = false
        handleSearch()
      },
    })
  }
  if (filters.has_diagram) {
    chips.push({
      key: 'has_diagram',
      label: '含示意图/流程图',
      clear: () => {
        filters.has_diagram = false
        handleSearch()
      },
    })
  }
  return chips
})

function toggleAnswerPreview(id: number) {
  expandedAnswers[id] = !expandedAnswers[id]
}

function clearExpandedAnswers() {
  for (const key of Object.keys(expandedAnswers)) {
    delete expandedAnswers[Number(key)]
  }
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

function navigateToDetail(questionId: number) {
  saveScrollPosition()
  store.setLastViewedId(questionId)
  const detailQuery: Record<string, any> = {}
  if (route.query.from) detailQuery.from = route.query.from
  if (route.query.subject) detailQuery.subject = route.query.subject
  if (route.query.chapter) detailQuery.chapter = route.query.chapter
  if (route.query.kp) detailQuery.kp = route.query.kp
  router.push({
    path: `/questions/${questionId}`,
    query: Object.keys(detailQuery).length > 0 ? detailQuery : undefined,
  })
}

onBeforeRouteLeave(() => {
  saveScrollPosition()
})

function hasQuestionLevelQuery(q: Record<string, any>): boolean {
  return Boolean(
    q.paper_sequence ||
    q.search ||
    q.chapter ||
    q.type ||
    q.difficulty ||
    q.has_raw_image ||
    q.has_diagram ||
    q.page ||
    q.mode === 'questions',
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

async function fetchMeta() {
  if (store.isMetaLoaded) {
    metaLoading.value = false
    return
  }
  try {
    metaLoading.value = true
    const meta = await api.getMeta()
    store.setMetaData(meta)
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
    const params: Record<string, any> = { page, page_size: 10 }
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

    if (scrollToTop) {
      const container = getMainContainer()
      if (container) container.scrollTo({ top: 0, behavior: 'smooth' })
    }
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
  fetchQuestions(currentPage.value, false)
}

function selectSubject(subjectId: string) {
  if (String(filters.subject) === subjectId) return
  filters.subject = subjectId
  filters.chapter = ''
  filters.paper_category = ''
  filters.paper_sequence = ''
  if (filters.type && !availableTypes.value.some(t => t.code === filters.type)) {
    filters.type = ''
  }
  store.persistState()
  if (showQuestionsStream.value) {
    handleSearch()
  } else {
    syncUrlQuery()
  }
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

function openCategory(category: ShelfCategoryGroup) {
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
  const container = getMainContainer()
  if (container) container.scrollTo({ top: 0, behavior: 'smooth' })
}

function onQuickCategoryChange(nextCategoryName: string) {
  if (!nextCategoryName || nextCategoryName === filters.paper_category) return
  filters.paper_category = nextCategoryName
  filters.paper_sequence = ''
  store.setViewMode('shelf')
  store.persistState()
  syncUrlQuery('replace')
  const container = getMainContainer()
  if (container) container.scrollTo({ top: 0, behavior: 'smooth' })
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

function backToSubjectCategories(subjectId: number) {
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

function openPaper(paper: ShelfPaperItem) {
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

// 响应从 Spotlight 等全局入口带新 query 再次跳入 /questions 的场景，以及浏览器后退/前进
watch(
  () => route.query,
  (q) => {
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
  },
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
