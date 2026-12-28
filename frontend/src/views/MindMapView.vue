<template>
  <div class="h-full flex flex-col relative overflow-hidden bg-surface-canvas dark:bg-dark-surface-canvas">
    <!-- 阶段 1：导图库引导页 -->
    <MindMapGallery
      v-if="stage === 'gallery'"
      :subject-chips="subjectChips"
      :subject-filter="subjectFilter"
      :gallery-query="galleryQuery"
      :list-loading="listLoading"
      :list-error="listError"
      :gallery-sections="gallerySections"
      :cartridge-maps="cartridgeMaps"
      @update:subject-filter="subjectFilter = $event"
      @update:gallery-query="galleryQuery = $event"
      @create="openCreateModal"
      @enter-map="enterMap"
      @retry="loadMapList()"
      @clear-filter="clearGalleryFilter"
    />

    <!-- 阶段 2：思维导图画布工作台 -->
    <template v-else>
      <!-- 卡带只读提示条 + 一键复刻 -->
      <div
        v-if="isCurrentCartridgeMap"
        class="px-4 py-2 bg-surface-inset dark:bg-dark-surface-inset border-b border-border-subtle dark:border-dark-border-subtle flex flex-wrap items-center justify-between gap-2 text-xs shrink-0 z-20"
      >
        <div class="flex items-center gap-2 text-ink-primary dark:text-dark-ink-primary font-medium min-w-0">
          <Layers class="w-4 h-4 text-accent dark:text-accent-dark shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span class="truncate">
            当前为卡带只读快照导图「<span class="font-semibold">{{ currentMapSourceMeta?.cartridge_title || currentMapTitle }}</span>」
            <template v-if="currentMapSourceMeta?.version"> <span class="font-mono">v{{ currentMapSourceMeta.version }}</span></template>
            · 画布修改不会保存至原卡带
          </span>
        </div>
        <AppButton
          v-if="canForkCurrentMap"
          variant="primary"
          size="xs"
          :loading="isForking"
          @click="handleForkCurrentMap"
        >
          复刻为我的导图
        </AppButton>
      </div>

      <MindMapToolbar
        :current-map-id="currentMapId"
        :current-map-title="currentMapTitle"
        :is-current-system-map="isCurrentSystemMap || isCurrentCartridgeMap"
        :map-select-groups="mapSelectGroups"
        :has-active-node="Boolean(activeNode)"
        :is-root-active="isRootActive"
        :is-saving="isSaving"
        :is-exporting="isExporting"
        :has-unsaved-changes="isCurrentCartridgeMap ? false : hasUnsavedChanges"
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
        @add-child="onToolbarMutate('child')"
        @add-sibling="onToolbarMutate('sibling')"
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

      <!-- 画布主体 -->
      <div
        class="flex-1 relative w-full h-full overflow-hidden transition-colors duration-300"
        :style="{ backgroundColor: currentThemeMeta.canvasBg }"
      >
        <div
          ref="mountRef"
          class="w-full h-full cursor-grab active:cursor-grabbing outline-none select-none"
        ></div>

        <MindMapFormulaEditBar
          :visible="isEditingNode && !isCurrentCartridgeMap"
          :raw-text="editingRawText"
          :is-dark="isDarkTheme"
          @insert="insertLatexSnippet"
        />

        <div
          v-if="loading"
          class="absolute inset-0 backdrop-blur-[2px] flex flex-col items-center justify-center gap-3 z-30"
          :class="isDarkTheme ? 'bg-[#262624]/85' : 'bg-[#FAF9F5]/85'"
        >
          <div
            class="w-7 h-7 rounded-full border-2 border-t-transparent animate-spin"
            :class="isDarkTheme ? 'border-accent-dark' : 'border-accent'"
          ></div>
          <span
            class="text-xs font-medium"
            :class="isDarkTheme ? 'text-dark-ink-secondary' : 'text-ink-secondary'"
          >
            正在加载思维导图画布与公式字体...
          </span>
        </div>

        <MindMapCanvasControls
          :is-dark="isDarkTheme"
          :has-active-node="Boolean(activeNode)"
          :has-unsaved-changes="!isCurrentCartridgeMap && hasUnsavedChanges"
          :zoom-display="currentZoomDisplay"
          @open-node-drawer="openActiveNodeDrawer"
          @expand-level="expandToLevel"
          @zoom-out="zoomOut"
          @zoom-reset="zoomReset"
          @zoom-in="zoomIn"
          @fit-view="fitView"
        />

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

    <MindMapCreateModal
      v-model="showCreateModal"
      :form="newMapForm"
      :subjects-list="subjectsList"
      :available-chapters="availableChapters"
      :is-creating="isCreating"
      @subject-change="onNewMapSubjectChange"
      @submit="handleCreateMindMapSubmit"
    />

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
import { ref, computed, onMounted, nextTick, watch } from 'vue'
import { Layers } from 'lucide-vue-next'
import { api } from '@/api/client'
import { useCartridgesStore } from '@/stores/cartridges'
import type { MindMapListItem, MindMapListResponse } from '@/types'
import { useFeedback } from '@/composables/useFeedback'
import { useTheme } from '@/composables/useTheme'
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
import AppButton from '@/components/common/AppButton.vue'
import MindMapGallery from '@/components/mindmap/MindMapGallery.vue'
import MindMapToolbar from '@/components/mindmap/MindMapToolbar.vue'
import MindMapFormulaEditBar from '@/components/mindmap/MindMapFormulaEditBar.vue'
import MindMapCanvasControls from '@/components/mindmap/MindMapCanvasControls.vue'
import MindMapNodeDrawer from '@/components/mindmap/MindMapNodeDrawer.vue'
import MindMapCreateModal, { type NewMindMapForm } from '@/components/mindmap/MindMapCreateModal.vue'
import MindMapLinkMistakeModal from '@/components/mindmap/MindMapLinkMistakeModal.vue'

const { toast, confirmDialog } = useFeedback()
const { isDark: isGlobalDark } = useTheme()
const cartridgesStore = useCartridgesStore()

const stage = ref<'gallery' | 'canvas'>('gallery')
const listLoading = ref(true)
const listError = ref('')
const loading = ref(false)
const isSaving = ref(false)
const isForking = ref(false)
const subjectFilter = ref<number | 'all' | 'none'>('all')
const galleryQuery = ref('')

const mindMapList = ref<MindMapListResponse & { cartridge_maps?: any[] }>({
  system_maps: [],
  user_maps: [],
  cartridge_maps: [],
  total_user_maps: 0,
})
const currentMapId = ref('')
const committedMapId = ref('')
const currentMapTitle = ref('')
const currentMapSubjectId = ref<number | null>(null)
const currentMapSourceMeta = ref<any>(null)
const subjectsList = ref<Array<{ id: number; name: string }>>([])
const availableChapters = ref<Array<{ id: number; name: string }>>([])

const showCreateModal = ref(false)
const isCreating = ref(false)
const newMapForm = ref<NewMindMapForm>({
  title: '',
  subject_id: null,
  description: '',
  init_mode: 'blank',
  chapter_id: null,
})

const cartridgeMaps = computed<MindMapListItem[]>(() => (mindMapList.value as any).cartridge_maps || [])
const isCurrentSystemMap = computed(() => String(currentMapId.value).startsWith('system-'))
const isCurrentCartridgeMap = computed(() => String(currentMapId.value).startsWith('crm-'))
const canForkCurrentMap = computed(() => {
  if (!isCurrentCartridgeMap.value) return false
  const listed = cartridgeMaps.value.find(m => String(m.id) === String(currentMapId.value)) as any
  const meta = currentMapSourceMeta.value || listed?.source_meta
  return Boolean(meta?.allow_fork !== false)
})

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

const allSections = computed(() => collectMindMapSections(mindMapList.value))
const subjectChips = computed(() => buildSubjectChips(allSections.value, mindMapList.value))
const gallerySections = computed(() =>
  filterGallerySections(allSections.value, subjectFilter.value, galleryQuery.value),
)
const mapSelectGroups = computed(() => {
  const groups = buildMapSelectGroups(allSections.value)
  if (cartridgeMaps.value.length > 0) {
    groups.push({ label: '来自已插卡带（只读）', maps: cartridgeMaps.value })
  }
  return groups
})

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
    const res = await api.getMindMapList(cartridgesStore.scopeQueryParams)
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

function syncCanvasThemeWithGlobal(dark: boolean) {
  if (dark && !isDarkTheme.value) {
    changeTheme('obsidianFocus')
  } else if (!dark && currentTheme.value === 'obsidianFocus') {
    changeTheme('appleRainbow')
  }
}

async function enterMap(mapId: string) {
  if (!mapId) return
  syncCanvasThemeWithGlobal(isGlobalDark.value)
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

    // 等画布首次重测与居中回调稳定后自适应全景，避免大导图或长分支裁出视口
    setTimeout(() => {
      if (isCurrentLoad(token) && stage.value === 'canvas' && hasInstance()) {
        fitView()
      }
    }, 450)

    currentMapTitle.value = res.map_info.title
    currentMapSubjectId.value = res.map_info.subject_id || null
    currentMapSourceMeta.value = (res.map_info as any).source_meta || null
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
      currentMapSourceMeta.value = null
      stage.value = 'gallery'
    }
  } finally {
    if (isCurrentLoad(token)) loading.value = false
  }
}

async function backToGallery() {
  if (hasUnsavedChanges.value && !isCurrentCartridgeMap.value) {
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
  currentMapSourceMeta.value = null
  stage.value = 'gallery'
}

async function onMapSelectChange(nextId: string) {
  currentMapId.value = nextId
  if (hasUnsavedChanges.value && !String(committedMapId.value).startsWith('crm-')) {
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

function onToolbarMutate(action: 'child' | 'sibling') {
  if (isCurrentCartridgeMap.value) {
    toast.info('当前为卡带只读导图，请先点击顶部「复刻为我的导图」后再编辑节点')
    return
  }
  if (action === 'child') addChildNode()
  else addSiblingNode()
}

async function handleRemoveNode() {
  if (isCurrentCartridgeMap.value) {
    toast.info('当前为卡带只读导图，请先复刻后再编辑')
    return
  }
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

async function handleForkCurrentMap() {
  const raw = String(currentMapId.value)
  if (!raw.startsWith('crm-')) return
  const numId = Number(raw.slice(4))
  if (!Number.isFinite(numId) || numId <= 0) return

  isForking.value = true
  try {
    const res = await cartridgesStore.forkItem('mindmap', numId)
    cartridgesStore.bumpRevision()
    toast.success('已复刻为我的可编辑导图')
    hasUnsavedChanges.value = false
    if (res?.new_id) {
      await loadMapList(String(res.new_id))
    } else {
      await loadMapList()
    }
  } catch (e: any) {
    toast.error(e?.response?.data?.error || '复刻导图失败，请重试')
  } finally {
    isForking.value = false
  }
}

async function handleSaveMindMap() {
  if (!hasInstance()) return
  if (isCurrentCartridgeMap.value) {
    toast.info('卡带只读导图不允许直接覆盖，请点击顶部「复刻为我的导图」后再保存', 4200)
    return
  }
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
  if (!hasInstance() || isCurrentSystemMap.value || isCurrentCartridgeMap.value) return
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
  if (isCurrentSystemMap.value || isCurrentCartridgeMap.value) return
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
    availableChapters.value = (meta.chapters || [])
      .filter(
        (ch: any) =>
          String(ch.subject_id) === String(subId) &&
          !ch.parent_id &&
          !ch.is_readonly &&
          typeof ch.id === 'number',
      )
      .map((ch: any) => ({ id: Number(ch.id), name: ch.name }))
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

watch(isGlobalDark, (dark) => {
  syncCanvasThemeWithGlobal(dark)
})

watch(
  () => cartridgesStore.revision,
  () => {
    void loadMapList()
  },
)

onMounted(() => {
  syncCanvasThemeWithGlobal(isGlobalDark.value)
  loadMapList()
})
</script>

<style scoped>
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

:deep(foreignObject),
:deep(.smm-text-node-wrap) {
  overflow: visible !important;
}
</style>

<style>
.smm-node-edit-wrap {
  border-radius: 10px !important;
  padding: 6px 10px !important;
  box-shadow: 0 0 0 2px #BD5836, 0 12px 32px rgba(20, 20, 19, 0.14) !important;
  line-height: 1.55 !important;
  word-break: break-word !important;
  line-break: auto !important;
}
.dark .smm-node-edit-wrap {
  box-shadow: 0 0 0 2px #DE7C5A, 0 16px 40px rgba(0, 0, 0, 0.45) !important;
}
</style>
