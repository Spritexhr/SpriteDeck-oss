import { defineStore } from 'pinia'
import { ref, reactive, computed } from 'vue'
import type { MistakeRecord, WeekOption } from '@/types'

/** 错题本选项卡枚举 */
export type MistakeTab = 'week_due' | 'this_week' | 'starred' | 'resolved' | 'all' | 'due' | 'mastered'

/** 错题本 8 维筛选过滤体系接口 */
export interface MistakeFilters {
  /** 1. 激活选项卡 (Tab) */
  activeTab: MistakeTab
  /** 2. 搜索词 (Search) */
  search: string
  /** 3. 备考周次 (Week) */
  week: string | number | null
  /** 4. 错题来源分类 (Source Category) */
  source_category: string
  /** 5. 科目 ID (Subject) */
  subject: string
  /** 6. 错因分类 (Reason) */
  reason: string
  /** 7. 掌握星级 (Mastery) */
  mastery: string | number | null
  /** 8. 当前页码 (Page) */
  page: number
}

/** 分页列表数据入参（兼容 Django REST 与前端通用规范） */
export interface MistakePaginationData {
  results?: MistakeRecord[]
  items?: MistakeRecord[]
  page?: number
  num_pages?: number
  totalPages?: number
  total: number
}

/** 筛选元数据入参 */
export interface MistakeMeta {
  subjects?: Array<{ id: number | string; name: string; code?: string; question_count?: number }>
  source_categories?: Array<{ code: string; name: string; id?: number; badge_color?: string; is_custom?: boolean }>
  error_reasons?: Array<{ code: string; name: string }>
  mastery_levels?: Array<{ level: number; name: string }>
  weeks?: WeekOption[]
}

/** 默认筛选状态常量 */
export const DEFAULT_MISTAKE_FILTERS: MistakeFilters = {
  activeTab: 'week_due',
  search: '',
  week: '',
  source_category: '',
  subject: '',
  reason: '',
  mastery: '',
  page: 1,
}

// SessionStorage 存储键名常量
export const STORAGE_FILTERS_KEY = 'knowledge_mistake_filters'
export const STORAGE_PAGE_KEY = 'knowledge_mistake_page'
export const STORAGE_SCROLL_KEY = 'knowledge_mistake_scroll'
export const STORAGE_LAST_ID_KEY = 'knowledge_mistake_last_id'

// ==========================================
// 安全 SessionStorage 操作辅助函数 (防御无痕与受限模式)
// ==========================================

function safeGetSessionItem(key: string): string | null {
  try {
    if (typeof window !== 'undefined' && window.sessionStorage) {
      return sessionStorage.getItem(key)
    }
  } catch (e) {
    // 忽略 SecurityError 或 QuotaExceededError
  }
  return null
}

function safeSetSessionItem(key: string, value: string): void {
  try {
    if (typeof window !== 'undefined' && window.sessionStorage) {
      sessionStorage.setItem(key, value)
    }
  } catch (e) {
    // 忽略异常
  }
}

function safeRemoveSessionItem(key: string): void {
  try {
    if (typeof window !== 'undefined' && window.sessionStorage) {
      sessionStorage.removeItem(key)
    }
  } catch (e) {
    // 忽略异常
  }
}

// ==========================================
// 初始状态反序列化与安全回退解析
// ==========================================

function getInitialFilters(): MistakeFilters {
  const defaults: MistakeFilters = { ...DEFAULT_MISTAKE_FILTERS }
  const raw = safeGetSessionItem(STORAGE_FILTERS_KEY)
  if (!raw) return defaults

  try {
    const parsed = JSON.parse(raw)
    if (parsed && typeof parsed === 'object') {
      const validTabs: MistakeTab[] = ['week_due', 'this_week', 'starred', 'resolved', 'all', 'due', 'mastered']
      const activeTab = validTabs.includes(parsed.activeTab) ? parsed.activeTab : defaults.activeTab
      const search = typeof parsed.search === 'string' ? parsed.search : ''
      const week = parsed.week !== undefined && parsed.week !== null ? parsed.week : ''
      const source_category = typeof parsed.source_category === 'string' ? parsed.source_category : ''
      const subject = typeof parsed.subject === 'string' ? parsed.subject : ''
      const reason = typeof parsed.reason === 'string' ? parsed.reason : ''
      const mastery = parsed.mastery !== undefined && parsed.mastery !== null ? parsed.mastery : ''

      let page = defaults.page
      if (typeof parsed.page === 'number' && parsed.page > 0) {
        page = Math.floor(parsed.page)
      } else if (typeof parsed.page === 'string') {
        const p = parseInt(parsed.page, 10)
        if (!isNaN(p) && p > 0) page = p
      }

      // 若有独立的 STORAGE_PAGE_KEY，以其有效值为准
      const pageRaw = safeGetSessionItem(STORAGE_PAGE_KEY)
      if (pageRaw) {
        const p = parseInt(pageRaw, 10)
        if (!isNaN(p) && p > 0) page = p
      }

      return {
        activeTab,
        search,
        week,
        source_category,
        subject,
        reason,
        mastery,
        page,
      }
    }
  } catch (e) {
    // JSON 解析失败，回退默认值
  }
  return defaults
}

function getInitialScroll(): number {
  const raw = safeGetSessionItem(STORAGE_SCROLL_KEY)
  if (raw) {
    const s = parseInt(raw, 10)
    if (!isNaN(s) && s >= 0) return s
  }
  return 0
}

function getInitialLastId(): number | null {
  const raw = safeGetSessionItem(STORAGE_LAST_ID_KEY)
  if (raw) {
    const id = parseInt(raw, 10)
    if (!isNaN(id) && id > 0) return id
  }
  return null
}

// ==========================================
// useMistakesStore 定义
// ==========================================

export const useMistakesStore = defineStore('mistakes', () => {
  // 1. 响应式筛选过滤条件 (8 维状态聚合)
  const filters = reactive<MistakeFilters>(getInitialFilters())

  // 双向计算属性：保持 currentPage / activeTab 与 filters 统一联动
  const currentPage = computed({
    get: () => filters.page,
    set: (p: number) => {
      setPage(p)
    },
  })

  const activeTab = computed({
    get: () => filters.activeTab,
    set: (t: MistakeTab) => {
      setActiveTab(t)
    },
  })

  // 2. 分页元数据状态
  const totalPages = ref<number>(1)
  const totalCount = ref<number>(0)

  // 3. 错题列表数据缓存（用于跨路由返回秒开，杜绝白屏与骨架屏闪烁）
  const mistakes = ref<MistakeRecord[]>([])
  const isInitialized = ref<boolean>(false)
  const loading = ref<boolean>(false)

  // 4. 下拉筛选元数据缓存 (避免每次重入页面调用 /meta/)
  const subjectsList = ref<Array<{ id: number | string; name: string; code?: string; question_count?: number }>>([])
  const sourceCategoriesList = ref<Array<{ code: string; name: string; id?: number; badge_color?: string; is_custom?: boolean }>>([])
  const errorReasonsList = ref<Array<{ code: string; name: string }>>([])
  const masteryLevelsList = ref<Array<{ level: number; name: string }>>([])
  const weeksList = ref<WeekOption[]>([])
  const isMetaLoaded = ref<boolean>(false)

  // 5. 滚动视口位置与最后查看错题 ID (用于精准复位与呼吸高亮)
  const scrollTop = ref<number>(getInitialScroll())
  const lastViewedMistakeId = ref<number | null>(getInitialLastId())

  // ==========================================
  // Getters
  // ==========================================

  /** 是否有处于激活状态的非默认筛选条件 */
  const hasActiveFilters = computed(() => {
    return !!(
      filters.search.trim() ||
      (filters.week !== '' && filters.week !== null && filters.week !== undefined) ||
      filters.source_category ||
      filters.subject ||
      filters.reason ||
      (filters.mastery !== '' && filters.mastery !== null && filters.mastery !== undefined) ||
      filters.activeTab !== 'week_due'
    )
  })

  /** 转换为标准 API 请求参数字典 */
  const apiQueryParams = computed(() => {
    const params: Record<string, any> = {
      page: filters.page,
      page_size: 15,
    }

    if (filters.activeTab === 'week_due' || filters.activeTab === 'due') params.week_due = 1
    if (filters.activeTab === 'this_week') params.this_week = 1
    if (filters.activeTab === 'starred') params.starred = 1
    if (filters.activeTab === 'resolved' || filters.activeTab === 'mastered') params.resolved = 1

    if (filters.search && filters.search.trim()) params.search = filters.search.trim()
    if (filters.week !== '' && filters.week !== null && filters.week !== undefined) params.week = filters.week
    if (filters.source_category) params.source_category = filters.source_category
    if (filters.subject) params.subject = filters.subject
    if (filters.reason) params.reason = filters.reason
    if (filters.mastery !== '' && filters.mastery !== null && filters.mastery !== undefined) params.mastery = filters.mastery

    return params
  })

  /** 活跃过滤维度计数 */
  const activeFilterCount = computed(() => {
    let count = 0
    if (filters.search.trim()) count++
    if (filters.week !== '' && filters.week !== null && filters.week !== undefined) count++
    if (filters.source_category) count++
    if (filters.subject) count++
    if (filters.reason) count++
    if (filters.mastery !== '' && filters.mastery !== null && filters.mastery !== undefined) count++
    return count
  })

  // ==========================================
  // Actions
  // ==========================================

  /** 全量持久化当前状态至 SessionStorage */
  function persistState(): void {
    safeSetSessionItem(STORAGE_FILTERS_KEY, JSON.stringify(filters))
    safeSetSessionItem(STORAGE_PAGE_KEY, String(filters.page))
    safeSetSessionItem(STORAGE_SCROLL_KEY, String(scrollTop.value))
    if (lastViewedMistakeId.value) {
      safeSetSessionItem(STORAGE_LAST_ID_KEY, String(lastViewedMistakeId.value))
    } else {
      safeRemoveSessionItem(STORAGE_LAST_ID_KEY)
    }
  }

  /** 从 SessionStorage 显式刷新并恢复状态 */
  function restoreFromSession(): MistakeFilters {
    const loaded = getInitialFilters()
    Object.assign(filters, loaded)
    scrollTop.value = getInitialScroll()
    lastViewedMistakeId.value = getInitialLastId()
    return loaded
  }

  /** 更新筛选条件（可选是否重置页码） */
  function setFilters(newFilters: Partial<MistakeFilters>, resetPage = false): void {
    Object.assign(filters, newFilters)
    if (resetPage && newFilters.page === undefined) {
      filters.page = 1
    }
    persistState()
  }

  /** 兼容别名：与 useQuestionsStore.updateFilters 保持统一 */
  function updateFilters(newFilters: Partial<MistakeFilters>): void {
    setFilters(newFilters, false)
  }

  /** 设置当前页码 */
  function setPage(page: number): void {
    filters.page = Math.max(1, Math.floor(page))
    persistState()
  }

  /** 设置当前激活的 Tab（默认重置页码至第 1 页） */
  function setActiveTab(tab: MistakeTab, resetPage = true): void {
    filters.activeTab = tab
    if (resetPage) {
      filters.page = 1
    }
    persistState()
  }

  /** 接收并同步题目列表数据 */
  function setMistakesData(data: MistakePaginationData): void {
    const items = data.results || data.items || []
    mistakes.value = items
    totalCount.value = data.total ?? items.length
    totalPages.value = data.num_pages || data.totalPages || 1
    if (data.page && data.page > 0) {
      filters.page = data.page
    }
    isInitialized.value = true
    persistState()
  }

  /** 设置主容器滚动位置 */
  function setScrollPosition(top: number): void {
    scrollTop.value = Math.max(0, Math.floor(top))
    safeSetSessionItem(STORAGE_SCROLL_KEY, String(scrollTop.value))
  }

  /** 设置最后查看/点击的错题 ID */
  function setLastViewedId(id: number | null): void {
    lastViewedMistakeId.value = id
    if (id) {
      safeSetSessionItem(STORAGE_LAST_ID_KEY, String(id))
    } else {
      safeRemoveSessionItem(STORAGE_LAST_ID_KEY)
    }
  }

  /** 重置全部 8 维筛选条件与视口位置 */
  function resetFilters(): void {
    Object.assign(filters, DEFAULT_MISTAKE_FILTERS)
    scrollTop.value = 0
    lastViewedMistakeId.value = null
    persistState()
  }

  /** 缓存元数据 */
  function setMetaData(meta: MistakeMeta): void {
    if (meta.subjects) subjectsList.value = meta.subjects
    if (meta.source_categories) {
      const seen = new Set<string>()
      sourceCategoriesList.value = meta.source_categories.filter((sc) => {
        const key = (sc.code || sc.name || '').trim()
        if (!key || seen.has(key)) return false
        seen.add(key)
        return true
      })
    }
    if (meta.error_reasons) errorReasonsList.value = meta.error_reasons
    if (meta.mastery_levels) masteryLevelsList.value = meta.mastery_levels
    if (meta.weeks && meta.weeks.length > 0) weeksList.value = meta.weeks
    isMetaLoaded.value = true
  }

  /** 局部原子化更新单条错题缓存（供详情页操作或卡片打卡后原地同步） */
  function updateMistakeItem(id: number, patch: Partial<MistakeRecord>): void {
    const item = mistakes.value.find((m) => m.id === id)
    if (!item) return

    Object.assign(item, patch)

    // 若当前为「本周待攻克」Tab 且该题被标记已攻克，自动从列表剔除并维护总数
    if (filters.activeTab === 'week_due' && patch.is_resolved === true) {
      mistakes.value = mistakes.value.filter((m) => m.id !== id)
      totalCount.value = Math.max(0, totalCount.value - 1)
    }

    // 若当前为「重点星标」Tab 且取消了星标，自动从列表剔除并维护总数
    if (filters.activeTab === 'starred' && patch.is_starred === false) {
      mistakes.value = mistakes.value.filter((m) => m.id !== id)
      totalCount.value = Math.max(0, totalCount.value - 1)
    }
  }

  return {
    // 状态
    filters,
    currentPage,
    activeTab,
    totalPages,
    totalCount,
    mistakes,
    isInitialized,
    loading,
    subjectsList,
    sourceCategoriesList,
    errorReasonsList,
    masteryLevelsList,
    weeksList,
    isMetaLoaded,
    scrollTop,
    lastViewedMistakeId,

    // Getters
    hasActiveFilters,
    apiQueryParams,
    activeFilterCount,

    // Actions
    setFilters,
    updateFilters,
    setPage,
    setActiveTab,
    setMistakesData,
    setScrollPosition,
    setLastViewedId,
    resetFilters,
    restoreFromSession,
    setMetaData,
    updateMistakeItem,
    persistState,
  }
})
