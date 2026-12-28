<template>
  <!-- 顶部画布控制条（Claude Warm Paper 亮暗双模平实风格） -->
  <header class="h-14 px-3 sm:px-4 bg-surface-canvas dark:bg-dark-surface-canvas border-b border-border-subtle dark:border-dark-border-subtle flex items-center justify-between gap-2 shrink-0 z-20 select-none">
    <!-- 左侧：返回导图库 + 导图选择器 + 新建/更多 -->
    <div class="flex items-center gap-1.5 sm:gap-2 min-w-0 shrink">
      <button
        type="button"
        @click="emit('back-to-gallery')"
        class="h-8 px-2.5 rounded-lg bg-surface-inset/80 dark:bg-dark-surface-inset hover:bg-surface-inset dark:hover:bg-dark-border-strong/50 border border-border-subtle dark:border-dark-border-subtle text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary flex items-center gap-1 spring-press shrink-0 transition-colors"
        title="返回导图库"
      >
        <ChevronLeft class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
        <span class="hidden sm:inline">导图库</span>
      </button>

      <div class="flex items-center gap-1.5 min-w-0">
        <div class="w-8 h-8 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary flex items-center justify-center shrink-0">
          <Network class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
        </div>

        <div class="relative flex items-center min-w-0">
          <select
            :value="currentMapId"
            @change="emit('select-map', ($event.target as HTMLSelectElement).value)"
            :title="currentMapTitle || '切换思维导图'"
            class="appearance-none h-8 pl-2.5 pr-7 rounded-lg bg-surface-card dark:bg-dark-surface-card hover:border-border-strong dark:hover:border-dark-border-strong border border-border-subtle dark:border-dark-border-subtle text-xs font-semibold text-ink-primary dark:text-dark-ink-primary focus:outline-none focus:ring-2 focus:ring-accent/25 dark:focus:ring-accent-dark/30 cursor-pointer transition-colors w-auto min-w-[130px] max-w-[180px] sm:max-w-[230px] xl:max-w-[280px] truncate"
          >
            <optgroup v-for="group in mapSelectGroups" :key="group.label" :label="group.label">
              <option
                v-for="m in group.maps"
                :key="m.id"
                :value="m.id"
              >
                {{ m.title }}{{ m.is_system ? ` (${m.mistake_count ?? 0}题)` : '' }}
              </option>
            </optgroup>
          </select>
          <ChevronsUpDown
            class="pointer-events-none absolute right-2 w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted"
            :stroke-width="1.5"
            aria-hidden="true"
          />
        </div>
      </div>

      <!-- 新建导图 -->
      <button
        type="button"
        @click="emit('create')"
        class="h-8 px-2.5 rounded-lg bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong text-ink-primary dark:text-dark-ink-primary text-xs font-medium flex items-center gap-1 transition-colors spring-press shrink-0"
        title="新建专题思维导图，支持空白或从章节模板导入"
      >
        <Plus class="w-3.5 h-3.5" :stroke-width="1.75" aria-hidden="true" />
        <span class="hidden md:inline">新建</span>
      </button>

      <!-- 自定义导图安全菜单 -->
      <div v-if="!isCurrentSystemMap" class="relative shrink-0">
        <button
          type="button"
          @click="showMoreMenu = !showMoreMenu"
          class="h-8 w-8 rounded-lg hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary flex items-center justify-center transition-colors spring-press"
          title="更多导图设置"
          aria-label="更多导图设置"
        >
          <MoreHorizontal class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
        </button>
        <div v-if="showMoreMenu" @click="showMoreMenu = false" class="fixed inset-0 z-30"></div>
        <div
          v-if="showMoreMenu"
          class="absolute left-0 mt-1.5 w-48 rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong shadow-overlay-light dark:shadow-overlay-dark p-1.5 z-40 space-y-0.5"
        >
          <button
            type="button"
            @click="onClickNormalizeFormulas"
            class="w-full text-left px-2.5 py-2 rounded-lg text-xs font-medium text-ink-primary dark:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset flex items-center gap-2 transition-colors"
            title="将本图所有无 $ 定界符的裸工程公式一键转为标准 LaTeX 源码"
          >
            <Sparkles class="w-3.5 h-3.5 text-accent dark:text-accent-dark shrink-0" :stroke-width="1.5" aria-hidden="true" />
            <span>规范化本图公式</span>
          </button>
          <div class="my-1 border-t border-border-subtle dark:border-dark-border-subtle"></div>
          <button
            type="button"
            @click="onClickDeleteMap"
            class="w-full text-left px-2.5 py-2 rounded-lg text-xs font-medium text-danger-text dark:text-dark-danger-text hover:bg-danger-bg dark:hover:bg-dark-danger-bg flex items-center gap-2 transition-colors"
          >
            <Trash2 class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
            <span>删除本张导图</span>
          </button>
        </div>
      </div>
    </div>

    <!-- 中间：板块编辑与撤销/重做操作条 -->
    <div class="hidden md:flex items-center gap-1 p-1 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle shrink-0">
      <!-- 撤销 / 重做 -->
      <button
        type="button"
        @click="emit('undo')"
        :disabled="!canUndo"
        class="h-7 w-7 rounded-md flex items-center justify-center transition-colors spring-press"
        :class="canUndo
          ? 'hover:bg-surface-card dark:hover:bg-dark-surface-card text-ink-primary dark:text-dark-ink-primary'
          : 'text-ink-muted/45 dark:text-dark-ink-muted/45 cursor-not-allowed'"
        title="撤销 (Ctrl+Z)"
        aria-label="撤销"
      >
        <Undo2 class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
      </button>
      <button
        type="button"
        @click="emit('redo')"
        :disabled="!canRedo"
        class="h-7 w-7 rounded-md flex items-center justify-center transition-colors spring-press"
        :class="canRedo
          ? 'hover:bg-surface-card dark:hover:bg-dark-surface-card text-ink-primary dark:text-dark-ink-primary'
          : 'text-ink-muted/45 dark:text-dark-ink-muted/45 cursor-not-allowed'"
        title="重做 (Ctrl+Y)"
        aria-label="重做"
      >
        <Redo2 class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
      </button>

      <div class="h-3.5 w-[1px] bg-border-strong dark:bg-dark-border-strong mx-0.5"></div>

      <button
        type="button"
        @click="emit('add-child')"
        :disabled="!hasActiveNode"
        class="h-7 px-2.5 rounded-md text-xs font-medium flex items-center gap-1 transition-colors spring-press"
        :class="hasActiveNode
          ? 'bg-surface-card dark:bg-dark-surface-card text-ink-primary dark:text-dark-ink-primary border border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong'
          : 'text-ink-muted dark:text-dark-ink-muted cursor-not-allowed border border-transparent'"
        title="在当前选中节点下新增子板块 (快捷键: Tab)"
      >
        <Plus class="w-3.5 h-3.5" :stroke-width="1.75" aria-hidden="true" />
        <span>子板块</span>
        <kbd class="hidden xl:inline text-[11px] px-1 rounded bg-surface-inset dark:bg-dark-surface-inset font-mono text-ink-muted dark:text-dark-ink-muted">Tab</kbd>
      </button>

      <button
        type="button"
        @click="emit('add-sibling')"
        :disabled="!hasActiveNode || isRootActive"
        class="h-7 px-2.5 rounded-md text-xs font-medium flex items-center gap-1 transition-colors spring-press"
        :class="hasActiveNode && !isRootActive
          ? 'bg-surface-card dark:bg-dark-surface-card text-ink-primary dark:text-dark-ink-primary border border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong'
          : 'text-ink-muted dark:text-dark-ink-muted cursor-not-allowed border border-transparent'"
        title="在当前节点同级新增平行板块 (快捷键: Enter)"
      >
        <span>同级</span>
        <kbd class="hidden xl:inline text-[11px] px-1 rounded bg-surface-inset dark:bg-dark-surface-inset font-mono text-ink-muted dark:text-dark-ink-muted">↵</kbd>
      </button>

      <button
        type="button"
        @click="emit('remove-node')"
        :disabled="!hasActiveNode || isRootActive"
        class="h-7 w-7 rounded-md flex items-center justify-center transition-colors spring-press"
        :class="hasActiveNode && !isRootActive
          ? 'hover:bg-danger-bg dark:hover:bg-dark-danger-bg text-danger-text dark:text-dark-danger-text'
          : 'text-ink-muted/45 dark:text-dark-ink-muted/45 cursor-not-allowed'"
        title="删除当前选中的板块 (快捷键: Delete)"
        aria-label="删除当前选中板块"
      >
        <Trash2 class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
      </button>

      <button
        type="button"
        @click="emit('open-node-drawer')"
        :disabled="!hasActiveNode"
        class="h-7 px-2.5 rounded-md text-xs font-medium flex items-center gap-1 transition-colors spring-press"
        :class="hasActiveNode
          ? 'bg-surface-card dark:bg-dark-surface-card text-accent dark:text-accent-dark border border-border-subtle dark:border-dark-border-subtle hover:border-accent/40 dark:hover:border-accent-dark/40'
          : 'text-ink-muted dark:text-dark-ink-muted cursor-not-allowed border border-transparent'"
        title="查看当前选中板块的考点公式与错题"
      >
        <BookOpen class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
        <span>查看错题</span>
      </button>

      <div class="h-3.5 w-[1px] bg-border-strong dark:bg-dark-border-strong mx-0.5"></div>

      <button
        type="button"
        @click="emit('save')"
        :disabled="isSaving"
        class="h-7 px-3 rounded-md text-xs font-medium flex items-center gap-1.5 transition-colors spring-press"
        :class="hasUnsavedChanges
          ? 'bg-accent hover:bg-accent-hover dark:bg-accent-dark dark:hover:bg-accent-dark-hover text-white dark:text-dark-surface-sidebar'
          : 'bg-surface-card dark:bg-dark-surface-card text-ink-primary dark:text-dark-ink-primary border border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong'"
        title="保存导图板块结构与修改 (Ctrl+S / ⌘S)"
      >
        <Save class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
        <span>保存</span>
        <span v-if="hasUnsavedChanges" class="w-1.5 h-1.5 rounded-full bg-current"></span>
      </button>
    </div>

    <!-- 右侧：外观设置 + 居中 + 双格式高清导出 -->
    <div class="flex items-center gap-1.5 shrink-0">
      <MindMapAppearancePopover
        :current-theme="currentTheme"
        :current-layout="currentLayout"
        :current-line-style="currentLineStyle"
        :rainbow-lines-enabled="rainbowLinesEnabled"
        @change-theme="emit('change-theme', $event)"
        @change-layout="emit('change-layout', $event)"
        @change-line-style="emit('change-line-style', $event)"
        @toggle-rainbow="emit('toggle-rainbow', $event)"
      />

      <button
        type="button"
        @click="emit('fit-view')"
        class="hidden sm:flex h-8 px-2.5 rounded-lg bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary spring-press items-center gap-1 transition-colors"
        title="自适应居中显示全图"
      >
        <Maximize2 class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
        <span class="hidden lg:inline">居中</span>
      </button>

      <!-- 双格式导出下拉 -->
      <div class="relative">
        <button
          type="button"
          :disabled="isExporting"
          @click="showExportMenu = !showExportMenu"
          class="h-8 px-3 rounded-lg bg-ink-primary hover:bg-btn-primary-hover text-surface-canvas dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover dark:text-dark-surface-sidebar text-xs font-medium spring-press flex items-center gap-1.5 disabled:opacity-60 transition-colors"
          title="导出高清 PNG 或无损矢量 SVG（自动内联 LaTeX 数学字体）"
        >
          <span
            v-if="isExporting"
            class="w-3.5 h-3.5 rounded-full border-2 border-current border-t-transparent animate-spin"
          ></span>
          <Download v-else class="w-3.5 h-3.5" :stroke-width="1.75" aria-hidden="true" />
          <span>{{ isExporting ? '导出中' : '导出' }}</span>
        </button>

        <div v-if="showExportMenu" @click="showExportMenu = false" class="fixed inset-0 z-30"></div>
        <div
          v-if="showExportMenu"
          class="absolute right-0 mt-1.5 w-52 rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-strong dark:border-dark-border-strong shadow-overlay-light dark:shadow-overlay-dark p-1.5 z-40 space-y-1"
        >
          <button
            type="button"
            @click="onExport('png')"
            class="w-full text-left px-2.5 py-2 rounded-lg hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors flex items-start gap-2.5"
          >
            <span class="px-1.5 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-ink-primary dark:text-dark-ink-primary font-mono font-medium text-[11px] shrink-0 mt-0.5">
              PNG
            </span>
            <div class="min-w-0">
              <div class="text-xs font-medium text-ink-primary dark:text-dark-ink-primary">导出高清图片</div>
              <div class="text-xs text-ink-muted dark:text-dark-ink-muted">2× 高清 · 公式字体保真</div>
            </div>
          </button>

          <button
            type="button"
            @click="onExport('svg')"
            class="w-full text-left px-2.5 py-2 rounded-lg hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors flex items-start gap-2.5"
          >
            <span class="px-1.5 py-0.5 rounded bg-status-mounted-bg dark:bg-dark-status-mounted-bg border border-status-mounted-border dark:border-dark-status-mounted-border text-status-mounted-text dark:text-dark-status-mounted-text font-mono font-medium text-[11px] shrink-0 mt-0.5">
              SVG
            </span>
            <div class="min-w-0">
              <div class="text-xs font-medium text-ink-primary dark:text-dark-ink-primary">导出矢量图</div>
              <div class="text-xs text-ink-muted dark:text-dark-ink-muted">无损缩放 · 适合打印</div>
            </div>
          </button>
        </div>
      </div>
    </div>
  </header>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import {
  BookOpen,
  ChevronLeft,
  ChevronsUpDown,
  Download,
  Maximize2,
  MoreHorizontal,
  Network,
  Plus,
  Redo2,
  Save,
  Sparkles,
  Trash2,
  Undo2,
} from 'lucide-vue-next'
import type { MindMapListItem } from '@/types'
import type {
  MindMapLayoutId,
  MindMapLineStyle,
  MindMapThemeId,
} from '@/utils/mindmapThemes'
import MindMapAppearancePopover from '@/components/mindmap/MindMapAppearancePopover.vue'

defineProps<{
  currentMapId: string
  currentMapTitle: string
  isCurrentSystemMap: boolean
  mapSelectGroups: Array<{ label: string; maps: MindMapListItem[] }>
  hasActiveNode: boolean
  isRootActive: boolean
  isSaving: boolean
  isExporting: boolean
  hasUnsavedChanges: boolean
  canUndo: boolean
  canRedo: boolean
  currentTheme: MindMapThemeId
  currentLayout: MindMapLayoutId
  currentLineStyle: MindMapLineStyle
  rainbowLinesEnabled: boolean
}>()

const emit = defineEmits<{
  'back-to-gallery': []
  'select-map': [mapId: string]
  create: []
  'normalize-formulas': []
  'delete-map': []
  'add-child': []
  'add-sibling': []
  'remove-node': []
  undo: []
  redo: []
  'open-node-drawer': []
  save: []
  'change-theme': [themeId: MindMapThemeId]
  'change-layout': [layoutId: MindMapLayoutId]
  'change-line-style': [lineStyle: MindMapLineStyle]
  'toggle-rainbow': [enabled: boolean]
  'fit-view': []
  export: [format: 'png' | 'svg']
}>()

const showMoreMenu = ref(false)
const showExportMenu = ref(false)

function onClickNormalizeFormulas() {
  showMoreMenu.value = false
  emit('normalize-formulas')
}

function onClickDeleteMap() {
  showMoreMenu.value = false
  emit('delete-map')
}

function onExport(format: 'png' | 'svg') {
  showExportMenu.value = false
  emit('export', format)
}
</script>
