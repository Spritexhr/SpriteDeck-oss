/**
 * 考点知识树三栏工作台状态与交互逻辑 Composable
 *
 * 负责管理学科/章节/考点树形数据、重要度与关键词检索、URL 与 sessionStorage
 * 状态同步、键盘上下快捷键切题以及关联真题的按需展开缓存。
 */
import { ref, computed, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import { api } from '@/api/client'
import type { KnowledgePoint, Question } from '@/types'

const STORAGE_KEY = 'knowledge_tree_workbench_state'

/** 根据学科名称返回统一视觉图标 */
export function getSubjectIcon(name: string): string {
  if (name.includes('数学')) return '📐'
  if (name.includes('化工')) return '⚗️'
  if (name.includes('英语')) return '🇬🇧'
  if (name.includes('政治')) return '🚩'
  if (name.includes('408') || name.includes('计算机')) return '💻'
  return '📚'
}

/** 统计某学科下的全部考点数量（含小节考点与章直属考点） */
export function getSubjectKpCount(sub: any): number {
  if (!sub) return 0
  let count = 0
  for (const ch of sub.chapters || []) {
    for (const sch of ch.sub_chapters || []) {
      count += (sch.knowledge_points || []).length
    }
    count += (ch.direct_kps || []).length
  }
  return count
}

export interface UseKnowledgeTreeOptions {
  /** 切换考点时触发右侧研读容器平滑回顶 */
  onScrollDetailToTop?: () => void
}

export function useKnowledgeTreeState(options: UseKnowledgeTreeOptions = {}) {
  const route = useRoute()
  const router = useRouter()

  const loading = ref(true)
  const tree = ref<any[]>([])
  const selectedSubjectId = ref<number | null>(null)
  const minImportance = ref<number>(0)
  const searchQuery = ref<string>('')

  const selectedChapter = ref<any | null>(null)
  const activeKpDetail = ref<KnowledgePoint | null>(null)
  const currentSubjectName = ref<string>('')
  const chapterQuestions = ref<Question[]>([])

  // 视图模式: 'kp' (考点深度研读) | 'questions' (本节真题专区)
  const activeMode = ref<'kp' | 'questions'>('kp')

  // 移动端分栏标签: 'outline' (目录) | 'kps' (考点清单) | 'detail' (研读画卷)
  const mobileTab = ref<'outline' | 'kps' | 'detail'>('kps')

  // 题目内联展开与详情缓存
  const expandedQuestionIds = ref<Set<number | string>>(new Set())
  const questionDetailCache = ref<Map<number | string, Question>>(new Map())
  const loadingQuestionDetail = ref<number | string | null>(null)

  const currentSubjectDisplayName = computed(() => {
    if (selectedSubjectId.value === null) return '全部学科'
    const sub = tree.value.find(s => s.id === selectedSubjectId.value)
    return sub ? sub.name : (currentSubjectName.value || '全部学科')
  })

  const currentSubjectIcon = computed(() => {
    if (selectedSubjectId.value === null) return '🌟'
    return getSubjectIcon(currentSubjectDisplayName.value)
  })

  // 平铺所有考点方便全局搜索与快速索引
  const allFlatKps = computed(() => {
    const list: Array<any> = []
    for (const sub of tree.value) {
      for (const ch of sub.chapters || []) {
        for (const sch of ch.sub_chapters || []) {
          for (const kp of sch.knowledge_points || []) {
            list.push({
              ...kp,
              subject_id: sub.id,
              subject_name: sub.name,
              chapter_id: sch.id,
              chapter_name: sch.name,
            })
          }
        }
        for (const kp of ch.direct_kps || []) {
          list.push({
            ...kp,
            subject_id: sub.id,
            subject_name: sub.name,
            chapter_id: ch.id,
            chapter_name: ch.name,
          })
        }
      }
    }
    return list
  })

  const totalKpCount = computed(() => allFlatKps.value.length)

  const currentSubjectKpCount = computed(() => {
    if (selectedSubjectId.value === null) return totalKpCount.value
    return allFlatKps.value.filter(kp => kp.subject_id === selectedSubjectId.value).length
  })

  const searchFilteredKps = computed(() => {
    const q = searchQuery.value.trim().toLowerCase()
    if (!q) return []
    return allFlatKps.value.filter(kp => {
      if (selectedSubjectId.value !== null && kp.subject_id !== selectedSubjectId.value) {
        return false
      }
      if (minImportance.value > 0 && kp.importance < minImportance.value) {
        return false
      }
      const matchName = kp.name?.toLowerCase().includes(q)
      const matchChapter = kp.chapter_name?.toLowerCase().includes(q)
      return matchName || matchChapter
    })
  })

  const filteredTree = computed(() => {
    if (selectedSubjectId.value === null) return tree.value
    return tree.value.filter(sub => sub.id === selectedSubjectId.value)
  })

  function filterKpsByImportance(kps: any[]) {
    if (!kps) return []
    if (minImportance.value === 0) return kps
    return kps.filter(kp => kp.importance >= minImportance.value)
  }

  const currentChapterKps = computed(() => {
    if (!selectedChapter.value?.knowledge_points) return []
    return filterKpsByImportance(selectedChapter.value.knowledge_points)
  })

  const currentKpIndex = computed(() => {
    if (!activeKpDetail.value) return -1
    return currentChapterKps.value.findIndex(k => k.id === activeKpDetail.value?.id)
  })

  function saveStateToStorage() {
    try {
      const state = {
        subjectId: selectedSubjectId.value,
        chapterId: selectedChapter.value?.id ?? null,
        kpId: activeKpDetail.value?.id ?? null,
        importance: minImportance.value,
        search: searchQuery.value,
      }
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state))
    } catch {
      // 隐私模式下忽略 storage 异常
    }
  }

  function loadStateFromStorage() {
    try {
      const raw = sessionStorage.getItem(STORAGE_KEY)
      if (raw) return JSON.parse(raw)
    } catch {
      // 忽略损坏缓存
    }
    return null
  }

  function syncUrlQuery() {
    const query: Record<string, string> = {}
    if (selectedSubjectId.value !== null) {
      query.subject = String(selectedSubjectId.value)
    }
    if (selectedChapter.value?.id && selectedChapter.value.id !== -1) {
      query.chapter = String(selectedChapter.value.id)
    }
    if (activeKpDetail.value?.id) {
      query.kp = String(activeKpDetail.value.id)
    }
    if (minImportance.value > 0) {
      query.importance = String(minImportance.value)
    }
    if (searchQuery.value && searchQuery.value.trim()) {
      query.q = searchQuery.value.trim()
    }

    const currentQuery = route.query
    const isSame =
      Object.keys(query).length === Object.keys(currentQuery).length &&
      Object.keys(query).every(key => String(query[key]) === String(currentQuery[key]))

    if (!isSame) {
      router.replace({ query }).catch(() => {})
    }
    saveStateToStorage()
  }

  function clearSearch() {
    searchQuery.value = ''
    syncUrlQuery()
  }

  function getQuestionLink(id: number) {
    return {
      path: `/questions/${id}`,
      query: {
        from: 'tree',
        subject: selectedSubjectId.value !== null ? String(selectedSubjectId.value) : undefined,
        chapter: selectedChapter.value?.id ? String(selectedChapter.value.id) : undefined,
        kp: activeKpDetail.value?.id ? String(activeKpDetail.value.id) : undefined,
      },
    }
  }

  function findChapterInTree(chapterId: number): { chapter: any; subject: any } | null {
    for (const sub of tree.value) {
      for (const ch of sub.chapters || []) {
        if (ch.id === chapterId) {
          return { chapter: ch, subject: sub }
        }
        for (const sch of ch.sub_chapters || []) {
          if (sch.id === chapterId) {
            return { chapter: sch, subject: sub }
          }
        }
      }
    }
    return null
  }

  async function fetchChapterQuestions(chapterId: number) {
    if (!chapterId || chapterId === -1) {
      chapterQuestions.value = []
      return
    }
    try {
      const res = await api.getQuestions({ chapter: chapterId, page_size: 50 })
      chapterQuestions.value = res.results || []
    } catch (e) {
      console.error('Failed to fetch chapter questions:', e)
      chapterQuestions.value = []
    }
  }

  async function loadKpDetail(id: number) {
    try {
      activeKpDetail.value = await api.getKnowledgePointDetail(id)
    } catch (e) {
      console.error('Failed to load KP detail:', e)
    }
  }

  async function selectKp(kp: any) {
    activeMode.value = 'kp'
    await loadKpDetail(kp.id)
    syncUrlQuery()

    // 仅将右侧主研读容器平滑归位至顶部，左栏与中栏保持当前视口
    nextTick(() => {
      options.onScrollDetailToTop?.()
    })

    // 移动端自动进入研读面板
    if (window.innerWidth < 1024) {
      mobileTab.value = 'detail'
    }
  }

  function selectChapter(sch: any, subjectName?: string) {
    selectedChapter.value = sch
    if (subjectName) currentSubjectName.value = subjectName
    fetchChapterQuestions(sch.id)

    // 默认选中该章节的第一个考点
    const kps = filterKpsByImportance(sch.knowledge_points)
    if (kps.length > 0) {
      selectKp(kps[0])
    } else {
      activeKpDetail.value = null
      syncUrlQuery()
    }

    // 移动端自动步进到考点清单
    if (window.innerWidth < 1024) {
      mobileTab.value = 'kps'
    }
  }

  function selectSubject(subId: number | null) {
    selectedSubjectId.value = subId
    activeKpDetail.value = null

    const targetSub = subId === null ? tree.value[0] : tree.value.find(s => s.id === subId)
    if (targetSub && targetSub.chapters?.length) {
      // 寻找该学科下第一个有考点的小节
      let foundChapterWithKps: any = null
      for (const ch of targetSub.chapters) {
        for (const sch of ch.sub_chapters || []) {
          if (sch.knowledge_points && sch.knowledge_points.length > 0) {
            foundChapterWithKps = sch
            break
          }
        }
        if (foundChapterWithKps) break
      }

      if (foundChapterWithKps) {
        selectChapter(foundChapterWithKps, targetSub.name)
      } else {
        const firstCh = targetSub.chapters[0]
        if (firstCh.sub_chapters?.length) {
          selectChapter(firstCh.sub_chapters[0], targetSub.name)
        } else {
          selectChapter(firstCh, targetSub.name)
        }
      }
    } else {
      selectedChapter.value = null
      chapterQuestions.value = []
      syncUrlQuery()
    }
  }

  function handleTopChapterClick(ch: any, subjectName?: string) {
    if (subjectName) currentSubjectName.value = subjectName
    if (ch.sub_chapters && ch.sub_chapters.length > 0) {
      const isAlreadyInside = ch.sub_chapters.some((s: any) => s.id === selectedChapter.value?.id)
      if (!isAlreadyInside) {
        selectChapter(ch.sub_chapters[0], subjectName)
      }
    } else {
      selectChapter(ch, subjectName)
    }
  }

  async function selectKpDirect(kp: any) {
    if (kp.chapter_id) {
      const located = findChapterInTree(kp.chapter_id)
      if (located) {
        selectedSubjectId.value = located.subject.id
        currentSubjectName.value = located.subject.name
        selectedChapter.value = located.chapter
        fetchChapterQuestions(located.chapter.id)
        await selectKp(kp)
        return
      }
    }
    selectedChapter.value = { id: kp.chapter_id || -1, name: kp.chapter_name, knowledge_points: [kp] }
    if (kp.subject_name) currentSubjectName.value = kp.subject_name
    if (kp.chapter_id) {
      fetchChapterQuestions(kp.chapter_id)
    }
    await selectKp(kp)
  }

  function navigateKp(step: number) {
    const nextIdx = currentKpIndex.value + step
    if (nextIdx >= 0 && nextIdx < currentChapterKps.value.length) {
      selectKp(currentChapterKps.value[nextIdx])
    }
  }

  function openChapterQuestions() {
    activeMode.value = 'questions'
    if (window.innerWidth < 1024) {
      mobileTab.value = 'detail'
    }
    nextTick(() => {
      options.onScrollDetailToTop?.()
    })
  }

  async function toggleQuestionExpand(questionId: number | string) {
    if (expandedQuestionIds.value.has(questionId)) {
      expandedQuestionIds.value.delete(questionId)
      return
    }
    expandedQuestionIds.value.add(questionId)

    // 若尚未缓存详情，调接口拉取完整解析与陷阱
    if (!questionDetailCache.value.has(questionId)) {
      try {
        loadingQuestionDetail.value = questionId
        const full = await api.getQuestionDetail(questionId)
        questionDetailCache.value.set(questionId, full)
      } catch (e) {
        console.error('Failed to load full question detail:', e)
      } finally {
        loadingQuestionDetail.value = null
      }
    }
  }

  function getQuestionAnswer(rq: Question): string {
    const cached = questionDetailCache.value.get(rq.id)
    return cached?.answer || rq.answer || ''
  }

  function getQuestionAnalysis(rq: Question): string {
    const cached = questionDetailCache.value.get(rq.id)
    return cached?.analysis || rq.analysis || ''
  }

  function getQuestionTrap(rq: Question): string {
    const cached = questionDetailCache.value.get(rq.id)
    return cached?.trap_analysis || rq.trap_analysis || ''
  }

  function getQuestionDiagram(rq: Question): string | null {
    const cached = questionDetailCache.value.get(rq.id)
    return cached?.image || rq.image || null
  }

  function getQuestionAnswerImage(rq: Question): string | null {
    const cached = questionDetailCache.value.get(rq.id)
    return cached?.answer_image || rq.answer_image || null
  }

  function handleKeydown(e: KeyboardEvent) {
    const activeTag = (document.activeElement as HTMLElement)?.tagName?.toLowerCase()
    if (activeTag === 'input' || activeTag === 'textarea' || activeTag === 'select') {
      return
    }
    // 严禁拦截 ⌘K / Ctrl+K 或 ⌘B 等系统全局快捷键
    if (e.metaKey || e.ctrlKey || e.altKey) {
      return
    }

    if (e.key === 'ArrowDown' || e.key === 'j' || e.key === 'J') {
      e.preventDefault()
      navigateKp(1)
    } else if (e.key === 'ArrowUp' || e.key === 'k' || e.key === 'K') {
      e.preventDefault()
      navigateKp(-1)
    }
  }

  async function fetchTree() {
    try {
      loading.value = true
      const res = await api.getKnowledgeTree()
      tree.value = res.tree

      const saved = loadStateFromStorage()
      const q = route.query

      const qSubject = q.subject !== undefined ? (q.subject === '' ? null : Number(q.subject)) : undefined
      const qChapter = q.chapter !== undefined ? Number(q.chapter) : undefined
      const qKp = q.kp_id !== undefined ? Number(q.kp_id) : (q.kp !== undefined ? Number(q.kp) : undefined)
      const qImportance = q.importance !== undefined ? Number(q.importance) : undefined
      const qSearch = q.q !== undefined ? String(q.q) : undefined

      if (qSearch !== undefined) searchQuery.value = qSearch
      else if (saved?.search) searchQuery.value = saved.search

      if (qImportance !== undefined && !isNaN(qImportance)) minImportance.value = qImportance
      else if (saved?.importance) minImportance.value = saved.importance

      const targetKpId = qKp !== undefined && !isNaN(qKp) ? qKp : (saved?.kpId || null)
      const targetChapterId = qChapter !== undefined && !isNaN(qChapter) ? qChapter : (saved?.chapterId || null)
      const targetSubjectId = qSubject !== undefined ? qSubject : (saved?.subjectId !== undefined ? saved.subjectId : null)

      if (targetSubjectId !== null && !isNaN(targetSubjectId)) {
        selectedSubjectId.value = targetSubjectId
        const foundSub = tree.value.find(s => s.id === targetSubjectId)
        if (foundSub) currentSubjectName.value = foundSub.name
      }

      let restored = false

      // 1. 若有考点 ID，优先穿透定位到该考点
      if (targetKpId) {
        const foundFlatKp = allFlatKps.value.find(k => k.id === targetKpId)
        if (foundFlatKp) {
          selectedSubjectId.value = foundFlatKp.subject_id
          currentSubjectName.value = foundFlatKp.subject_name
          const located = findChapterInTree(foundFlatKp.chapter_id)
          if (located) {
            selectedChapter.value = located.chapter
            fetchChapterQuestions(located.chapter.id)
          } else {
            selectedChapter.value = { id: foundFlatKp.chapter_id, name: foundFlatKp.chapter_name, knowledge_points: [] }
            if (foundFlatKp.chapter_id) fetchChapterQuestions(foundFlatKp.chapter_id)
          }
          await loadKpDetail(targetKpId)
          restored = true
        } else {
          await loadKpDetail(targetKpId)
        }
      }

      // 2. 若无考点但有章节 ID
      if (!restored && targetChapterId) {
        const located = findChapterInTree(targetChapterId)
        if (located) {
          selectedSubjectId.value = targetSubjectId !== null ? targetSubjectId : located.subject.id
          currentSubjectName.value = located.subject.name
          selectChapter(located.chapter, located.subject.name)
          restored = true
        }
      }

      // 3. 智能首选：寻找第一个拥有真实考点的核心小节（告别 0 考点冷场）
      if (!restored) {
        let smartFound = false
        for (const sub of tree.value) {
          for (const ch of sub.chapters || []) {
            for (const sch of ch.sub_chapters || []) {
              if (sch.knowledge_points && sch.knowledge_points.length > 0) {
                selectedSubjectId.value = sub.id
                currentSubjectName.value = sub.name
                selectChapter(sch, sub.name)
                smartFound = true
                break
              }
            }
            if (smartFound) break
          }
          if (smartFound) break
        }

        // 若全库均无子小节，则退化至首章首节
        if (!smartFound) {
          if (tree.value[0]?.chapters[0]?.sub_chapters[0]) {
            currentSubjectName.value = tree.value[0].name
            selectChapter(tree.value[0].chapters[0].sub_chapters[0], tree.value[0].name)
          } else if (tree.value[0]?.chapters[0]) {
            currentSubjectName.value = tree.value[0].name
            selectChapter(tree.value[0].chapters[0], tree.value[0].name)
          }
        }
      }

      syncUrlQuery()
    } catch (e) {
      console.error('Failed to fetch knowledge tree:', e)
    } finally {
      loading.value = false
    }
  }

  onBeforeRouteLeave(() => {
    saveStateToStorage()
  })

  watch(minImportance, () => {
    syncUrlQuery()
  })

  let searchDebounceTimer: ReturnType<typeof setTimeout> | null = null
  watch(searchQuery, () => {
    if (searchDebounceTimer) clearTimeout(searchDebounceTimer)
    searchDebounceTimer = setTimeout(() => {
      syncUrlQuery()
    }, 300)
  })

  // 监听路由参数变化，实现 Spotlight 全局搜索与跨页面直达无刷新切换
  watch(
    () => route.query.kp_id || route.query.kp,
    async (newKpId) => {
      if (newKpId && !isNaN(Number(newKpId))) {
        const id = Number(newKpId)
        if (activeKpDetail.value?.id === id) return
        const found = allFlatKps.value.find(k => k.id === id)
        if (found) {
          await selectKpDirect(found)
        } else {
          await loadKpDetail(id)
        }
      }
    }
  )

  watch(
    () => route.query.subject,
    (newSub) => {
      if (newSub !== undefined) {
        const sId = newSub === '' ? null : Number(newSub)
        if (selectedSubjectId.value !== sId) {
          selectSubject(sId)
        }
      }
    }
  )

  watch(
    () => route.query.q,
    (newQ) => {
      const qVal = newQ ? String(newQ).trim() : ''
      if (searchQuery.value !== qVal) {
        searchQuery.value = qVal
      }
    }
  )

  onMounted(() => {
    fetchTree()
    window.addEventListener('keydown', handleKeydown)
  })

  onUnmounted(() => {
    window.removeEventListener('keydown', handleKeydown)
    if (searchDebounceTimer) clearTimeout(searchDebounceTimer)
  })

  return {
    loading,
    tree,
    selectedSubjectId,
    minImportance,
    searchQuery,
    selectedChapter,
    activeKpDetail,
    currentSubjectName,
    chapterQuestions,
    activeMode,
    mobileTab,
    expandedQuestionIds,
    loadingQuestionDetail,
    currentSubjectDisplayName,
    currentSubjectIcon,
    totalKpCount,
    currentSubjectKpCount,
    searchFilteredKps,
    filteredTree,
    currentChapterKps,
    currentKpIndex,
    filterKpsByImportance,
    getQuestionLink,
    getQuestionAnswer,
    getQuestionAnalysis,
    getQuestionTrap,
    getQuestionDiagram,
    getQuestionAnswerImage,
    selectSubject,
    handleTopChapterClick,
    selectChapter,
    selectKp,
    selectKpDirect,
    navigateKp,
    openChapterQuestions,
    toggleQuestionExpand,
    clearSearch,
  }
}
