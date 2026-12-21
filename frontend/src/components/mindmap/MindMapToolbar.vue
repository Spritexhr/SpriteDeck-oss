<template>
  <!-- 顶部综合控制条 (Apple Translucent Floating Bar，单行克制不拥挤) -->
  <header class="h-14 px-3 sm:px-4 bg-white/88 backdrop-blur-apple border-b border-black/[0.06] flex items-center justify-between gap-1.5 sm:gap-2 shrink-0 z-20 select-none shadow-[0_1px_2px_rgba(0,0,0,0.02)]">
    <!-- 左侧：返回导图库 + 导图选择器 + 新建/更多 -->
    <div class="flex items-center gap-1.5 sm:gap-2 min-w-0 shrink">
      <button
        type="button"
        @click="emit('back-to-gallery')"
        class="h-8 px-2 sm:px-2.5 rounded-xl bg-black/[0.04] hover:bg-black/[0.07] text-xs font-semibold text-apple-gray-700 flex items-center gap-1 spring-press shrink-0"
        title="返回导图库"
      >
        <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.2">
          <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 19.5L8.25 12l7.5-7.5" />
        </svg>
        <span class="hidden sm:inline">导图库</span>
      </button>

      <div class="flex items-center gap-1.5 min-w-0">
        <div class="w-8 h-8 rounded-xl bg-apple-blue text-white flex items-center justify-center shadow-apple-sm shrink-0">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="12" cy="12" r="3" fill="currentColor" />
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 9V5m0 14v-4M9 12H5m14 0h-4M7 7l2.5 2.5m5 5L17 17m-2.5-7.5L17 7M7 17l2.5-2.5" />
          </svg>
        </div>

        <div class="relative flex items-center min-w-0">
          <select
            :value="currentMapId"
            @change="emit('select-map', ($event.target as HTMLSelectElement).value)"
            :title="currentMapTitle || '切换思维导图'"
            class="appearance-none h-8 pl-2.5 pr-7 rounded-xl bg-black/[0.04] hover:bg-black/[0.07] border border-black/[0.06] text-xs font-semibold text-apple-gray-900 focus:outline-none focus:ring-2 focus:ring-apple-blue/20 focus:bg-white cursor-pointer transition-all w-auto min-w-[130px] max-w-[175px] sm:max-w-[220px] xl:max-w-[270px] truncate"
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
          <div class="pointer-events-none absolute right-2.5 flex items-center text-apple-gray-400">
            <svg class="w-3.5 h-3.5" viewBox="0 0 20 20" fill="currentColor">
              <path fill-rule="evenodd" d="M10 3a.75.75 0 01.55.24l3.25 3.5a.75.75 0 11-1.1 1.02L10 4.852 7.3 7.76a.75.75 0 01-1.1-1.02l3.25-3.5A.75.75 0 0110 3zm-3.75 9.2a.75.75 0 011.1 1.02L10 16.148l2.7-2.928a.75.75 0 111.1 1.02l-3.25 3.5a.75.75 0 01-1.1 0l-3.25-3.5a.75.75 0 010-1.02z" clip-rule="evenodd" />
            </svg>
          </div>
        </div>
      </div>

      <!-- 新建导图 -->
      <button
        type="button"
        @click="emit('create')"
        class="h-8 px-2.5 rounded-xl bg-apple-blue/10 hover:bg-apple-blue/20 text-apple-blue text-xs font-semibold flex items-center gap-1 transition-all spring-press shrink-0"
        title="新建专题思维导图，支持空白或从章节模板导入"
      >
        <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.2">
          <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
        </svg>
        <span class="hidden md:inline">新建</span>
      </button>

      <!-- 自定义导图安全菜单 -->
      <div v-if="!isCurrentSystemMap" class="relative shrink-0">
        <button
          type="button"
          @click="showMoreMenu = !showMoreMenu"
          class="h-8 w-8 rounded-xl hover:bg-black/[0.05] text-apple-gray-500 hover:text-apple-gray-800 flex items-center justify-center transition-colors spring-press"
          title="更多导图设置"
        >
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="currentColor">
            <circle cx="5" cy="12" r="2" />
            <circle cx="12" cy="12" r="2" />
            <circle cx="19" cy="12" r="2" />
          </svg>
        </button>
        <div v-if="showMoreMenu" @click="showMoreMenu = false" class="fixed inset-0 z-30"></div>
        <div
          v-if="showMoreMenu"
          class="absolute left-0 mt-1.5 w-44 rounded-2xl bg-white/95 backdrop-blur-apple border border-black/[0.08] shadow-apple-lg p-1.5 z-40 space-y-0.5"
        >
          <button
            type="button"
            @click="onClickNormalizeFormulas"
            class="w-full text-left px-2.5 py-1.5 rounded-xl text-xs font-semibold text-apple-gray-800 hover:bg-apple-blue/10 hover:text-apple-blue flex items-center gap-2 transition-colors"
            title="将本图所有无 $ 定界符的裸工程公式一键转为标准 LaTeX 源码"
          >
            <svg class="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z" />
            </svg>
            <span>规范化本图公式</span>
          </button>
          <div class="my-1 border-t border-black/[0.06]"></div>
          <button
            type="button"
            @click="onClickDeleteMap"
            class="w-full text-left px-2.5 py-1.5 rounded-xl text-xs font-semibold text-rose-600 hover:bg-rose-50 flex items-center gap-2 transition-colors"
          >
            <svg class="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
            </svg>
            <span>删除本张导图</span>
          </button>
        </div>
      </div>
    </div>

    <!-- 中间：板块编辑与撤销/重做操作条 (Apple Segmented Bar) -->
    <div class="hidden md:flex items-center gap-1 p-1 rounded-xl bg-black/[0.035] border border-black/[0.05] shrink-0">
      <!-- 撤销 / 重做 -->
      <button
        type="button"
        @click="emit('undo')"
        :disabled="!canUndo"
        class="h-7 w-7 rounded-lg flex items-center justify-center transition-all spring-press"
        :class="canUndo ? 'hover:bg-white text-apple-gray-700 hover:shadow-xs' : 'text-apple-gray-300 cursor-not-allowed'"
        title="撤销 (Ctrl+Z)"
      >
        <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
          <path stroke-linecap="round" stroke-linejoin="round" d="M9 15L3 9m0 0l6-6M3 9h12a6 6 0 010 12h-3" />
        </svg>
      </button>
      <button
        type="button"
        @click="emit('redo')"
        :disabled="!canRedo"
        class="h-7 w-7 rounded-lg flex items-center justify-center transition-all spring-press"
        :class="canRedo ? 'hover:bg-white text-apple-gray-700 hover:shadow-xs' : 'text-apple-gray-300 cursor-not-allowed'"
        title="重做 (Ctrl+Y)"
      >
        <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
          <path stroke-linecap="round" stroke-linejoin="round" d="M15 15l6-6m0 0l-6-6m6 6H9a6 6 0 000 12h3" />
        </svg>
      </button>

      <div class="h-3.5 w-[1px] bg-black/[0.1] mx-0.5"></div>

      <button
        type="button"
        @click="emit('add-child')"
        :disabled="!hasActiveNode"
        class="h-7 px-2.5 rounded-lg text-xs font-medium flex items-center gap-1 transition-all spring-press"
        :class="hasActiveNode ? 'bg-white text-apple-blue shadow-xs font-semibold hover:bg-apple-gray-50' : 'text-apple-gray-400 cursor-not-allowed'"
        title="在当前选中节点下新增子板块 (快捷键: Tab)"
      >
        <svg class="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.5">
          <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
        </svg>
        <span>子板块</span>
        <kbd class="hidden xl:inline text-[9px] px-1 rounded bg-black/[0.06] font-mono text-apple-gray-500">Tab</kbd>
      </button>

      <button
        type="button"
        @click="emit('add-sibling')"
        :disabled="!hasActiveNode || isRootActive"
        class="h-7 px-2.5 rounded-lg text-xs font-medium flex items-center gap-1 transition-all spring-press"
        :class="hasActiveNode && !isRootActive ? 'bg-white text-apple-gray-800 shadow-xs font-semibold hover:bg-apple-gray-50' : 'text-apple-gray-400 cursor-not-allowed'"
        title="在当前节点同级新增平行板块 (快捷键: Enter)"
      >
        <span>同级</span>
        <kbd class="hidden xl:inline text-[9px] px-1 rounded bg-black/[0.06] font-mono text-apple-gray-500">↵</kbd>
      </button>

      <button
        type="button"
        @click="emit('remove-node')"
        :disabled="!hasActiveNode || isRootActive"
        class="h-7 px-2 rounded-lg text-xs font-medium flex items-center gap-1 transition-all spring-press"
        :class="hasActiveNode && !isRootActive ? 'hover:bg-rose-500/10 text-rose-600' : 'text-apple-gray-300 cursor-not-allowed'"
        title="删除当前选中的板块 (快捷键: Delete)"
      >
        <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
          <path stroke-linecap="round" stroke-linejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
        </svg>
      </button>

      <button
        type="button"
        @click="emit('open-node-drawer')"
        :disabled="!hasActiveNode"
        class="h-7 px-2.5 rounded-lg text-xs font-medium flex items-center gap-1 transition-all spring-press"
        :class="hasActiveNode ? 'bg-white text-apple-blue shadow-xs font-semibold hover:bg-apple-gray-50' : 'text-apple-gray-400 cursor-not-allowed'"
        title="查看当前选中板块的考点公式与错题"
      >
        <span>查看错题</span>
      </button>

      <div class="h-3.5 w-[1px] bg-black/[0.1] mx-0.5"></div>

      <button
        type="button"
        @click="emit('save')"
        :disabled="isSaving"
        class="h-7 px-3 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all spring-press relative"
        :class="hasUnsavedChanges
          ? 'bg-emerald-600 text-white hover:bg-emerald-700 shadow-apple-sm'
          : 'bg-white text-apple-gray-700 hover:bg-apple-gray-50 border border-black/[0.06] shadow-xs'"
        title="保存导图板块结构与修改 (Ctrl+S / ⌘S)"
      >
        <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
          <path stroke-linecap="round" stroke-linejoin="round" d="M8 7H5a2 2 0 00-2 2v9a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-3m-1 4l-3 3m0 0l-3-3m3 3V4" />
        </svg>
        <span>保存</span>
        <span v-if="hasUnsavedChanges" class="w-1.5 h-1.5 rounded-full bg-white"></span>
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
        class="hidden sm:flex h-8 px-2.5 rounded-xl bg-white/85 hover:bg-white border border-black/[0.08] text-xs font-medium text-apple-gray-700 shadow-xs spring-press items-center gap-1"
        title="自适应居中显示全图"
      >
        <svg class="w-3.5 h-3.5 text-apple-gray-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
          <path stroke-linecap="round" stroke-linejoin="round" d="M3.75 3.75v4.5m0-4.5h4.5m-4.5 0L9 9M3.75 20.25v-4.5m0 4.5h4.5m-4.5 0L9 15M20.25 3.75h-4.5m4.5 0v4.5m0-4.5L15 9m5.25 11.25h-4.5m4.5 0v-4.5m0 4.5L15 15" />
        </svg>
        <span class="hidden lg:inline">居中</span>
      </button>

      <!-- 双格式导出下拉 -->
      <div class="relative">
        <button
          type="button"
          :disabled="isExporting"
          @click="showExportMenu = !showExportMenu"
          class="h-8 px-3 rounded-xl bg-apple-blue hover:bg-apple-blue-hover text-white text-xs font-semibold shadow-apple-sm spring-press flex items-center gap-1.5 disabled:opacity-60"
          title="导出高清 PNG 或无损矢量 SVG（自动内联 LaTeX 数学字体）"
        >
          <span
            v-if="isExporting"
            class="w-3.5 h-3.5 rounded-full border-2 border-white border-t-transparent animate-spin"
          ></span>
          <svg v-else class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5M16.5 12L12 16.5m0 0L7.5 12m4.5 4.5V3" />
          </svg>
          <span>{{ isExporting ? '导出中' : '导出' }}</span>
        </button>

        <div v-if="showExportMenu" @click="showExportMenu = false" class="fixed inset-0 z-30"></div>
        <div
          v-if="showExportMenu"
          class="absolute right-0 mt-1.5 w-48 rounded-2xl bg-white/95 backdrop-blur-apple-deep border border-black/[0.08] shadow-apple-modal p-1.5 z-40 space-y-1"
        >
          <button
            type="button"
            @click="onExport('png')"
            class="w-full text-left px-2.5 py-2 rounded-xl hover:bg-black/[0.04] transition-colors flex items-start gap-2.5"
          >
            <span class="w-6 h-6 rounded-lg bg-apple-blue/10 text-apple-blue font-mono font-bold text-[10px] flex items-center justify-center shrink-0 mt-0.5">
              PNG
            </span>
            <div class="min-w-0">
              <div class="text-xs font-semibold text-apple-gray-900">导出高清图片</div>
              <div class="text-[10px] text-apple-gray-400">2× 视网膜级 · 公式字体保真</div>
            </div>
          </button>

          <button
            type="button"
            @click="onExport('svg')"
            class="w-full text-left px-2.5 py-2 rounded-xl hover:bg-black/[0.04] transition-colors flex items-start gap-2.5"
          >
            <span class="w-6 h-6 rounded-lg bg-emerald-500/10 text-emerald-700 font-mono font-bold text-[10px] flex items-center justify-center shrink-0 mt-0.5">
              SVG
            </span>
            <div class="min-w-0">
              <div class="text-xs font-semibold text-apple-gray-900">导出矢量图</div>
              <div class="text-[10px] text-apple-gray-400">无限放大无损 · 适合打印</div>
            </div>
          </button>
        </div>
      </div>
    </div>
  </header>
</template>

<script setup lang="ts">
import { ref } from 'vue'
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
