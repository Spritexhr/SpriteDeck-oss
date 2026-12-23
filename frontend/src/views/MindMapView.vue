<template>
  <div class="h-[calc(100vh-3.5rem)] flex flex-col relative overflow-hidden -my-5 sm:-my-6 -mx-4 sm:-mx-6 lg:-mx-8">
    <!-- 阶段 1：导图库引导页（未选导图前不挂载画布） -->
    <MindMapGallery
      v-if="stage === 'gallery'"
      :subject-chips="subjectChips"
      :subject-filter="subjectFilter"
      :gallery-query="galleryQuery"
      :list-loading="listLoading"
      :list-error="listError"
      :gallery-sections="gallerySections"
      @update:subject-filter="subjectFilter = $event"
      @update:gallery-query="galleryQuery = $event"
      @create="openCreateModal"
      @enter-map="enterMap"
      @retry="loadMapList()"
      @clear-filter="clearGalleryFilter"
    />

    <!-- 阶段 2：思维导图画布工作台 -->
    <template v-else>
      <MindMapToolbar
        :current-map-id="currentMapId"
        :current-map-title="currentMapTitle"
        :is-current-system-map="isCurrentSystemMap"
        :map-select-groups="mapSelectGroups"
        :has-active-node="Boolean(activeNode)"
        :is-root-active="isRootActive"
        :is-saving="isSaving"
        :is-exporting="isExporting"
        :has-unsaved-changes="hasUnsavedChanges"
        :can-undo="canUndo"
        :can-redo="canRedo"
        :current-theme="currentTheme"
        :current-layout="currentLayout"
        :current-line-style="currentLineStyle"
        :rainbow-lines-enabled="rainbowLinesEnabled"
        @back-to-gallery="backToGallery"
        @select-map="onMapSelectChange"
        @create="openCreateModal()"
        @normalize-formulas="handleNormalizeFormulas"
        @delete-map="handleDeleteCurrentMap"
        @add-child="addChildNode"
        @add-sibling="addSiblingNode"
        @remove-node="handleRemoveNode"
        @undo="undo"
        @redo="redo"
        @open-node-drawer="openActiveNodeDrawer"
        @save="handleSaveMindMap"
        @change-theme="changeTheme"
        @change-layout="changeLayout"
        @change-line-style="changeLineStyle"
        @toggle-rainbow="toggleRainbowLines"
        @fit-view="fitView"
        @export="handleExportMindMap"
      />

      <!-- 画布主体（底色无缝跟随当前主题） -->
      <div
        class="flex-1 relative w-full h-full overflow-hidden transition-colors duration-300"
        :style="{ backgroundColor: currentThemeMeta.canvasBg }"
      >
        <!-- simple-mind-map 挂载容器 -->
        <div
          ref="mountRef"
          class="w-full h-full cursor-grab active:cursor-grabbing outline-none select-none"
        ></div>

        <!-- 编辑节点时的顶部实时 LaTeX 预览与快捷公式输入浮条 -->
        <MindMapFormulaEditBar
          :visible="isEditingNode"
          :raw-text="editingRawText"
          :is-dark="isDarkTheme"
          @insert="insertLatexSnippet"
        />

        <!-- 加载遮罩 -->
        <div
          v-if="loading"
          class="absolute inset-0 backdrop-blur-apple flex flex-col items-center justify-center gap-3 z-30"
          :class="isDarkTheme ? 'bg-[#16191F]/80' : 'bg-white/70'"
        >
          <div class="w-8 h-8 rounded-full border-2 border-apple-blue border-t-transparent animate-spin"></div>
          <span
            class="text-xs font-semibold"
            :class="isDarkTheme ? 'text-white/80' : 'text-apple-gray-600'"
          >
            正在加载思维导图画布与公式字体...
          </span>
        </div>

        <!-- 底部快捷提示、层级展开与缩放浮动控制条 -->
        <MindMapCanvasControls
          :is-dark="isDarkTheme"
          :has-active-node="Boolean(activeNode)"
          :has-unsaved-changes="hasUnsavedChanges"
          :zoom-display="currentZoomDisplay"
          @open-node-drawer="openActiveNodeDrawer"
          @expand-level="expandToLevel"
          @zoom-out="zoomOut"
          @zoom-reset="zoomReset"
          @zoom-in="zoomIn"
          @fit-view="fitView"
        />

        <!-- 右侧板块错题复盘与动态挂接抽屉 -->
        <MindMapNodeDrawer
          :open="isDrawerOpen"
          :loading="drawerLoading"
          :current-map-title="currentMapTitle"
          :selected-node-data="selectedNodeData"
          :drawer-node-detail="drawerNodeDetail"
          @close="closeDrawer"
          @open-link-modal="openLinkMistakeModal"
          @review-mistake="handleReviewMistake"
          @toggle-star="handleToggleStar"
          @toggle-resolve="handleToggleResolve"
          @unlink-mistake="handleRemoveMistakeFromNode"
        />
      </div>
    </template>

    <!-- 新建思维导图弹窗 -->
    <MindMapCreateModal
      v-model="showCreateModal"
      :form="newMapForm"
      :subjects-list="subjectsList"
      :available-chapters="availableChapters"
      :is-creating="isCreating"
      @subject-change="onNewMapSubjectChange"
      @submit="handleCreateMindMapSubmit"
    />

    <!-- 连接错题弹窗 -->
    <MindMapLinkMistakeModal
      v-model="showLinkModal"
      :node-title="selectedNodeData?.raw_text || selectedNodeData?.text || ''"
      :candidate-search="candidateSearch"
      :candidate-loading="candidateLoading"
      :candidate-list="candidateList"
      @update:candidate-search="onCandidateSearchInput"
      @toggle-link="toggleCandidateLink"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, nextTick } from 'vue'
import { api } from '@/api/client'
import type { MindMapListResponse } from '@/types'
import { useFeedback } from '@/composables/useFeedback'
import { useMindMapCanvas } from '@/composables/useMindMapCanvas'
import { useMindMapDrawer } from '@/composables/useMindMapDrawer'
import {
  buildMapSelectGroups,
  buildSubjectChips,
  collectMindMapSections,
  extractSubjectsFromMapList,
  filterGallerySections,
  hydrateTreeForRender,
} from '@/utils/mindmapFormat'
import MindMapGallery from '@/components/mindmap/MindMapGallery.vue'
import MindMapToolbar from '@/components/mindmap/MindMapToolbar.vue'
import MindMapFormulaEditBar from '@/components/mindmap/MindMapFormulaEditBar.vue'
import MindMapCanvasControls from '@/components/mindmap/MindMapCanvasControls.vue'
import MindMapNodeDrawer from '@/components/mindmap/MindMapNodeDrawer.vue'
import MindMapCreateModal, { type NewMindMapForm } from '@/components/mindmap/MindMapCreateModal.vue'
import MindMapLinkMistakeModal from '@/components/mindmap/MindMapLinkMistakeModal.vue'

const { toast, confirmDialog } = useFeedback()

// 阶段与列表状态
const stage = ref<'gallery' | 'canvas'>('gallery')
const listLoading = ref(true)
const listError = ref('')
const loading = ref(false)
const isSaving = ref(false)
const subjectFilter = ref<number | 'all' | 'none'>('all')
const galleryQuery = ref('')

const mindMapList = ref<MindMapListResponse>({
  system_maps: [],
  user_maps: [],
  total_user_maps: 0,
})
const currentMapId = ref('')
const committedMapId = ref('')
const currentMapTitle = ref('')
const currentMapSubjectId = ref<number | null>(null)
const subjectsList = ref<Array<{ id: number; name: string }>>([])
const availableChapters = ref<Array<{ id: number; name: string }>>([])

// 新建导图弹窗状态
const showCreateModal = ref(false)
const isCreating = ref(false)
const newMapForm = ref<NewMindMapForm>({
  title: '',
  subject_id: null,
  description: '',
  init_mode: 'blank',
  chapter_id: null,
})

const isCurrentSystemMap = computed(() => String(currentMapId.value).startsWith('system-'))

// 画布引擎 Composable
const {
  mountRef,
  currentTheme,
  currentThemeMeta,
  isDarkTheme,
  currentLayout,
  currentLineStyle,
  rainbowLinesEnabled,
  currentZoomDisplay,
  activeNode,
  isRootActive,
  hasUnsavedChanges,
  canUndo,
  canRedo,
  isExporting,
  isEditingNode,
  editingRawText,
  beginLoad,
  isCurrentLoad,
  hasInstance,
  attachResizeObserver,
  handleContainerResize,
  renderMindMap,
  destroyMindMap: destroyCanvasInstance,
  addChildNode,
  addSiblingNode,
  removeActiveNode,
  undo,
  redo,
  expandToLevel,
  insertLatexSnippet,
  getSanitizedTreeData,
  normalizeAllNodeFormulas,
  fitView,
  zoomIn,
  zoomOut,
  zoomReset,
  changeTheme,
  changeLineStyle,
  toggleRainbowLines,
  changeLayout,
  exportMindMap,
  focusActiveNodeForDrawer,
  refreshActiveNodeTag,
} = useMindMapCanvas({
  isCanvasActive: () => stage.value === 'canvas',
  onSaveShortcut: () => handleSaveMindMap(),
})

// 右侧节点抽屉与错题挂接 Composable
const {
  selectedNodeData,
  isDrawerOpen,
  drawerLoading,
  drawerNodeDetail,
  showLinkModal,
  candidateSearch,
  candidateLoading,
  candidateList,
  openActiveNodeDrawer,
  closeDrawer,
  handleRemoveMistakeFromNode,
  openLinkMistakeModal,
  onCandidateSearchInput,
  toggleCandidateLink,
  handleReviewMistake,
  handleToggleStar,
  handleToggleResolve,
} = useMindMapDrawer({
  activeNode,
  currentMapSubjectId,
  hasUnsavedChanges,
  focusActiveNodeForDrawer,
  refreshActiveNodeTag,
  handleContainerResize,
})

// 学科筛选标签与分组计算
const allSections = computed(() => collectMindMapSections(mindMapList.value))
const subjectChips = computed(() => buildSubjectChips(allSections.value, mindMapList.value))
const gallerySections = computed(() =>
  filterGallerySections(allSections.value, subjectFilter.value, galleryQuery.value),
)
const mapSelectGroups = computed(() => buildMapSelectGroups(allSections.value))

function clearGalleryFilter() {
  galleryQuery.value = ''
  subjectFilter.value = 'all'
}

function syncSubjectsFromList() {
  const subjects = extractSubjectsFromMapList(mindMapList.value)
  if (subjects.length > 0) subjectsList.value = subjects
}

async function loadMapList(targetMapId?: string) {
  try {
    listError.value = ''
    if (!targetMapId) listLoading.value = true
    const res = await api.getMindMapList()
    mindMapList.value = res
    syncSubjectsFromList()
    if (targetMapId) await enterMap(String(targetMapId))
  } catch (e) {
    console.error('加载思维导图列表失败:', e)
    listError.value = '导图列表加载失败，请稍后重试'
  } finally {
    listLoading.value = false
  }
}

function destroyMindMap() {
  destroyCanvasInstance()
  closeDrawer()
}

async function enterMap(mapId: string) {
  if (!mapId) return
  currentMapId.value = mapId
  stage.value = 'canvas'
  await nextTick()
  attachResizeObserver()
  await loadMindMapTree(mapId)
}

async function loadMindMapTree(mapId: string) {
  const token = beginLoad()
  try {
    loading.value = true
    activeNode.value = null
    const res = await api.getMindMapTree({ map_id: mapId })
    if (!isCurrentLoad(token) || stage.value !== 'canvas') return

    await nextTick()
    if (!isCurrentLoad(token) || stage.value !== 'canvas') return
    hydrateTreeForRender(res.root)
    await renderMindMap(res.root, token)
    if (!isCurrentLoad(token) || stage.value !== 'canvas') return

    currentMapTitle.value = res.map_info.title
    currentMapSubjectId.value = res.map_info.subject_id || null
    if (Array.isArray(res.subjects) && res.subjects.length > 0) {
      subjectsList.value = res.subjects
    }
    committedMapId.value = mapId
    hasUnsavedChanges.value = false
  } catch (e) {
    console.error('加载导图树数据失败:', e)
    if (isCurrentLoad(token)) {
      destroyCanvasInstance()
      toast.error('这张导图加载失败，已回到导图库')
      hasUnsavedChanges.value = false
      currentMapId.value = ''
      committedMapId.value = ''
      stage.value = 'gallery'
    }
  } finally {
    if (isCurrentLoad(token)) loading.value = false
  }
}

async function backToGallery() {
  if (hasUnsavedChanges.value) {
    const confirmed = await confirmDialog({
      title: '放弃未保存的修改？',
      message: '当前思维导图有未保存的修改，离开将丢失修改，是否确定离开？',
      confirmText: '确定离开',
      cancelText: '留下继续编辑',
      danger: true,
    })
    if (!confirmed) return
  }
  destroyMindMap()
  hasUnsavedChanges.value = false
  currentMapId.value = ''
  committedMapId.value = ''
  currentMapTitle.value = ''
  stage.value = 'gallery'
}

async function onMapSelectChange(nextId: string) {
  currentMapId.value = nextId
  if (hasUnsavedChanges.value) {
    const confirmed = await confirmDialog({
      title: '放弃未保存的修改并切换？',
      message: '当前思维导图有未保存的修改，切换将丢失修改，是否确定切换？',
      confirmText: '确定切换',
      cancelText: '取消',
      danger: true,
    })
    if (!confirmed) {
      currentMapId.value = committedMapId.value
      return
    }
    hasUnsavedChanges.value = false
  }
  closeDrawer()
  activeNode.value = null
  loadMindMapTree(nextId)
}

async function handleRemoveNode() {
  if (!hasInstance() || !activeNode.value || isRootActive.value) return
  const currentTitle = activeNode.value.nodeData.data.raw_text || activeNode.value.nodeData.data.text
  const confirmed = await confirmDialog({
    title: `删除板块「${currentTitle}」？`,
    message: '该板块及其下所有子板块都将从当前画布移除。',
    confirmText: '确认删除',
    cancelText: '取消',
    danger: true,
  })
  if (confirmed) {
    removeActiveNode()
    closeDrawer()
  }
}

async function handleSaveMindMap() {
  if (!hasInstance()) return
  if (isCurrentSystemMap.value) {
    toast.info('系统默认全景导图由考纲自动生成。如需自定义添加板块或错题，请点击【新建】并选择【从考纲章节导入】。', 4800)
    return
  }

  try {
    isSaving.value = true
    const currentData = getSanitizedTreeData()
    if (!currentData) return
    await api.saveMindMap(currentMapId.value, { structure_data: currentData })
    hasUnsavedChanges.value = false
    toast.success('思维导图与板块结构已保存到数据库')
  } catch (e) {
    console.error('保存导图失败:', e)
    toast.error('保存失败，请稍后重试')
  } finally {
    isSaving.value = false
  }
}

function handleNormalizeFormulas() {
  if (!hasInstance() || isCurrentSystemMap.value) return
  const updated = normalizeAllNodeFormulas()
  if (updated > 0) {
    toast.success(`已将 ${updated} 个节点的裸公式转为标准 LaTeX，请点击「保存」或按 ⌘S 写入数据库`, 4200)
  } else {
    toast.info('当前导图所有节点公式均已规范，无需转换')
  }
}

async function handleExportMindMap(format: 'png' | 'svg') {
  try {
    await exportMindMap(format, currentMapTitle.value)
    toast.success(format === 'png' ? '高清导图图片已开始下载' : '矢量 SVG 导图已开始下载')
  } catch (e) {
    console.error('导出导图失败:', e)
    toast.error('导出失败，请稍后重试')
  }
}

async function handleDeleteCurrentMap() {
  if (isCurrentSystemMap.value) return
  const confirmed = await confirmDialog({
    title: `删除思维导图「${currentMapTitle.value}」？`,
    message: '删除后该导图将从导图库移除，可在回收站中找回。',
    confirmText: '确认删除',
    cancelText: '取消',
    danger: true,
  })
  if (!confirmed) return
  try {
    await api.deleteMindMap(currentMapId.value)
    destroyMindMap()
    hasUnsavedChanges.value = false
    currentMapId.value = ''
    committedMapId.value = ''
    currentMapTitle.value = ''
    stage.value = 'gallery'
    toast.success('已删除思维导图')
    await loadMapList()
  } catch (e) {
    console.error('删除导图失败:', e)
    toast.error('删除导图失败，请重试')
  }
}

async function openCreateModal(subjectId?: number | null) {
  const preset = subjectId === undefined ? (subjectsList.value[0]?.id ?? null) : subjectId
  newMapForm.value = {
    title: '',
    subject_id: preset,
    description: '',
    init_mode: 'blank',
    chapter_id: null,
  }
  showCreateModal.value = true
  if (newMapForm.value.subject_id) fetchChaptersForSubject(newMapForm.value.subject_id)
}

async function onNewMapSubjectChange(subId: number | null) {
  if (subId) fetchChaptersForSubject(subId)
  else availableChapters.value = []
}

async function fetchChaptersForSubject(subId: number) {
  try {
    const meta = await api.getMeta()
    availableChapters.value = (meta.chapters || []).filter(
      (ch: any) => ch.subject_id === subId && !ch.parent_id,
    )
    if (availableChapters.value.length > 0) {
      newMapForm.value.chapter_id = availableChapters.value[0].id
    }
  } catch (e) {
    console.error('获取章节列表失败:', e)
  }
}

async function handleCreateMindMapSubmit() {
  if (!newMapForm.value.title.trim()) return
  try {
    isCreating.value = true
    const res = await api.createMindMap({
      title: newMapForm.value.title.trim(),
      subject_id: newMapForm.value.subject_id,
      description: newMapForm.value.description,
      init_mode: newMapForm.value.init_mode,
      chapter_id: newMapForm.value.chapter_id,
    })
    showCreateModal.value = false
    toast.success('已创建新导图')
    await loadMapList(res.id)
  } catch (e) {
    console.error('创建导图失败:', e)
    toast.error('创建导图失败，请重试')
  } finally {
    isCreating.value = false
  }
}

onMounted(() => {
  loadMapList()
})
</script>

<style scoped>
/* 宿主与画布全屏自适应，杜绝尺寸不一致导致的边缘截断撕裂 */
:deep(.smm-mind-map-container) {
  width: 100% !important;
  height: 100% !important;
  position: relative !important;
  overflow: hidden !important;
}

:deep(.smm-mind-map-container > svg) {
  width: 100% !important;
  height: 100% !important;
  overflow: visible !important;
}

/* 允许所有富文本容器溢出可见，防止不同 DPI / 缩放比例下次像素误差切字 */
:deep(foreignObject),
:deep(.smm-text-node-wrap) {
  overflow: visible !important;
}
</style>

<style>
/* 美化挂载于 document.body 的 simple-mind-map 原生编辑框（Apple 聚焦蓝环与柔和投影） */
.smm-node-edit-wrap {
  border-radius: 10px !important;
  padding: 6px 10px !important;
  box-shadow: 0 0 0 2px #0071e3, 0 12px 32px rgba(15, 23, 42, 0.18) !important;
  line-height: 1.55 !important;
  word-break: break-word !important;
  line-break: auto !important;
}
</style>
