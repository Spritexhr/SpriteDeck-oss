<template>
  <div class="max-w-6xl mx-auto space-y-5">
    <!-- 左对齐衬线页头 -->
    <PageHeader
      title="错题本"
      subtitle="按状态与错因收拢薄弱题，支持列表内选择题即时自测"
    />

    <!-- 顶部 4 态分段切换与筛选浮层 -->
    <MistakeFilterBar
      :active-tab="activeTab"
      :tabs="TABS"
      :filters="filters"
      :total-count="totalCount"
      :weeks-list="weeksList"
      :source-categories-list="sourceCategoriesList"
      :subjects-list="subjectsList"
      :error-reasons-list="errorReasonsList"
      :mastery-levels-list="masteryLevelsList"
      @change-tab="setTab"
      @update-filter="onUpdateFilter"
      @search="handleSearch"
      @clear-search="clearSearch"
      @reset="resetFilters"
    />

    <!-- 加载骨架（独立暖纸卡片流） -->
    <div v-if="loading" class="space-y-3.5">
      <div
        v-for="i in 4"
        :key="i"
        class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl p-5 sm:p-6 space-y-3 animate-pulse"
      >
        <div class="h-4 w-48 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
        <div class="h-4 w-full max-w-2xl rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
        <div class="h-4 w-2/3 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
      </div>
    </div>

    <!-- 空态 -->
    <div
      v-else-if="mistakes.length === 0"
      class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl px-6 py-12 text-center space-y-4"
    >
      <div class="w-10 h-10 mx-auto rounded-lg bg-surface-inset dark:bg-dark-surface-inset flex items-center justify-center text-status-mounted-text dark:text-dark-status-mounted-text">
        <CheckCircle2 class="w-5 h-5" :stroke-width="1.5" aria-hidden="true" />
      </div>
      <div class="space-y-1">
        <h2 class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary">暂无符合条件的错题</h2>
        <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary">
          当前分类下暂无待处理记录，或可调整筛选条件查看其他错题。
        </p>
      </div>
      <div v-if="hasActiveFilters">
        <button
          type="button"
          class="h-8 px-3 rounded-lg border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary transition-colors"
          @click="resetFilters"
        >
          清空筛选条件
        </button>
      </div>
    </div>

    <!-- Claude 暖纸独立卡片流（去掉外框大白盒与密集分割线） -->
    <section
      v-else
      aria-label="错题列表"
      class="space-y-3.5"
    >
      <MistakeListCard
        v-for="item in mistakes"
        :key="item.id"
        :item="item"
        :highlighted="highlightedId === item.id"
        :answer-preview="getAnswerPreview(item)"
        :answer-expanded="!!expandedAnswers[item.id]"
        @toggle-star="toggleStar"
        @toggle-resolve="toggleResolve"
        @navigate-detail="navigateToDetail"
        @preview-image="openPreviewImage"
        @toggle-answer="toggleAnswerPreview"
      />
    </section>

    <PaginationBar
      :page="currentPage"
      :total-pages="totalPages"
      :total="totalCount"
      @change="changePage"
    />

    <ImageLightbox :lightbox="lightbox" />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, watch, nextTick } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import { CheckCircle2 } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { MistakeRecord } from '@/types'
import {
  resolveMistakeAnswerPreview,
  type MistakeAnswerPreview as MistakeAnswerPreviewData,
} from '@/utils/mistakeAnswer'
import { useMistakesStore, type MistakeFilters, type MistakeTab } from '@/stores/mistakes'
import { useFeedback } from '@/composables/useFeedback'
import { useImageLightbox } from '@/composables/useImageLightbox'
import { useScrollRestore } from '@/composables/useScrollRestore'
import PageHeader from '@/components/common/PageHeader.vue'
import PaginationBar from '@/components/common/PaginationBar.vue'
import ImageLightbox from '@/components/common/ImageLightbox.vue'
import MistakeFilterBar from '@/components/mistakes/MistakeFilterBar.vue'
import MistakeListCard from '@/components/mistakes/MistakeListCard.vue'

const TABS: Array<{ value: MistakeTab; label: string }> = [
  { value: 'week_due', label: '待攻克' },
  { value: 'starred', label: '重点星标' },
  { value: 'resolved', label: '已攻克' },
  { value: 'all', label: '全部' },
]

const VALID_TABS: MistakeTab[] = ['week_due', 'this_week', 'starred', 'resolved', 'all', 'due', 'mastered']

const route = useRoute()
const router = useRouter()
const store = useMistakesStore()
const { toast } = useFeedback()
const lightbox = useImageLightbox()
const { highlightedId, readScrollTop, scrollToTop, restoreScroll } = useScrollRestore()

const loading = ref(true)
const expandedAnswers = reactive<Record<number, boolean>>({})
let isSyncingUrl = false

const filters = store.filters
const activeTab = computed(() => store.activeTab)
const currentPage = computed({
  get: () => store.currentPage,
  set: (val: number) => {
    store.currentPage = val
  },
})
const totalPages = computed(() => store.totalPages)
const totalCount = computed(() => store.totalCount)
const mistakes = computed(() => store.mistakes)
const hasActiveFilters = computed(() => store.hasActiveFilters)

const subjectsList = computed(() => store.subjectsList)
const sourceCategoriesList = computed(() => store.sourceCategoriesList)
const errorReasonsList = computed(() => store.errorReasonsList)
const masteryLevelsList = computed(() => store.masteryLevelsList)
const weeksList = computed(() => {
  if (store.weeksList && store.weeksList.length > 0) return store.weeksList
  return [
    { week: 1, name: '第 1 周产生的错题' },
    { week: 2, name: '第 2 周产生的错题' },
    { week: 3, name: '第 3 周产生的错题 (本周)', is_current: true },
    { week: 0, name: '第 1 周前产生的错题' },
  ]
})

const answerPreviewMap = computed(() => {
  const map = new Map<number, MistakeAnswerPreviewData>()
  for (const item of mistakes.value) {
    map.set(item.id, resolveMistakeAnswerPreview(item))
  }
  return map
})

function getAnswerPreview(item: MistakeRecord): MistakeAnswerPreviewData {
  return answerPreviewMap.value.get(item.id) || resolveMistakeAnswerPreview(item)
}

function toggleAnswerPreview(id: number) {
  expandedAnswers[id] = !expandedAnswers[id]
}

function clearExpandedAnswers() {
  for (const key of Object.keys(expandedAnswers)) {
    delete expandedAnswers[Number(key)]
  }
}

function openPreviewImage(url?: string | null, title = '错题拍照原图预览') {
  if (url) lightbox.open(url, title)
}

function onUpdateFilter(patch: Partial<MistakeFilters>) {
  Object.assign(filters, patch)
}

function syncUrlQuery() {
  const query: Record<string, string> = {}
  if (store.activeTab && store.activeTab !== 'week_due') query.tab = String(store.activeTab)
  if (filters.search && filters.search.trim()) query.search = filters.search.trim()
  if (filters.week !== '' && filters.week !== null && filters.week !== undefined) query.week = String(filters.week)
  if (filters.source_category) query.source_category = String(filters.source_category)
  if (filters.subject) query.subject = String(filters.subject)
  if (filters.reason) query.reason = String(filters.reason)
  if (filters.mastery !== '' && filters.mastery !== null && filters.mastery !== undefined) query.mastery = String(filters.mastery)
  if (currentPage.value > 1) query.page = String(currentPage.value)

  const currentQuery = route.query
  const isSame =
    Object.keys(query).length === Object.keys(currentQuery).length &&
    Object.keys(query).every(key => String(query[key]) === String(currentQuery[key]))

  if (!isSame) {
    isSyncingUrl = true
    router.replace({ query }).catch(() => {}).finally(() => {
      nextTick(() => {
        isSyncingUrl = false
      })
    })
  }
}

function loadFiltersFromRouteQuery(): boolean {
  const q = route.query
  let matched = false
  if (q.tab && VALID_TABS.includes(String(q.tab) as MistakeTab)) {
    store.setActiveTab(q.tab as MistakeTab, false)
    matched = true
  }
  if (q.search !== undefined) { filters.search = String(q.search); matched = true }
  if (q.week !== undefined && q.week !== '') { filters.week = String(q.week); matched = true }
  if (q.source_category !== undefined) { filters.source_category = String(q.source_category); matched = true }
  if (q.subject !== undefined) { filters.subject = String(q.subject); matched = true }
  if (q.reason !== undefined) { filters.reason = String(q.reason); matched = true }
  if (q.mastery !== undefined && q.mastery !== '') { filters.mastery = String(q.mastery); matched = true }
  if (q.page !== undefined) {
    const p = parseInt(String(q.page), 10)
    if (!isNaN(p) && p > 0) {
      currentPage.value = p
      matched = true
    }
  }
  return matched
}

function saveCurrentScroll() {
  store.setScrollPosition(readScrollTop())
}

function navigateToDetail(mistakeId: number) {
  saveCurrentScroll()
  store.setLastViewedId(mistakeId)
  syncUrlQuery()
  router.push(`/mistakes/${mistakeId}`)
}

onBeforeRouteLeave(() => {
  saveCurrentScroll()
})

async function fetchMeta() {
  if (store.isMetaLoaded) return
  try {
    const meta = await api.getMeta()
    store.setMetaData(meta)
  } catch (e) {
    console.error('Failed to load metadata:', e)
  }
}

async function fetchMistakes(page = 1, shouldScrollTop = false) {
  try {
    loading.value = true
    store.currentPage = page
    const params: Record<string, any> = { page, page_size: 15 }
    if (store.activeTab === 'week_due') params.week_due = 1
    if (store.activeTab === 'this_week') params.this_week = 1
    if (store.activeTab === 'starred') params.starred = 1
    if (store.activeTab === 'resolved') params.resolved = 1

    if (filters.search && filters.search.trim()) params.search = filters.search.trim()
    if (filters.week !== '' && filters.week !== null && filters.week !== undefined) params.week = filters.week
    if (filters.source_category) params.source_category = filters.source_category
    if (filters.subject) params.subject = filters.subject
    if (filters.reason) params.reason = filters.reason
    if (filters.mastery !== '' && filters.mastery !== null && filters.mastery !== undefined) params.mastery = filters.mastery

    const res = await api.getMistakes(params)
    store.setMistakesData(res)
    if (shouldScrollTop) scrollToTop(true)
  } catch (e) {
    console.error('Failed to load mistakes:', e)
    toast.error('加载错题列表失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  clearExpandedAnswers()
  currentPage.value = 1
  store.setScrollPosition(0)
  store.setLastViewedId(null)
  syncUrlQuery()
  fetchMistakes(1, true)
}

function clearSearch() {
  filters.search = ''
  handleSearch()
}

function resetFilters() {
  clearExpandedAnswers()
  store.resetFilters()
  syncUrlQuery()
  fetchMistakes(1, true)
}

function setTab(tab: MistakeTab) {
  clearExpandedAnswers()
  store.setActiveTab(tab)
  currentPage.value = 1
  store.setScrollPosition(0)
  store.setLastViewedId(null)
  syncUrlQuery()
  fetchMistakes(1, true)
}

function changePage(p: number) {
  clearExpandedAnswers()
  currentPage.value = p
  store.setScrollPosition(0)
  store.setLastViewedId(null)
  syncUrlQuery()
  fetchMistakes(p, true)
}

async function toggleStar(item: MistakeRecord) {
  try {
    const res = await api.toggleMistakeStar(item.id)
    item.is_starred = res.is_starred
    store.updateMistakeItem(item.id, { is_starred: res.is_starred })
  } catch (e) {
    toast.error('操作失败，请重试')
  }
}

async function toggleResolve(item: MistakeRecord) {
  try {
    const res = await api.toggleMistakeResolve(item.id)
    item.is_resolved = res.is_resolved
    item.mastery_level = res.mastery_level
    const display = res.is_resolved
      ? '3星 彻底攻克'
      : res.mastery_level === 0
        ? '0星 重做'
        : `${res.mastery_level}星 掌握`
    item.mastery_level_display = display
    store.updateMistakeItem(item.id, {
      is_resolved: res.is_resolved,
      mastery_level: res.mastery_level,
      mastery_level_display: display,
    })
  } catch (e) {
    toast.error('操作失败，请重试')
  }
}

function handleLegacyQueryParams(): boolean {
  if (route.query.mistake_id) {
    router.replace(`/mistakes/${route.query.mistake_id}`).catch(() => {})
    return true
  }
  if (route.query.tab && VALID_TABS.includes(String(route.query.tab) as MistakeTab)) {
    store.setActiveTab(route.query.tab as MistakeTab)
  }
  if (route.query.week !== undefined && route.query.week !== '') {
    filters.week = String(route.query.week)
  }
  return false
}

watch(
  () => route.query,
  q => {
    if (isSyncingUrl || route.name !== 'mistakes') return
    if (q.mistake_id) {
      router.replace(`/mistakes/${q.mistake_id}`).catch(() => {})
      return
    }
    const nextTab = q.tab && VALID_TABS.includes(String(q.tab) as MistakeTab)
      ? (String(q.tab) as MistakeTab)
      : 'week_due'
    store.setActiveTab(nextTab, false)
    filters.search = q.search !== undefined ? String(q.search) : ''
    filters.week = q.week !== undefined && q.week !== '' ? String(q.week) : ''
    filters.source_category = q.source_category !== undefined ? String(q.source_category) : ''
    filters.subject = q.subject !== undefined ? String(q.subject) : ''
    filters.reason = q.reason !== undefined ? String(q.reason) : ''
    filters.mastery = q.mastery !== undefined && q.mastery !== '' ? String(q.mastery) : ''
    const page = q.page ? parseInt(String(q.page), 10) : 1
    clearExpandedAnswers()
    void fetchMistakes(Number.isFinite(page) && page > 0 ? page : 1, true)
  }
)

onMounted(async () => {
  if (handleLegacyQueryParams()) return

  await fetchMeta()
  const hasQuery = loadFiltersFromRouteQuery()

  if (store.isInitialized && store.mistakes.length > 0 && !hasQuery) {
    loading.value = false
    syncUrlQuery()
    restoreScroll({ targetScroll: store.scrollTop, lastId: store.lastViewedMistakeId })
  } else {
    await fetchMistakes(currentPage.value)
    syncUrlQuery()
    restoreScroll({ targetScroll: store.scrollTop, lastId: store.lastViewedMistakeId })
  }
})
</script>
