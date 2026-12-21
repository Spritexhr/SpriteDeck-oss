/**
 * 思维导图节点错题抽屉与候选错题挂接 Composable
 *
 * 负责板块错题详情加载、候选错题防抖检索、考点/自定义节点错题挂接与解绑，
 * 以及抽屉内的复习打卡、标星与攻克状态切换。
 */
import { ref, watch, nextTick, onUnmounted, type Ref } from 'vue'
import { api } from '@/api/client'
import type {
  MindMapNodeDetailResponse,
  MindMapCandidateMistake,
  MistakeRecord,
} from '@/types'

export interface UseMindMapDrawerOptions {
  activeNode: Ref<any>
  currentMapSubjectId: Ref<number | null>
  hasUnsavedChanges: Ref<boolean>
  focusActiveNodeForDrawer: () => void
  refreshActiveNodeTag: () => void
  handleContainerResize: () => void
}

export function useMindMapDrawer(options: UseMindMapDrawerOptions) {
  const selectedNodeData = ref<any>(null)
  const isDrawerOpen = ref(false)
  const drawerLoading = ref(false)
  const drawerNodeDetail = ref<MindMapNodeDetailResponse | null>(null)

  const showLinkModal = ref(false)
  const candidateSearch = ref('')
  const candidateLoading = ref(false)
  const candidateList = ref<MindMapCandidateMistake[]>([])
  let candidateSearchTimer: ReturnType<typeof setTimeout> | null = null

  function openActiveNodeDrawer() {
    const data = options.activeNode.value?.nodeData?.data
    if (!data) return
    openDrawer(data)
  }

  async function openDrawer(nodeData: any) {
    selectedNodeData.value = nodeData
    isDrawerOpen.value = true
    drawerLoading.value = true
    options.focusActiveNodeForDrawer()

    const mistakeIds = (nodeData.mistake_ids || []).join(',')
    try {
      drawerNodeDetail.value = await api.getMindMapNodeMistakes({
        node_type: nodeData.node_type || 'custom_block',
        node_id: nodeData.db_id || null,
        mistake_ids: mistakeIds,
        node_name: nodeData.raw_text || nodeData.text,
      })
    } catch (e) {
      console.error('加载板块错题失败:', e)
    } finally {
      drawerLoading.value = false
    }
  }

  function closeDrawer() {
    isDrawerOpen.value = false
    drawerNodeDetail.value = null
    selectedNodeData.value = null
  }

  async function handleRemoveMistakeFromNode(mistakeId: number) {
    if (!options.activeNode.value || !selectedNodeData.value) return
    if (selectedNodeData.value.node_type === 'knowledge_point' && selectedNodeData.value.db_id) {
      await api.linkMistakeToKp(selectedNodeData.value.db_id, mistakeId, 'unlink')
    }
    const currentIds = options.activeNode.value.nodeData.data.mistake_ids || []
    options.activeNode.value.nodeData.data.mistake_ids = currentIds.filter(
      (id: number) => id !== mistakeId,
    )

    if (drawerNodeDetail.value) {
      drawerNodeDetail.value.mistakes = drawerNodeDetail.value.mistakes.filter(
        m => m.id !== mistakeId,
      )
      drawerNodeDetail.value.total = drawerNodeDetail.value.mistakes.length
      drawerNodeDetail.value.unresolved_count = drawerNodeDetail.value.mistakes.filter(
        m => !m.is_resolved,
      ).length
    }
    options.refreshActiveNodeTag()
    options.hasUnsavedChanges.value = true
  }

  function openLinkMistakeModal() {
    showLinkModal.value = true
    fetchCandidates()
  }

  function onCandidateSearchInput(val: string) {
    candidateSearch.value = val
    fetchCandidates()
  }

  function fetchCandidates() {
    if (candidateSearchTimer) clearTimeout(candidateSearchTimer)
    candidateSearchTimer = setTimeout(async () => {
      if (!selectedNodeData.value) return
      try {
        candidateLoading.value = true
        const currentIds = (selectedNodeData.value.mistake_ids || []).join(',')
        const res = await api.getCandidateMistakes({
          kp_id:
            selectedNodeData.value.node_type === 'knowledge_point'
              ? selectedNodeData.value.db_id
              : null,
          subject_id: options.currentMapSubjectId.value,
          q: candidateSearch.value.trim(),
          current_mistake_ids: currentIds,
        })
        candidateList.value = res.results
      } catch (e) {
        console.error('加载候选错题失败:', e)
      } finally {
        candidateLoading.value = false
      }
    }, 200)
  }

  async function toggleCandidateLink(cand: MindMapCandidateMistake) {
    if (!options.activeNode.value || !selectedNodeData.value) return
    if (cand.is_linked) {
      await handleRemoveMistakeFromNode(cand.id)
      cand.is_linked = false
      return
    }

    if (selectedNodeData.value.node_type === 'knowledge_point' && selectedNodeData.value.db_id) {
      await api.linkMistakeToKp(selectedNodeData.value.db_id, cand.id, 'link')
    }
    const currentIds = options.activeNode.value.nodeData.data.mistake_ids || []
    if (!currentIds.includes(cand.id)) {
      currentIds.push(cand.id)
      options.activeNode.value.nodeData.data.mistake_ids = currentIds
    }
    cand.is_linked = true

    openDrawer(options.activeNode.value.nodeData.data)
    options.refreshActiveNodeTag()
    options.hasUnsavedChanges.value = true
  }

  async function handleReviewMistake(m: MistakeRecord) {
    try {
      const res = await api.reviewMistake(m.id, true)
      if (res.success) {
        m.review_count += 1
        m.mastery_level = res.mistake.mastery_level
        m.mastery_level_display = res.mistake.mastery_level_display
      }
    } catch (e) {
      console.error('复习打卡失败:', e)
    }
  }

  async function handleToggleStar(m: MistakeRecord) {
    try {
      const res = await api.toggleMistakeStar(m.id)
      if (res.success) m.is_starred = res.is_starred
    } catch (e) {
      console.error('切换标星失败:', e)
    }
  }

  async function handleToggleResolve(m: MistakeRecord) {
    try {
      const res = await api.toggleMistakeResolve(m.id)
      if (res.success) {
        m.is_resolved = res.is_resolved
        m.mastery_level = res.mastery_level
        if (drawerNodeDetail.value) {
          drawerNodeDetail.value.unresolved_count += m.is_resolved ? -1 : 1
        }
      }
    } catch (e) {
      console.error('切换攻克状态失败:', e)
    }
  }

  // 抽屉展开/关闭动画后自适应重绘画布
  watch(isDrawerOpen, () => {
    nextTick(() => {
      setTimeout(options.handleContainerResize, 350)
    })
  })

  onUnmounted(() => {
    if (candidateSearchTimer) clearTimeout(candidateSearchTimer)
  })

  return {
    selectedNodeData,
    isDrawerOpen,
    drawerLoading,
    drawerNodeDetail,
    showLinkModal,
    candidateSearch,
    candidateLoading,
    candidateList,
    openActiveNodeDrawer,
    openDrawer,
    closeDrawer,
    handleRemoveMistakeFromNode,
    openLinkMistakeModal,
    onCandidateSearchInput,
    toggleCandidateLink,
    handleReviewMistake,
    handleToggleStar,
    handleToggleResolve,
  }
}
