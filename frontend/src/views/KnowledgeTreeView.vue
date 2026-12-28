<template>
  <div class="h-full flex flex-col overflow-hidden bg-surface-canvas dark:bg-dark-surface-canvas text-ink-primary dark:text-dark-ink-primary font-sans">
    <!-- 移动端三栏切换条 -->
    <div class="flex lg:hidden px-3 py-2 bg-surface-canvas dark:bg-dark-surface-canvas border-b border-border-subtle dark:border-dark-border-subtle shrink-0 z-10">
      <div class="apple-segmented-container apple-segmented-grid apple-segmented-sm grid-cols-3">
        <button
          type="button"
          class="apple-segmented-btn"
          :class="mobileTab === 'outline' ? 'apple-segmented-btn-active' : ''"
          @click="mobileTab = 'outline'"
        >
          <FolderTree class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>目录</span>
        </button>
        <button
          type="button"
          class="apple-segmented-btn"
          :class="mobileTab === 'kps' ? 'apple-segmented-btn-active' : ''"
          @click="mobileTab = 'kps'"
        >
          <ListChecks class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span class="tabular-nums">考点 ({{ currentChapterKps.length }})</span>
        </button>
        <button
          type="button"
          class="apple-segmented-btn"
          :class="mobileTab === 'detail' ? 'apple-segmented-btn-active' : ''"
          @click="mobileTab = 'detail'"
        >
          <BookOpen class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>研读</span>
        </button>
      </div>
    </div>

    <!-- 加载态 -->
    <div v-if="loading" class="flex-1 flex flex-col items-center justify-center gap-3 text-ink-muted dark:text-dark-ink-muted">
      <div class="w-6 h-6 rounded-full border-2 border-accent dark:border-accent-dark border-t-transparent animate-spin"></div>
      <span class="text-xs">正在加载考点目录...</span>
    </div>

    <!-- 空白态 -->
    <div v-else-if="tree.length === 0" class="flex-1 flex items-center justify-center p-6">
      <EmptyState
        title="考点目录还是空的"
        description="前往卡带中心插入真题卡带获取完整考纲体系，或通过 AI MCP / Django Admin 同步学科大纲"
      >
        <template #action>
          <AppButton variant="primary" size="sm" @click="router.push('/cartridges')">
            前往卡带中心
          </AppButton>
        </template>
      </EmptyState>
    </div>

    <!-- 三栏工作台（兼容个人数字 ID 与卡带 crg/crc/crk/crq 字符串 ID） -->
    <div v-else class="flex-1 min-h-0 flex overflow-hidden">
      <KnowledgeOutlineSidebar
        :tree="tree"
        :filtered-tree="filteredTree"
        :selected-subject-key="selectedSubjectKey"
        :min-importance="minImportance"
        :search-query="searchQuery"
        :search-filtered-kps="searchFilteredKps"
        :selected-chapter="selectedChapter"
        :active-kp-id="activeKpDetail?.id ?? null"
        :total-kp-count="totalKpCount"
        :visible-on-mobile="mobileTab === 'outline'"
        :filter-kps-by-importance="filterKpsByImportance"
        @select-subject="onSelectSubjectKey"
        @update:min-importance="val => (minImportance = val)"
        @update:search-query="val => (searchQuery = val)"
        @select-kp-direct="selectKpDirect"
        @click-top-chapter="handleTopChapterClick"
        @select-chapter="selectChapter"
      />

      <KnowledgePointListPane
        :current-subject-name="currentSubjectName"
        :selected-chapter="selectedChapter"
        :current-chapter-kps="currentChapterKps"
        :chapter-questions-count="chapterQuestions.length"
        :active-kp-detail="activeKpDetail"
        :active-mode="activeMode"
        :visible-on-mobile="mobileTab === 'kps'"
        @select-kp="selectKp"
        @open-questions="openChapterQuestions"
      />

      <KnowledgeDetailWorkbench
        ref="workbenchRef"
        :active-mode="activeMode"
        :active-kp-detail="activeKpDetail"
        :detail-loading="detailLoading"
        :selected-chapter="selectedChapter"
        :selected-subject-key="selectedSubjectKey"
        :current-chapter-kps-count="currentChapterKps.length"
        :current-kp-index="currentKpIndex"
        :chapter-questions="chapterQuestions"
        :expanded-question-ids="expandedQuestionIds"
        :loading-question-detail="loadingQuestionDetail"
        :visible-on-mobile="mobileTab === 'detail'"
        :get-question-route="questionRoute"
        :get-question-answer="getQuestionAnswer"
        :get-question-analysis="getQuestionAnalysis"
        :get-question-trap="getQuestionTrap"
        :get-question-diagram="getQuestionDiagram"
        :get-question-answer-image="getQuestionAnswerImage"
        @navigate-kp="navigateKp"
        @toggle-question-expand="toggleQuestionExpand"
        @back-to-kp="activeMode = 'kp'"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { BookOpen, FolderTree, ListChecks } from 'lucide-vue-next'
import { api } from '@/api/client'
import { useCartridgesStore } from '@/stores/cartridges'
import type { KnowledgePoint, Question } from '@/types'
import EmptyState from '@/components/common/EmptyState.vue'
import AppButton from '@/components/common/AppButton.vue'
import KnowledgeOutlineSidebar from '@/components/knowledge/KnowledgeOutlineSidebar.vue'
import KnowledgePointListPane from '@/components/knowledge/KnowledgePointListPane.vue'
import KnowledgeDetailWorkbench from '@/components/knowledge/KnowledgeDetailWorkbench.vue'

const route = useRoute()
const router = useRouter()
const cartridgesStore = useCartridgesStore()

const loading = ref(true)
const detailLoading = ref(false)
const tree = ref<any[]>([])
const selectedSubjectKey = ref('')
const minImportance = ref(0)
const searchQuery = ref('')

const selectedChapter = ref<any | null>(null)
const currentSubjectName = ref('')
const activeKpDetail = ref<KnowledgePoint | null>(null)
const chapterQuestions = ref<Question[]>([])
const activeMode = ref<'kp' | 'questions'>('kp')
const mobileTab = ref<'outline' | 'kps' | 'detail'>('kps')
const workbenchRef = ref<InstanceType<typeof KnowledgeDetailWorkbench> | null>(null)

// 关联考题就地展开与缓存（键统一使用字符串化 ref_id / id，兼容卡带 crq-...）
const expandedQuestionIds = ref<Set<string>>(new Set())
const questionDetailCache = ref<Map<string, Question>>(new Map())
const loadingQuestionDetail = ref<string | null>(null)

const isMobile = computed(() => typeof window !== 'undefined' && window.innerWidth < 1024)

const allFlatKps = computed(() => {
  const list: any[] = []
  for (const sub of tree.value) {
    for (const ch of sub.chapters || []) {
      for (const sch of ch.sub_chapters || []) {
        for (const kp of sch.knowledge_points || []) {
          list.push({ ...kp, subject_id: sub.id, subject_name: sub.name, chapter_id: sch.id, chapter_name: sch.name })
        }
      }
      for (const kp of ch.direct_kps || []) {
        list.push({ ...kp, subject_id: sub.id, subject_name: sub.name, chapter_id: ch.id, chapter_name: ch.name })
      }
    }
  }
  return list
})

const totalKpCount = computed(() => allFlatKps.value.length)

const filteredTree = computed(() => {
  if (!selectedSubjectKey.value) return tree.value
  return tree.value.filter(s => String(s.id) === selectedSubjectKey.value)
})

function filterKpsByImportance(kps: any[]) {
  if (!Array.isArray(kps)) return []
  if (minImportance.value <= 0) return kps
  return kps.filter(kp => (kp.importance || 0) >= minImportance.value)
}

const searchFilteredKps = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  if (!q) return []
  return allFlatKps.value.filter(kp => {
    if (selectedSubjectKey.value && String(kp.subject_id) !== selectedSubjectKey.value) return false
    if (minImportance.value > 0 && (kp.importance || 0) < minImportance.value) return false
    return (kp.name || '').toLowerCase().includes(q) || (kp.chapter_name || '').toLowerCase().includes(q)
  })
})

const currentChapterKps = computed(() => {
  if (!selectedChapter.value) return []
  const list = selectedChapter.value.knowledge_points || selectedChapter.value.direct_kps || []
  return filterKpsByImportance(list)
})

const currentKpIndex = computed(() => {
  if (!activeKpDetail.value) return -1
  return currentChapterKps.value.findIndex(k => String(k.id) === String(activeKpDetail.value?.id))
})

function getQKey(q: any): string {
  return String(q?.ref_id ?? q?.id ?? '')
}

function questionRoute(q: any) {
  const refId = q?.ref_id || q?.id
  return {
    path: `/questions/${refId}`,
    query: {
      from: 'tree',
      subject: selectedSubjectKey.value || undefined,
      chapter: selectedChapter.value?.id ? String(selectedChapter.value.id) : undefined,
      kp: activeKpDetail.value?.id ? String(activeKpDetail.value.id) : undefined,
    },
  }
}

async function fetchChapterQuestions(chapterId: string | number) {
  if (!chapterId) {
    chapterQuestions.value = []
    return
  }
  try {
    const res = await api.getQuestions({
      chapter: String(chapterId),
      page_size: 50,
      ...(cartridgesStore.scopeQueryParams || {}),
    })
    chapterQuestions.value = res.results || []
  } catch {
    chapterQuestions.value = []
  }
}

async function loadKpDetail(id: string | number) {
  detailLoading.value = true
  try {
    activeKpDetail.value = await api.getKnowledgePointDetail(id)
    nextTick(() => {
      workbenchRef.value?.scrollToTop()
    })
  } catch (e) {
    console.error('Failed to load KP detail:', e)
  } finally {
    detailLoading.value = false
  }
}

async function selectKp(kp: any) {
  activeMode.value = 'kp'
  await loadKpDetail(kp.id)
  if (isMobile.value) mobileTab.value = 'detail'
}

async function selectChapter(ch: any, sub: any) {
  selectedChapter.value = ch
  currentSubjectName.value = sub?.name || ''
  void fetchChapterQuestions(ch.id)
  const kps = filterKpsByImportance(ch.knowledge_points || ch.direct_kps || [])
  if (kps.length > 0) {
    await selectKp(kps[0])
  } else {
    activeKpDetail.value = null
  }
  if (isMobile.value) mobileTab.value = 'kps'
}

function handleTopChapterClick(ch: any, sub: any) {
  if (ch.sub_chapters?.length) {
    void selectChapter(ch.sub_chapters[0], sub)
  } else {
    void selectChapter(ch, sub)
  }
}

function onSelectSubjectKey(key: string) {
  selectedSubjectKey.value = key
  const target = key ? tree.value.find(s => String(s.id) === key) : tree.value[0]
  if (target?.chapters?.length) {
    handleTopChapterClick(target.chapters[0], target)
  }
}

async function selectKpDirect(kp: any) {
  for (const sub of tree.value) {
    for (const ch of sub.chapters || []) {
      if (String(ch.id) === String(kp.chapter_id)) {
        selectedChapter.value = ch
        currentSubjectName.value = sub.name
        void fetchChapterQuestions(ch.id)
        await selectKp(kp)
        return
      }
      for (const sch of ch.sub_chapters || []) {
        if (String(sch.id) === String(kp.chapter_id)) {
          selectedChapter.value = sch
          currentSubjectName.value = sub.name
          void fetchChapterQuestions(sch.id)
          await selectKp(kp)
          return
        }
      }
    }
  }
  await selectKp(kp)
}

function navigateKp(step: number) {
  const nextIdx = currentKpIndex.value + step
  if (nextIdx >= 0 && nextIdx < currentChapterKps.value.length) {
    void selectKp(currentChapterKps.value[nextIdx])
  }
}

function openChapterQuestions() {
  activeMode.value = 'questions'
  if (isMobile.value) mobileTab.value = 'detail'
  nextTick(() => {
    workbenchRef.value?.scrollToTop()
  })
}

async function toggleQuestionExpand(refId: string) {
  const next = new Set(expandedQuestionIds.value)
  if (next.has(refId)) {
    next.delete(refId)
    expandedQuestionIds.value = next
    return
  }
  next.add(refId)
  expandedQuestionIds.value = next

  if (!questionDetailCache.value.has(refId)) {
    try {
      loadingQuestionDetail.value = refId
      const full = await api.getQuestionDetail(refId)
      questionDetailCache.value.set(refId, full)
    } catch (e) {
      console.error('Failed to load question detail:', e)
    } finally {
      loadingQuestionDetail.value = null
    }
  }
}

function getQuestionAnswer(q: Question): string {
  const cached = questionDetailCache.value.get(getQKey(q))
  return cached?.answer || q.answer || ''
}

function getQuestionAnalysis(q: Question): string {
  const cached = questionDetailCache.value.get(getQKey(q))
  return cached?.analysis || q.analysis || ''
}

function getQuestionTrap(q: Question): string {
  const cached = questionDetailCache.value.get(getQKey(q))
  return cached?.trap_analysis || q.trap_analysis || ''
}

function getQuestionDiagram(q: Question): string | null {
  const cached = questionDetailCache.value.get(getQKey(q))
  return cached?.image || q.image || null
}

function getQuestionAnswerImage(q: Question): string | null {
  const cached = questionDetailCache.value.get(getQKey(q))
  return cached?.answer_image || q.answer_image || null
}

function handleKeydown(e: KeyboardEvent) {
  const tag = (document.activeElement as HTMLElement)?.tagName?.toLowerCase()
  if (tag === 'input' || tag === 'textarea' || tag === 'select') return
  if (e.metaKey || e.ctrlKey || e.altKey) return
  if (activeMode.value !== 'kp') return

  if (e.key === 'ArrowDown') {
    e.preventDefault()
    navigateKp(1)
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    navigateKp(-1)
  }
}

async function fetchTree() {
  loading.value = true
  try {
    const res = await api.getKnowledgeTree(cartridgesStore.scopeQueryParams)
    tree.value = res.tree || []

    if (tree.value.length === 0) {
      selectedChapter.value = null
      activeKpDetail.value = null
      chapterQuestions.value = []
      return
    }

    // 优先处理 URL 穿透参数（支持 ?subject=、?kp=、?kp_id=、?q=）
    const qSub = String(route.query.subject || '').trim()
    if (qSub && tree.value.some(s => String(s.id) === qSub)) {
      selectedSubjectKey.value = qSub
    }

    const qKp = String(route.query.kp_id || route.query.kp || '').trim()
    if (qKp) {
      const found = allFlatKps.value.find(k => String(k.id) === qKp)
      if (found) {
        await selectKpDirect(found)
        return
      }
      await loadKpDetail(qKp)
      return
    }

    if (route.query.q) {
      searchQuery.value = String(route.query.q)
    }

    // 若 URL 指定了学科，优先定位该学科的首个含考点章节
    const searchSubs = selectedSubjectKey.value
      ? tree.value.filter(s => String(s.id) === selectedSubjectKey.value)
      : tree.value

    for (const sub of searchSubs) {
      for (const ch of sub.chapters || []) {
        for (const sch of ch.sub_chapters || []) {
          if (sch.knowledge_points?.length) {
            await selectChapter(sch, sub)
            return
          }
        }
        if (ch.direct_kps?.length) {
          await selectChapter(ch, sub)
          return
        }
      }
    }
    const firstSub = searchSubs[0] || tree.value[0]
    if (firstSub?.chapters?.length) {
      handleTopChapterClick(firstSub.chapters[0], firstSub)
    }
  } catch (e) {
    console.error('Failed to fetch knowledge tree:', e)
  } finally {
    loading.value = false
  }
}

watch(() => cartridgesStore.revision, () => {
  selectedSubjectKey.value = ''
  void fetchTree()
})

watch(() => route.query.kp_id || route.query.kp, async (newKp) => {
  const idStr = String(newKp || '').trim()
  if (!idStr || String(activeKpDetail.value?.id) === idStr) return
  const found = allFlatKps.value.find(k => String(k.id) === idStr)
  if (found) await selectKpDirect(found)
  else await loadKpDetail(idStr)
})

onMounted(() => {
  void fetchTree()
  window.addEventListener('keydown', handleKeydown)
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeydown)
})
</script>
