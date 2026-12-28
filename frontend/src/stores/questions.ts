import { defineStore } from 'pinia'
import { ref, reactive } from 'vue'
import type { Question, Chapter, PaperMeta, SubjectQuestionTypeMeta } from '@/types'

export interface QuestionFilters {
  search: string
  subject: string
  chapter: string
  paper_category: string
  paper_sequence: string
  type: string
  difficulty: string
  order: string
  has_raw_image: boolean
  has_diagram: boolean
}

export interface QuestionSubjectMeta {
  id: number | string
  name: string
  code: string
  subject_tag?: string
  subject_name?: string
  question_count: number
  is_readonly?: boolean
  cartridge_id?: number
}

export type QuestionViewMode = 'shelf' | 'questions'

const STORAGE_FILTERS_KEY = 'knowledge_question_filters'
const STORAGE_PAGE_KEY = 'knowledge_question_page'
const STORAGE_SCROLL_KEY = 'knowledge_question_scroll'
const STORAGE_VIEW_MODE_KEY = 'knowledge_question_view_mode'

function getInitialViewMode(): QuestionViewMode {
  try {
    const saved = sessionStorage.getItem(STORAGE_VIEW_MODE_KEY)
    if (saved === 'shelf' || saved === 'questions') return saved
  } catch (e) {
    // 忽略异常
  }
  return 'shelf'
}

function getInitialFilters(): QuestionFilters {
  const defaultFilters: QuestionFilters = {
    search: '',
    subject: '',
    chapter: '',
    paper_category: '',
    paper_sequence: '',
    type: '',
    difficulty: '',
    order: '-year',
    has_raw_image: false,
    has_diagram: false,
  }

  try {
    const saved = sessionStorage.getItem(STORAGE_FILTERS_KEY)
    if (saved) {
      const parsed = JSON.parse(saved)
      delete parsed.year
      return { ...defaultFilters, ...parsed }
    }
  } catch (e) {
    // 忽略异常，使用默认值
  }
  return defaultFilters
}

function getInitialPage(): number {
  try {
    const saved = sessionStorage.getItem(STORAGE_PAGE_KEY)
    if (saved) {
      const p = parseInt(saved, 10)
      if (!isNaN(p) && p > 0) return p
    }
  } catch (e) {
    // 忽略异常
  }
  return 1
}

function getInitialScroll(): number {
  try {
    const saved = sessionStorage.getItem(STORAGE_SCROLL_KEY)
    if (saved) {
      const s = parseInt(saved, 10)
      if (!isNaN(s) && s >= 0) return s
    }
  } catch (e) {
    // 忽略异常
  }
  return 0
}

export const useQuestionsStore = defineStore('questions', () => {
  // 筛选过滤条件
  const filters = reactive<QuestionFilters>(getInitialFilters())

  // 视图模式：试卷架（默认） vs 题目流
  const viewMode = ref<QuestionViewMode>(getInitialViewMode())

  // 分页状态
  const currentPage = ref<number>(getInitialPage())
  const totalPages = ref<number>(1)
  const totalCount = ref<number>(0)

  // 缓存的题目列表数据（避免返回时重新出现全屏骨架屏跳变）
  const questions = ref<Question[]>([])

  // 元数据缓存（避免重复调用 /meta/ 接口）
  const subjectsList = ref<QuestionSubjectMeta[]>([])
  const allChaptersList = ref<Chapter[]>([])
  const yearsList = ref<number[]>([])
  const papersList = ref<PaperMeta[]>([])
  const typesList = ref<SubjectQuestionTypeMeta[]>([])
  const isMetaLoaded = ref<boolean>(false)

  // 滚动条位置与最后查看的题目 ID（支持数字或 crq-xxx 字符串）
  const scrollTop = ref<number>(getInitialScroll())
  const lastViewedQuestionId = ref<string | number | null>(null)

  // 标记是否已经初次加载过列表数据
  const isInitialized = ref<boolean>(false)

  function persistState() {
    try {
      sessionStorage.setItem(STORAGE_FILTERS_KEY, JSON.stringify(filters))
      sessionStorage.setItem(STORAGE_PAGE_KEY, String(currentPage.value))
      sessionStorage.setItem(STORAGE_SCROLL_KEY, String(scrollTop.value))
      sessionStorage.setItem(STORAGE_VIEW_MODE_KEY, viewMode.value)
    } catch (e) {
      // 忽略存储限制
    }
  }

  function setViewMode(mode: QuestionViewMode) {
    viewMode.value = mode
    try {
      sessionStorage.setItem(STORAGE_VIEW_MODE_KEY, mode)
    } catch (e) {
      // 忽略
    }
  }

  function setScrollPosition(top: number) {
    scrollTop.value = Math.max(0, top)
    try {
      sessionStorage.setItem(STORAGE_SCROLL_KEY, String(scrollTop.value))
    } catch (e) {
      // 忽略
    }
  }

  function setLastViewedId(id: string | number | null) {
    lastViewedQuestionId.value = id
  }

  function setQuestionsData(data: {
    results: Question[]
    page: number
    num_pages: number
    total: number
  }) {
    questions.value = data.results
    currentPage.value = data.page
    totalPages.value = data.num_pages
    totalCount.value = data.total
    isInitialized.value = true
    persistState()
  }

  function setMetaData(meta: {
    subjects: QuestionSubjectMeta[]
    chapters?: Array<{ id: number | string; name: string; subject_id?: number | string; parent_id?: number | string | null; parent_name?: string | null; question_count?: number; is_readonly?: boolean }>
    years: number[]
    papers?: PaperMeta[]
    types: SubjectQuestionTypeMeta[]
  }) {
    subjectsList.value = meta.subjects
    allChaptersList.value = (meta.chapters || []) as Chapter[]
    yearsList.value = meta.years
    papersList.value = meta.papers || []
    typesList.value = meta.types
    isMetaLoaded.value = true
  }

  function clearCache(options?: { keepFilters?: boolean }) {
    questions.value = []
    totalCount.value = 0
    totalPages.value = 1
    currentPage.value = 1
    isMetaLoaded.value = false
    isInitialized.value = false
    scrollTop.value = 0
    lastViewedQuestionId.value = null
    if (!options?.keepFilters) {
      filters.subject = ''
      filters.chapter = ''
      filters.paper_category = ''
      filters.paper_sequence = ''
      filters.type = ''
    }
    persistState()
  }

  function updateFilters(newFilters: Partial<QuestionFilters>) {
    Object.assign(filters, newFilters)
    persistState()
  }

  function resetFilters() {
    filters.search = ''
    filters.subject = ''
    filters.chapter = ''
    filters.paper_category = ''
    filters.paper_sequence = ''
    filters.type = ''
    filters.difficulty = ''
    filters.order = '-year'
    filters.has_raw_image = false
    filters.has_diagram = false
    currentPage.value = 1
    scrollTop.value = 0
    lastViewedQuestionId.value = null
    persistState()
  }

  return {
    filters,
    viewMode,
    currentPage,
    totalPages,
    totalCount,
    questions,
    subjectsList,
    allChaptersList,
    yearsList,
    papersList,
    typesList,
    isMetaLoaded,
    scrollTop,
    lastViewedQuestionId,
    isInitialized,
    setViewMode,
    setScrollPosition,
    setLastViewedId,
    setQuestionsData,
    setMetaData,
    clearCache,
    updateFilters,
    resetFilters,
    persistState,
  }
})
