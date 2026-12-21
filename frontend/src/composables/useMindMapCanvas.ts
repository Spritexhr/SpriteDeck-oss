/**
 * simple-mind-map 画布生命周期、多主题视觉体系、KaTeX 编辑实时预览与导出保真 Composable
 *
 * 负责延迟加载 simple-mind-map 引擎与插件（Export / RainbowLines / KeyboardNavigation / TouchEvent）、
 * 注册 4 套精选主题、KaTeX 字体预加载防裁切、防切图竞态 (loadToken)、
 * 外观设置持久化、节点编辑实时 LaTeX 预览与片段插入、以及高清 PNG/SVG 公式保真导出。
 */
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { preloadKatexFonts } from '@/utils/latexEngine'
import {
  formatFormulaText,
  normalizeTreeFormulasToLatex,
  sanitizeTreeForSave,
} from '@/utils/mindmapFormat'
import { getExportKatexCss, injectKatexCssIntoExportSvg } from '@/utils/mindmapExportCss'
import {
  DEFAULT_LAYOUT_ID,
  DEFAULT_LINE_STYLE,
  DEFAULT_THEME_ID,
  buildMindMapCanvasCss,
  extractTagText,
  getMindMapThemeMeta,
  isValidLayoutId,
  registerCustomMindMapThemes,
  styleTagForRender,
  type MindMapLayoutId,
  type MindMapLineStyle,
  type MindMapThemeId,
} from '@/utils/mindmapThemes'

const MIND_MAP_LIB_KEY = '__knowledgeDbMindMapLibV2'

const STORAGE_KEYS = {
  theme: 'kdb_mindmap_theme',
  layout: 'kdb_mindmap_layout',
  lineStyle: 'kdb_mindmap_line_style',
  rainbow: 'kdb_mindmap_rainbow',
}

function safeReadStorage(key: string): string | null {
  try {
    return typeof localStorage !== 'undefined' ? localStorage.getItem(key) : null
  } catch {
    return null
  }
}

function safeWriteStorage(key: string, val: string): void {
  try {
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(key, val)
    }
  } catch {
    // 忽略隐私模式等存储受限场景
  }
}

/**
 * 进入画布时再按需加载 simple-mind-map 与核心插件，引导页零额外开销。
 * 实例构造器缓存在 globalThis，避免重复注册插件与主题。
 */
function loadMindMapLibrary(): Promise<any> {
  const host = globalThis as any
  if (!host[MIND_MAP_LIB_KEY]) {
    const pending = Promise.all([
      import('simple-mind-map'),
      import('simple-mind-map/src/plugins/Export.js'),
      import('simple-mind-map/src/plugins/RainbowLines.js'),
      import('simple-mind-map/src/plugins/KeyboardNavigation.js'),
      import('simple-mind-map/src/plugins/TouchEvent.js'),
    ]).then(([mindMapMod, exportMod, rainbowMod, kbNavMod, touchMod]) => {
      const Ctor = (mindMapMod as any).default || mindMapMod
      const ExportPlugin = (exportMod as any).default || exportMod
      const RainbowLinesPlugin = (rainbowMod as any).default || rainbowMod
      const KeyboardNavigationPlugin = (kbNavMod as any).default || kbNavMod
      const TouchEventPlugin = (touchMod as any).default || touchMod

      Ctor.usePlugin(ExportPlugin)
      Ctor.usePlugin(RainbowLinesPlugin)
      Ctor.usePlugin(KeyboardNavigationPlugin)
      Ctor.usePlugin(TouchEventPlugin)
      registerCustomMindMapThemes(Ctor)
      return Ctor
    })
    host[MIND_MAP_LIB_KEY] = pending
    pending.catch(() => {
      if (host[MIND_MAP_LIB_KEY] === pending) {
        host[MIND_MAP_LIB_KEY] = null
      }
    })
  }
  return host[MIND_MAP_LIB_KEY]
}

export interface UseMindMapCanvasOptions {
  /** 判断当前是否仍处于画布阶段，避免异步加载返回时画布已切回导图库 */
  isCanvasActive: () => boolean
  /** 按下 Ctrl+S / ⌘S 时触发的保存回调 */
  onSaveShortcut: () => void
}

export function useMindMapCanvas(options: UseMindMapCanvasOptions) {
  const mountRef = ref<HTMLElement | null>(null)
  let mindMapInstance: any = null
  let loadToken = 0
  let suppressDirtyChange = false
  let activeExportKatexCss = ''
  let editingInitialText = ''

  // 从本地偏好恢复主题、布局与连线配置
  const initialThemeMeta = getMindMapThemeMeta(safeReadStorage(STORAGE_KEYS.theme) || DEFAULT_THEME_ID)
  const storedLayout = safeReadStorage(STORAGE_KEYS.layout)
  const storedLineStyle = safeReadStorage(STORAGE_KEYS.lineStyle)
  const storedRainbow = safeReadStorage(STORAGE_KEYS.rainbow)

  const currentTheme = ref<MindMapThemeId>(initialThemeMeta.id)
  const currentLayout = ref<MindMapLayoutId>(
    isValidLayoutId(storedLayout) ? storedLayout : DEFAULT_LAYOUT_ID,
  )
  const currentLineStyle = ref<MindMapLineStyle>(
    storedLineStyle === 'straight' ? 'straight' : DEFAULT_LINE_STYLE,
  )
  const rainbowLinesEnabled = ref<boolean>(
    storedRainbow === null ? initialThemeMeta.rainbowDefault : storedRainbow === '1',
  )

  const currentThemeMeta = computed(() => getMindMapThemeMeta(currentTheme.value))
  const isDarkTheme = computed(() => currentThemeMeta.value.isDark)

  const currentZoomDisplay = ref('100%')
  const activeNode = ref<any>(null)
  const hasUnsavedChanges = ref(false)
  const canUndo = ref(false)
  const canRedo = ref(false)
  const isExporting = ref(false)

  // 节点文本编辑实时公式预览状态
  const isEditingNode = ref(false)
  const editingRawText = ref('')

  const isRootActive = computed(() => activeNode.value?.isRoot === true)

  // 响应式尺寸自适应监听
  let resizeObserver: ResizeObserver | null = null
  let resizeRafId: number | null = null

  function beginLoad(): number {
    loadToken += 1
    return loadToken
  }

  function isCurrentLoad(token: number): boolean {
    return token === loadToken
  }

  function handleContainerResize() {
    if (!mindMapInstance) return
    if (resizeRafId !== null) {
      cancelAnimationFrame(resizeRafId)
    }
    resizeRafId = requestAnimationFrame(() => {
      if (mindMapInstance) {
        mindMapInstance.resize()
      }
      resizeRafId = null
    })
  }

  function attachResizeObserver() {
    if (resizeObserver) {
      resizeObserver.disconnect()
      resizeObserver = null
    }
    if (mountRef.value && typeof ResizeObserver !== 'undefined') {
      resizeObserver = new ResizeObserver(() => {
        handleContainerResize()
      })
      resizeObserver.observe(mountRef.value)
    }
  }

  function handleGlobalKeydown(e: KeyboardEvent) {
    if (!options.isCanvasActive()) return
    if ((e.ctrlKey || e.metaKey) && (e.key === 's' || e.key === 'S')) {
      e.preventDefault()
      options.onSaveShortcut()
    }
  }

  /** 在外观切换期间短暂抑制 data_change 脏标记，避免切换主题/彩虹线误判为修改数据 */
  function runWithoutDirty(fn: () => void) {
    suppressDirtyChange = true
    try {
      fn()
    } finally {
      setTimeout(() => {
        suppressDirtyChange = false
      }, 120)
    }
  }

  /** 销毁画布实例，避免离开后节点事件继续占用主线程 */
  function destroyMindMap() {
    loadToken += 1
    isEditingNode.value = false
    editingRawText.value = ''
    canUndo.value = false
    canRedo.value = false
    if (mindMapInstance) {
      mindMapInstance.destroy()
      mindMapInstance = null
    }
    activeNode.value = null
    if (resizeObserver) {
      resizeObserver.disconnect()
      resizeObserver = null
    }
  }

  /** 初始化并渲染 simple-mind-map 实例 */
  async function renderMindMap(data: any, token: number) {
    if (!mountRef.value || !options.isCanvasActive() || token !== loadToken) return

    // 并行拉取画布引擎与预热 KaTeX 核心字体，杜绝初次测量宽高偏小导致公式裁切/重叠
    const [MindMap] = await Promise.all([loadMindMapLibrary(), preloadKatexFonts(600)])
    if (!mountRef.value || !options.isCanvasActive() || token !== loadToken) return

    if (mindMapInstance) {
      mindMapInstance.destroy()
      mindMapInstance = null
    }

    const themeMeta = getMindMapThemeMeta(currentTheme.value)

    const instance = new MindMap({
      el: mountRef.value,
      data,
      layout: currentLayout.value,
      theme: themeMeta.id,
      themeConfig: {
        lineStyle: currentLineStyle.value,
      },
      rainbowLinesConfig: {
        open: rainbowLinesEnabled.value,
        colorsList: themeMeta.rainbowColors,
      },
      readonly: false,
      enableFreeDrag: false,
      fit: false, // 严禁初次加载盲目 fit 全局，防止百余节点直接缩至极微型字体
      textAutoWrapWidth: 520, // 为独立居中块级主方程与长因果链留出充足阅读宽度
      isShowExpandNum: true, // 折叠态显示隐藏子节点总数徽章
      expandBtnSize: 20,
      expandBtnStyle: themeMeta.expandBtnStyle,
      hoverRectColor: themeMeta.hoverRectColor,
      hoverRectPadding: 3,
      mouseScaleCenterUseMousePosition: true,
      minExportImgCanvasScale: 2, // 2x Retina 导出清晰度
      addHistoryOnInit: true,
      handleBeingExportSvg: (svg: any) => injectKatexCssIntoExportSvg(svg, activeExportKatexCss),
      // 用户双击编辑前：显示原始 LaTeX 源码，并同步给顶部实时公式预览浮条
      beforeTextEdit: (node: any) => {
        if (node && node.getData) {
          const raw = node.getData('raw_text')
          const initialText = raw !== undefined ? String(raw) : String(node.getData('text') || '')
          editingInitialText = initialText
          editingRawText.value = initialText
          if (raw !== undefined) {
            node.setData({ text: raw })
          }
        }
        return true
      },
    })

    if (token !== loadToken || !options.isCanvasActive()) {
      instance.destroy()
      return
    }
    mindMapInstance = instance
    canUndo.value = false
    canRedo.value = false

    // 注入配套主题 CSS（卡片投影、KaTeX 块级展示盒与基线精修，同时自动进入导出 SVG）
    // 随后静默重测一次节点尺寸，确保 simple-mind-map 的 foreignObject 包围盒完整计入块级公式边距与行高
    mindMapInstance.appendCss('kdb-mindmap-theme', buildMindMapCanvasCss(themeMeta.id))
    runWithoutDirty(() => {
      mindMapInstance?.reRender?.(() => {
        if (mindMapInstance === instance && mindMapInstance?.renderer?.root && mindMapInstance?.view) {
          mindMapInstance.view.setScale(1)
          mindMapInstance.renderer.setRootNodeCenter()
          currentZoomDisplay.value = '100%'
        }
      })
    })

    // 监听缩放比例变化更新 UI 浮动缩放胶囊指示
    mindMapInstance.on('scale', (scale: number) => {
      currentZoomDisplay.value = `${Math.round(scale * 100)}%`
    })

    // 监听节点激活 (选择节点)
    mindMapInstance.on('node_active', (node: any) => {
      activeNode.value = node
    })

    // 单击只选中节点，错题抽屉由顶部「查看错题」显式打开
    mindMapInstance.on('node_click', (node: any) => {
      if (!node) return
      activeNode.value = node
    })

    // 监听历史栈变化更新撤销/重做按钮可用态
    mindMapInstance.on('back_forward', (index: number, len: number) => {
      canUndo.value = index > 0
      canRedo.value = len > 0 && index < len - 1
    })

    // 节点文本编辑开始：显示顶部实时 LaTeX 预览浮条
    mindMapInstance.on('before_show_text_edit', () => {
      isEditingNode.value = true
    })

    // 节点编辑中按键输入：实时同步最新源码到 LaTeX 预览浮条
    mindMapInstance.on('node_text_edit_change', (payload: { text?: string }) => {
      editingRawText.value = payload?.text ?? ''
    })

    // 监听文本编辑结束：将编辑后的内容重新进行 KaTeX 水合渲染并触发布局重算防重叠
    mindMapInstance.on('hide_text_edit', (_editEl: any, _activeList: any, currentNode: any) => {
      isEditingNode.value = false
      editingRawText.value = ''
      if (!currentNode || !currentNode.nodeData || !currentNode.nodeData.data) return
      const currentText = String(currentNode.getData('text') || '')
      const { html, hasRichContent } = formatFormulaText(currentText)
      const changed = currentText !== editingInitialText

      runWithoutDirty(() => {
        currentNode.setData({
          raw_text: currentText,
          text: hasRichContent ? html : currentText,
          richText: hasRichContent,
        })
        mindMapInstance?.render()
      })
      if (changed) {
        hasUnsavedChanges.value = true
      }
    })

    // 初次布局和公式水合也会触发 data_change，稳定后再记未保存
    let acceptDirty = false
    mindMapInstance.on('data_change', () => {
      if (!acceptDirty || suppressDirtyChange) return
      hasUnsavedChanges.value = true
    })
    setTimeout(() => {
      if (mindMapInstance === instance && token === loadToken) {
        acceptDirty = true
      }
    }, 800)

    // 键盘快捷保存
    window.removeEventListener('keydown', handleGlobalKeydown)
    window.addEventListener('keydown', handleGlobalKeydown)

    // 默认使用 100% 原始比例并将中心主题稳居画布中央
    setTimeout(() => {
      mindMapInstance?.resize()
      if (mindMapInstance?.view && mindMapInstance?.renderer?.root) {
        mindMapInstance.view.setScale(1)
        mindMapInstance.renderer.setRootNodeCenter()
        currentZoomDisplay.value = '100%'
      }
    }, 120)

    setTimeout(() => {
      mindMapInstance?.resize()
    }, 350)
  }

  /** 向当前正在编辑的节点光标位置插入 LaTeX 公式片段（保持焦点不断开） */
  function insertLatexSnippet(snippet: string) {
    const textEdit = mindMapInstance?.renderer?.textEdit
    const editEl: HTMLElement | null = textEdit?.textEditNode || null
    if (!editEl || !isEditingNode.value) return

    editEl.focus()
    const selection = window.getSelection()
    if (selection && selection.rangeCount > 0 && editEl.contains(selection.anchorNode)) {
      const range = selection.getRangeAt(0)
      range.deleteContents()
      const textNode = document.createTextNode(snippet)
      range.insertNode(textNode)
      // 光标移动至插入片段末尾（若含空大括号 {} 则定位到大括号内部方便直接键入）
      const braceIdx = snippet.indexOf('{}')
      const caretOffset = braceIdx !== -1 ? braceIdx + 1 : snippet.length
      range.setStart(textNode, caretOffset)
      range.setEnd(textNode, caretOffset)
      selection.removeAllRanges()
      selection.addRange(range)
    } else {
      editEl.appendChild(document.createTextNode(snippet))
    }

    if (typeof textEdit?.emitTextChangeEvent === 'function') {
      textEdit.emitTextChangeEvent()
    } else {
      editingRawText.value = editEl.innerText || ''
    }
  }

  function addChildNode() {
    if (!mindMapInstance || !activeNode.value) return
    mindMapInstance.execCommand('INSERT_CHILD_NODE', false, [], {
      text: '新分支板块',
      raw_text: '新分支板块',
      mistake_ids: [],
      node_type: 'custom_block',
      richText: false,
    })
    hasUnsavedChanges.value = true
  }

  function addSiblingNode() {
    if (!mindMapInstance || !activeNode.value || isRootActive.value) return
    mindMapInstance.execCommand('INSERT_NODE', false, [], {
      text: '同级新板块',
      raw_text: '同级新板块',
      mistake_ids: [],
      node_type: 'custom_block',
      richText: false,
    })
    hasUnsavedChanges.value = true
  }

  function removeActiveNode() {
    if (!mindMapInstance || !activeNode.value || isRootActive.value) return
    mindMapInstance.execCommand('REMOVE_NODE')
    activeNode.value = null
    hasUnsavedChanges.value = true
  }

  function undo() {
    if (!mindMapInstance || !canUndo.value) return
    mindMapInstance.execCommand('BACK')
  }

  function redo() {
    if (!mindMapInstance || !canRedo.value) return
    mindMapInstance.execCommand('FORWARD')
  }

  /** 按层级展开或全部展开节点（level=0 表示全部展开） */
  function expandToLevel(level: number) {
    if (!mindMapInstance) return
    runWithoutDirty(() => {
      if (level <= 0) {
        mindMapInstance.execCommand('EXPAND_ALL')
      } else {
        mindMapInstance.execCommand('UNEXPAND_TO_LEVEL', level)
      }
    })
    setTimeout(() => {
      if (mindMapInstance?.renderer?.root) {
        mindMapInstance.renderer.setRootNodeCenter()
      }
    }, 120)
  }

  /** 切换画布主题并自动同步配套阴影、展开徽章与默认彩虹线配置 */
  function changeTheme(themeId: MindMapThemeId) {
    const meta = getMindMapThemeMeta(themeId)
    currentTheme.value = meta.id
    rainbowLinesEnabled.value = meta.rainbowDefault
    safeWriteStorage(STORAGE_KEYS.theme, meta.id)
    safeWriteStorage(STORAGE_KEYS.rainbow, meta.rainbowDefault ? '1' : '0')

    if (!mindMapInstance) return
    runWithoutDirty(() => {
      mindMapInstance.updateConfig({
        expandBtnStyle: meta.expandBtnStyle,
        hoverRectColor: meta.hoverRectColor,
        rainbowLinesConfig: {
          open: meta.rainbowDefault,
          colorsList: meta.rainbowColors,
        },
      })
      mindMapInstance.appendCss('kdb-mindmap-theme', buildMindMapCanvasCss(meta.id))
      mindMapInstance.setTheme(meta.id, true)
      mindMapInstance.reRender()
    })
  }

  /** 切换连线样式（平滑贝塞尔曲线 / 圆角折线） */
  function changeLineStyle(lineStyle: MindMapLineStyle) {
    currentLineStyle.value = lineStyle
    safeWriteStorage(STORAGE_KEYS.lineStyle, lineStyle)
    if (!mindMapInstance) return
    runWithoutDirty(() => {
      const currentCustom = mindMapInstance.getCustomThemeConfig?.() || {}
      mindMapInstance.setThemeConfig({
        ...currentCustom,
        lineStyle,
      })
    })
  }

  /** 切换按主分支自动分色的彩虹脉络 */
  function toggleRainbowLines(open: boolean) {
    rainbowLinesEnabled.value = open
    safeWriteStorage(STORAGE_KEYS.rainbow, open ? '1' : '0')
    if (!mindMapInstance?.rainbowLines) return
    const meta = getMindMapThemeMeta(currentTheme.value)
    runWithoutDirty(() => {
      mindMapInstance.rainbowLines.updateRainLinesConfig({
        open,
        colorsList: meta.rainbowColors,
      })
    })
  }

  /** 切换导图结构布局（逻辑树 / 放射图 / 目录树 / 组织图） */
  function changeLayout(layout: MindMapLayoutId) {
    currentLayout.value = layout
    safeWriteStorage(STORAGE_KEYS.layout, layout)
    if (!mindMapInstance) return
    runWithoutDirty(() => {
      mindMapInstance.setLayout(layout)
    })
    setTimeout(() => {
      if (mindMapInstance?.view && mindMapInstance?.renderer?.root) {
        mindMapInstance.view.setScale(1)
        mindMapInstance.renderer.setRootNodeCenter()
        currentZoomDisplay.value = '100%'
      }
    }, 150)
  }

  /** 提取清洗后的可持久化导图 JSON 结构 */
  function getSanitizedTreeData(): any | null {
    if (!mindMapInstance) return null
    const currentData = JSON.parse(JSON.stringify(mindMapInstance.getData(false)))
    sanitizeTreeForSave(currentData)
    return currentData
  }

  /** 将画布所有节点的裸工程公式一键规范化为标准 LaTeX 源码（$...$ 与 $$...$$），并重新水合渲染 */
  function normalizeAllNodeFormulas(): number {
    if (!mindMapInstance) return 0
    const cloned = JSON.parse(JSON.stringify(mindMapInstance.getData(false)))
    const updatedCount = normalizeTreeFormulasToLatex(cloned)
    if (updatedCount > 0) {
      runWithoutDirty(() => {
        mindMapInstance.setData(cloned)
      })
      hasUnsavedChanges.value = true
    }
    return updatedCount
  }

  function hasInstance(): boolean {
    return Boolean(mindMapInstance)
  }

  function fitView() {
    mindMapInstance?.view?.fit()
  }

  function zoomIn() {
    mindMapInstance?.view?.enlarge()
  }

  function zoomOut() {
    mindMapInstance?.view?.narrow()
  }

  function zoomReset() {
    if (mindMapInstance?.view && mindMapInstance?.renderer?.root) {
      mindMapInstance.view.setScale(1)
      mindMapInstance.renderer.setRootNodeCenter()
      currentZoomDisplay.value = '100%'
    }
  }

  /** 导出高清 PNG 或矢量 SVG（导出前自动内联 KaTeX CSS 与 Base64 字体，保障公式 100% 保真） */
  async function exportMindMap(format: 'png' | 'svg', title: string) {
    if (!mindMapInstance || isExporting.value) return
    try {
      isExporting.value = true
      activeExportKatexCss = await getExportKatexCss()
      await mindMapInstance.export(format, true, title || '思维导图')
    } finally {
      isExporting.value = false
    }
  }

  /** 兼容旧调用的导出 PNG 快捷方法 */
  async function exportImage(title: string) {
    await exportMindMap('png', title)
  }

  /** 右侧抽屉滑入时平滑平移画布，避免当前板块被抽屉遮挡 */
  function focusActiveNodeForDrawer() {
    if (!mindMapInstance || !activeNode.value) return
    try {
      mindMapInstance.renderer?.moveNodeToCenter(activeNode.value, false)
      setTimeout(() => {
        mindMapInstance?.view?.translateX(-180)
      }, 60)
    } catch {
      // 忽略画布尚未稳定时的瞬态异常
    }
  }

  /** 刷新当前节点的错题数量 Tag 徽标（保持语义化胶囊风格） */
  function refreshActiveNodeTag() {
    if (!activeNode.value) return
    const nodeData = activeNode.value.nodeData.data
    const mCount = (nodeData.mistake_ids || []).length

    const existingTags = (nodeData.tag || []).filter((t: any) => {
      const text = extractTagText(t)
      return !text.startsWith('🔴') && !text.startsWith('🟢')
    })
    if (mCount > 0) {
      existingTags.unshift(styleTagForRender(`🔴 ${mCount} 错题`))
    }
    nodeData.tag = existingTags.length > 0 ? existingTags : undefined
    activeNode.value.render()
  }

  onMounted(() => {
    window.addEventListener('resize', handleContainerResize)
    window.addEventListener('orientationchange', handleContainerResize)
  })

  onUnmounted(() => {
    window.removeEventListener('keydown', handleGlobalKeydown)
    window.removeEventListener('resize', handleContainerResize)
    window.removeEventListener('orientationchange', handleContainerResize)
    if (resizeObserver) {
      resizeObserver.disconnect()
      resizeObserver = null
    }
    if (resizeRafId !== null) {
      cancelAnimationFrame(resizeRafId)
      resizeRafId = null
    }
    if (mindMapInstance) {
      mindMapInstance.destroy()
      mindMapInstance = null
    }
  })

  return {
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
    destroyMindMap,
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
    exportImage,
    focusActiveNodeForDrawer,
    refreshActiveNodeTag,
  }
}
