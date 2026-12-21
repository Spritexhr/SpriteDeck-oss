/**
 * 思维导图精选主题体系、分支彩虹色系、布局选项与语义化标签配置
 *
 * 借鉴开源项目 Mind Elixir / XMind / Markmap / SimpleMindMap 旗舰美学，
 * 深度贴合本项目 Apple Translucent & Glassmorphism 视觉规范：
 * - 4 套精心调校主题：Apple 晴空彩虹 / 学术底线极简 / 青岚护眼 / 深墨专注（严格零紫色）；
 * - 统一系统字体栈、层级字号/圆角阶梯、柔和卡片投影与平滑贝塞尔曲线；
 * - 语义化标签胶囊映射（保存时可 100% 还原为纯字符串，兼容后端与 MCP）。
 */

export type MindMapThemeId =
  | 'appleRainbow'
  | 'academicMinimal'
  | 'botanicalCalm'
  | 'obsidianFocus'

export type MindMapLayoutId =
  | 'logicalStructure'
  | 'mindMap'
  | 'catalogOrganization'
  | 'organizationStructure'

export type MindMapLineStyle = 'curve' | 'straight'

export interface MindMapThemeMeta {
  id: MindMapThemeId
  name: string
  subtitle: string
  isDark: boolean
  canvasBg: string
  /** 是否默认开启主分支彩虹脉络 */
  rainbowDefault: boolean
  /** 彩虹分支颜色序列（按主分支循环着色） */
  rainbowColors: string[]
  /** 预览色卡信息，用于外观面板缩略示意 */
  preview: {
    bg: string
    root: string
    node: string
    border: string
    lines: string[]
    useLineStyle?: boolean
  }
  /** 展开/收起数字徽章颜色 */
  expandBtnStyle: {
    color: string
    fill: string
    fontSize: number
    strokeColor: string
    fontColor: string
  }
  /** 节点悬停/激活高光边框色 */
  hoverRectColor: string
  /** simple-mind-map defineTheme 完整主题配置 */
  config: Record<string, any>
}

export interface MindMapTagObject {
  text: string
  style?: {
    fill?: string
    radius?: number
    fontSize?: number
    height?: number
    paddingX?: number
  }
}

export const MINDMAP_FONT_FAMILY =
  '-apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Segoe UI", Roboto, system-ui, sans-serif'

/** 业务自定义字段白名单：避免 simple-mind-map 将其误判为节点样式属性 */
export const MINDMAP_NON_STYLE_NODE_PROPS = [
  'raw_text',
  'raw_tags',
  'db_id',
  'node_type',
  'mistake_ids',
  'mistake_count',
  'unresolved_count',
  'importance',
  'frequency',
]

/** 4 套内置精选主题 */
export const MINDMAP_THEMES: MindMapThemeMeta[] = [
  {
    id: 'appleRainbow',
    name: '晴空彩虹',
    subtitle: 'Apple 柔白卡片 · 分支彩虹曲线',
    isDark: false,
    canvasBg: '#F5F5F7',
    rainbowDefault: true,
    rainbowColors: [
      '#0071E3', // 苹果海蓝
      '#0D9488', // 青碧
      '#D97706', // 琥珀
      '#E11D48', // 珊瑚红
      '#059669', // 翡翠绿
      '#0284C7', // 晴空蓝
      '#EA580C', // 暖橙
    ],
    preview: {
      bg: '#F5F5F7',
      root: '#0071E3',
      node: '#FFFFFF',
      border: '#DCE3EE',
      lines: ['#0071E3', '#0D9488', '#D97706', '#E11D48'],
    },
    expandBtnStyle: {
      color: '#4B5563',
      fill: '#FFFFFF',
      fontSize: 11,
      strokeColor: '#CBD5E1',
      fontColor: '#1A1A1C',
    },
    hoverRectColor: '#0071E3',
    config: {
      backgroundColor: '#F5F5F7',
      paddingX: 14,
      paddingY: 7,
      lineWidth: 2,
      lineColor: '#0071E3',
      lineStyle: 'curve',
      lineRadius: 8,
      rootLineKeepSameInCurve: false,
      rootLineStartPositionKeepSameInCurve: false,
      nodeUseLineStyle: false,
      generalizationLineWidth: 1.8,
      generalizationLineColor: '#94A3B8',
      associativeLineColor: '#64748B',
      associativeLineActiveColor: '#0071E3',
      root: {
        shape: 'rectangle',
        gradientStyle: true,
        startColor: '#0071E3',
        endColor: '#1D63DC',
        startDir: [0, 0],
        endDir: [1, 1],
        fillColor: '#0071E3',
        fontFamily: MINDMAP_FONT_FAMILY,
        color: '#FFFFFF',
        fontSize: 16,
        fontWeight: 'bold',
        borderColor: 'transparent',
        borderWidth: 0,
        borderRadius: 14,
        paddingX: 22,
        paddingY: 12,
        hoverRectColor: '#3B82F6',
        hoverRectRadius: 16,
        tagPlacement: 'bottom',
      },
      second: {
        shape: 'rectangle',
        marginX: 84,
        marginY: 28,
        fillColor: '#FFFFFF',
        fontFamily: MINDMAP_FONT_FAMILY,
        color: '#1A1A1C',
        fontSize: 15,
        fontWeight: '600',
        borderColor: '#D5DFEC',
        borderWidth: 1.2,
        borderRadius: 12,
        paddingX: 16,
        paddingY: 9,
        hoverRectColor: '#0071E3',
        hoverRectRadius: 14,
        tagPlacement: 'bottom',
      },
      node: {
        shape: 'rectangle',
        marginX: 52,
        marginY: 14,
        fillColor: '#FFFFFF',
        fontFamily: MINDMAP_FONT_FAMILY,
        color: '#28282B',
        fontSize: 14,
        fontWeight: 'normal',
        borderColor: '#E3E7EF',
        borderWidth: 1,
        borderRadius: 10,
        paddingX: 13,
        paddingY: 7,
        hoverRectColor: '#0071E3',
        hoverRectRadius: 12,
        tagPlacement: 'right',
      },
      generalization: {
        shape: 'rectangle',
        fillColor: '#FFFBEB',
        borderColor: '#F59E0B',
        borderWidth: 1.2,
        borderRadius: 10,
        color: '#92400E',
        fontFamily: MINDMAP_FONT_FAMILY,
        fontSize: 13,
      },
    },
  },
  {
    id: 'academicMinimal',
    name: '学术极简',
    subtitle: 'Markmap 底线风 · 超高信息密度',
    isDark: false,
    canvasBg: '#FAF9F6',
    rainbowDefault: true,
    rainbowColors: [
      '#1D4ED8',
      '#0F766E',
      '#B45309',
      '#BE123C',
      '#15803D',
      '#0369A1',
      '#C2410C',
    ],
    preview: {
      bg: '#FAF9F6',
      root: '#1E3A5F',
      node: '#F2EFE9',
      border: '#D6D0C4',
      lines: ['#1D4ED8', '#0F766E', '#B45309', '#BE123C'],
      useLineStyle: true,
    },
    expandBtnStyle: {
      color: '#475569',
      fill: '#FAF9F6',
      fontSize: 11,
      strokeColor: '#CBD5E1',
      fontColor: '#1E293B',
    },
    hoverRectColor: '#1D4ED8',
    config: {
      backgroundColor: '#FAF9F6',
      paddingX: 10,
      paddingY: 6,
      lineWidth: 2,
      lineColor: '#1D4ED8',
      lineStyle: 'curve',
      lineRadius: 6,
      rootLineKeepSameInCurve: false,
      rootLineStartPositionKeepSameInCurve: false,
      nodeUseLineStyle: true,
      root: {
        shape: 'rectangle',
        gradientStyle: false,
        fillColor: '#1E3A5F',
        fontFamily: MINDMAP_FONT_FAMILY,
        color: '#FFFFFF',
        fontSize: 16,
        fontWeight: 'bold',
        borderColor: 'transparent',
        borderWidth: 0,
        borderRadius: 10,
        paddingX: 20,
        paddingY: 11,
        hoverRectColor: '#2563EB',
        hoverRectRadius: 12,
        tagPlacement: 'bottom',
      },
      second: {
        shape: 'rectangle',
        marginX: 74,
        marginY: 22,
        fillColor: '#F3EFE8',
        fontFamily: MINDMAP_FONT_FAMILY,
        color: '#1C2430',
        fontSize: 15,
        fontWeight: '600',
        borderColor: '#DBD5C9',
        borderWidth: 1,
        borderRadius: 9,
        paddingX: 14,
        paddingY: 8,
        hoverRectColor: '#1D4ED8',
        hoverRectRadius: 11,
        tagPlacement: 'bottom',
      },
      node: {
        shape: 'rectangle',
        marginX: 46,
        marginY: 10,
        fillColor: 'transparent',
        fontFamily: MINDMAP_FONT_FAMILY,
        color: '#24292F',
        fontSize: 14,
        fontWeight: 'normal',
        borderColor: 'transparent',
        borderWidth: 0,
        borderRadius: 6,
        paddingX: 8,
        paddingY: 5,
        hoverRectColor: '#1D4ED8',
        hoverRectRadius: 8,
        tagPlacement: 'right',
      },
    },
  },
  {
    id: 'botanicalCalm',
    name: '青岚护眼',
    subtitle: '清新翠青单色系 · 沉浸久看不累',
    isDark: false,
    canvasBg: '#F3F7F5',
    rainbowDefault: false,
    rainbowColors: [
      '#0F766E',
      '#0D9488',
      '#047857',
      '#0E7490',
      '#15803D',
      '#0284C7',
    ],
    preview: {
      bg: '#F3F7F5',
      root: '#0F766E',
      node: '#FFFFFF',
      border: '#B9DCD3',
      lines: ['#0F766E', '#0D9488', '#047857', '#0E7490'],
    },
    expandBtnStyle: {
      color: '#0F766E',
      fill: '#FFFFFF',
      fontSize: 11,
      strokeColor: '#99D5C9',
      fontColor: '#134E4A',
    },
    hoverRectColor: '#0D9488',
    config: {
      backgroundColor: '#F3F7F5',
      paddingX: 14,
      paddingY: 7,
      lineWidth: 2,
      lineColor: '#14867A',
      lineStyle: 'curve',
      lineRadius: 8,
      rootLineKeepSameInCurve: false,
      rootLineStartPositionKeepSameInCurve: false,
      nodeUseLineStyle: false,
      root: {
        shape: 'rectangle',
        gradientStyle: true,
        startColor: '#0F766E',
        endColor: '#0D9488',
        startDir: [0, 0],
        endDir: [1, 1],
        fillColor: '#0F766E',
        fontFamily: MINDMAP_FONT_FAMILY,
        color: '#FFFFFF',
        fontSize: 16,
        fontWeight: 'bold',
        borderColor: 'transparent',
        borderWidth: 0,
        borderRadius: 14,
        paddingX: 22,
        paddingY: 12,
        hoverRectColor: '#14B8A6',
        hoverRectRadius: 16,
        tagPlacement: 'bottom',
      },
      second: {
        shape: 'rectangle',
        marginX: 84,
        marginY: 28,
        fillColor: '#FFFFFF',
        fontFamily: MINDMAP_FONT_FAMILY,
        color: '#134E4A',
        fontSize: 15,
        fontWeight: '600',
        borderColor: '#B8DDD4',
        borderWidth: 1.2,
        borderRadius: 12,
        paddingX: 16,
        paddingY: 9,
        hoverRectColor: '#0D9488',
        hoverRectRadius: 14,
        tagPlacement: 'bottom',
      },
      node: {
        shape: 'rectangle',
        marginX: 52,
        marginY: 14,
        fillColor: '#FFFFFF',
        fontFamily: MINDMAP_FONT_FAMILY,
        color: '#1F3A36',
        fontSize: 14,
        fontWeight: 'normal',
        borderColor: '#D6EBE5',
        borderWidth: 1,
        borderRadius: 10,
        paddingX: 13,
        paddingY: 7,
        hoverRectColor: '#0D9488',
        hoverRectRadius: 12,
        tagPlacement: 'right',
      },
    },
  },
  {
    id: 'obsidianFocus',
    name: '深墨专注',
    subtitle: '炭蓝夜视护眼 · 高对比无刺眼紫',
    isDark: true,
    canvasBg: '#16191F',
    rainbowDefault: true,
    rainbowColors: [
      '#38BDF8', // 晴空蓝
      '#34D399', // 薄荷绿
      '#FBBF24', // 暖金
      '#FB7185', // 珊瑚红
      '#2DD4BF', // 青绿
      '#60A5FA', // 冰蓝
      '#FB923C', // 暖橙
    ],
    preview: {
      bg: '#16191F',
      root: '#0A84FF',
      node: '#1F242D',
      border: '#343D4B',
      lines: ['#38BDF8', '#34D399', '#FBBF24', '#FB7185'],
    },
    expandBtnStyle: {
      color: '#CBD5E1',
      fill: '#242A35',
      fontSize: 11,
      strokeColor: '#475569',
      fontColor: '#F1F5F9',
    },
    hoverRectColor: '#38BDF8',
    config: {
      backgroundColor: '#16191F',
      paddingX: 14,
      paddingY: 7,
      lineWidth: 2,
      lineColor: '#38BDF8',
      lineStyle: 'curve',
      lineRadius: 8,
      rootLineKeepSameInCurve: false,
      rootLineStartPositionKeepSameInCurve: false,
      nodeUseLineStyle: false,
      root: {
        shape: 'rectangle',
        gradientStyle: true,
        startColor: '#0A84FF',
        endColor: '#0284C7',
        startDir: [0, 0],
        endDir: [1, 1],
        fillColor: '#0A84FF',
        fontFamily: MINDMAP_FONT_FAMILY,
        color: '#FFFFFF',
        fontSize: 16,
        fontWeight: 'bold',
        borderColor: 'transparent',
        borderWidth: 0,
        borderRadius: 14,
        paddingX: 22,
        paddingY: 12,
        hoverRectColor: '#38BDF8',
        hoverRectRadius: 16,
        tagPlacement: 'bottom',
      },
      second: {
        shape: 'rectangle',
        marginX: 84,
        marginY: 28,
        fillColor: '#1F242D',
        fontFamily: MINDMAP_FONT_FAMILY,
        color: '#F1F5F9',
        fontSize: 15,
        fontWeight: '600',
        borderColor: '#354050',
        borderWidth: 1.2,
        borderRadius: 12,
        paddingX: 16,
        paddingY: 9,
        hoverRectColor: '#38BDF8',
        hoverRectRadius: 14,
        tagPlacement: 'bottom',
      },
      node: {
        shape: 'rectangle',
        marginX: 52,
        marginY: 14,
        fillColor: '#1B2028',
        fontFamily: MINDMAP_FONT_FAMILY,
        color: '#DCE4EE',
        fontSize: 14,
        fontWeight: 'normal',
        borderColor: '#2C3442',
        borderWidth: 1,
        borderRadius: 10,
        paddingX: 13,
        paddingY: 7,
        hoverRectColor: '#38BDF8',
        hoverRectRadius: 12,
        tagPlacement: 'right',
      },
    },
  },
]

export const MINDMAP_LAYOUT_OPTIONS: Array<{
  id: MindMapLayoutId
  label: string
  description: string
}> = [
  { id: 'logicalStructure', label: '逻辑树', description: '向右逐层展开，适合公式推导与复习梳理' },
  { id: 'mindMap', label: '放射图', description: '左右均衡放射，适合总览章节框架' },
  { id: 'catalogOrganization', label: '目录树', description: '自上而下分列，适合高密度考点对照' },
  { id: 'organizationStructure', label: '架构图', description: '纵深层级树状，适合分类决策树' },
]

export const DEFAULT_THEME_ID: MindMapThemeId = 'appleRainbow'
export const DEFAULT_LAYOUT_ID: MindMapLayoutId = 'logicalStructure'
export const DEFAULT_LINE_STYLE: MindMapLineStyle = 'curve'

const THEME_MAP = new Map<MindMapThemeId, MindMapThemeMeta>(
  MINDMAP_THEMES.map(item => [item.id, item]),
)

export function getMindMapThemeMeta(themeId?: string | null): MindMapThemeMeta {
  if (themeId && THEME_MAP.has(themeId as MindMapThemeId)) {
    return THEME_MAP.get(themeId as MindMapThemeId)!
  }
  return THEME_MAP.get(DEFAULT_THEME_ID)!
}

export function isValidLayoutId(layout?: string | null): layout is MindMapLayoutId {
  return MINDMAP_LAYOUT_OPTIONS.some(item => item.id === layout)
}

let themesRegistered = false

/**
 * 幂等注册 4 套定制主题及非样式字段白名单
 */
export function registerCustomMindMapThemes(MindMapCtor: any): void {
  if (!MindMapCtor || themesRegistered) return
  if (typeof MindMapCtor.extendNodeDataNoStylePropList === 'function') {
    MindMapCtor.extendNodeDataNoStylePropList(MINDMAP_NON_STYLE_NODE_PROPS)
  }
  if (typeof MindMapCtor.defineTheme === 'function') {
    for (const theme of MINDMAP_THEMES) {
      MindMapCtor.defineTheme(theme.id, theme.config)
    }
  }
  themesRegistered = true
}

/**
 * 提取标签文本（同时兼容原始字符串与已样式化对象）
 */
export function extractTagText(tag: string | MindMapTagObject): string {
  if (typeof tag === 'string') return tag
  return typeof tag?.text === 'string' ? tag.text : ''
}

/**
 * 将后端纯字符串标签装饰为语义化高可读药丸胶囊（兼容 simple-mind-map v0.10.3+ 对象标签格式）
 */
export function styleTagForRender(tag: string | MindMapTagObject): MindMapTagObject {
  const text = extractTagText(tag).trim()
  let fill = '#3B82F6' // 默认柔和蓝

  if (text.startsWith('🔴') || text.includes('待攻克') || text.includes('陷阱') || text.startsWith('⚠️')) {
    fill = '#E11D48' // 珊瑚警示红
  } else if (text.startsWith('🟢') || text.includes('已攻克') || text.includes('掌握')) {
    fill = '#059669' // 翡翠掌握绿
  } else if (text.startsWith('🔥') || text.includes('必考') || text.includes('高频')) {
    fill = '#D97706' // 琥珀高频橙
  } else if (text.startsWith('⭐')) {
    fill = '#B45309' // 暖金星级
  } else if (text.startsWith('💡') || text.includes('口诀') || text.includes('秒杀') || text.includes('通法')) {
    fill = '#0284C7' // 晴空巧解蓝
  } else if (/\b20\d{2}\b/.test(text) || /\b19\d{2}\b/.test(text) || text.includes('真题') || text.includes('总错题')) {
    fill = '#475569' // 沉稳学术灰
  }

  return {
    text,
    style: {
      fill,
      radius: 10,
      fontSize: 11,
      height: 20,
      paddingX: 9,
    },
  }
}

/**
 * 生成注入到画布及导出 SVG 中的主题配套 CSS（含节点投影与 KaTeX 基线精修）
 */
export function buildMindMapCanvasCss(themeId: MindMapThemeId): string {
  const meta = getMindMapThemeMeta(themeId)
  const isDark = meta.isDark
  const useShadow = !meta.config.nodeUseLineStyle

  const shapeShadow = useShadow
    ? isDark
      ? 'filter: drop-shadow(0 3px 10px rgba(0, 0, 0, 0.36));'
      : 'filter: drop-shadow(0 2px 6px rgba(15, 23, 42, 0.055));'
    : 'filter: none;'

  const inlineCodeBg = isDark ? 'rgba(255, 255, 255, 0.12)' : 'rgba(15, 23, 42, 0.06)'
  const inlineCodeColor = isDark ? '#F1F5F9' : '#1E293B'
  const displayBoxBg = isDark ? 'rgba(255, 255, 255, 0.055)' : 'rgba(15, 23, 42, 0.032)'
  const displayBoxBorder = isDark ? 'rgba(255, 255, 255, 0.09)' : 'rgba(15, 23, 42, 0.065)'
  const errorBg = isDark ? 'rgba(225, 29, 72, 0.18)' : '#FFF1F2'
  const errorBorder = isDark ? 'rgba(251, 113, 133, 0.45)' : '#FECDD3'
  const errorColor = isDark ? '#FDA4AF' : '#BE123C'

  return `
    .smm-node .smm-node-shape {
      ${shapeShadow}
      transition: filter 0.18s ease, stroke 0.18s ease;
    }
    .smm-node:hover .smm-node-shape {
      ${useShadow
        ? isDark
          ? 'filter: drop-shadow(0 5px 14px rgba(0, 0, 0, 0.48));'
          : 'filter: drop-shadow(0 4px 12px rgba(15, 23, 42, 0.095));'
        : ''}
    }
    .smm-expand-btn-text {
      font-family: ${MINDMAP_FONT_FAMILY};
      font-weight: 600;
    }
    foreignObject,
    .smm-text-node-wrap {
      overflow: visible !important;
    }
    .smm-richtext-node-wrap {
      overflow: visible !important;
      word-break: normal !important;
      display: block !important;
      line-height: 1.74 !important;
      padding: 2px 1px;
      user-select: none;
    }
    .smm-katex-node {
      line-height: 1.74;
      white-space: normal;
      word-break: break-word;
      color: inherit;
      user-select: none;
      font-family: ${MINDMAP_FONT_FAMILY};
    }
    .smm-katex-node .smm-inline-bold {
      font-weight: 700;
    }
    .smm-katex-node .smm-inline-code {
      display: inline-block;
      padding: 0 4px;
      margin: 0 1px;
      border-radius: 4px;
      font-size: 0.88em;
      font-family: "SF Mono", "JetBrains Mono", Menlo, Consolas, monospace;
      background: ${inlineCodeBg};
      color: ${inlineCodeColor};
      line-height: 1.4;
    }
    .smm-katex-node .katex {
      font-size: 1.07em;
      line-height: 1.28;
      color: inherit;
      text-rendering: auto;
    }
    .smm-katex-node .katex-html {
      white-space: nowrap;
    }
    .smm-katex-node .katex .frac-line {
      min-height: 0.055em;
    }
    .smm-katex-node .katex-inline-wrap {
      display: inline;
      vertical-align: baseline;
      margin: 0 2.5px;
    }
    .smm-katex-node .katex-display-wrap {
      display: block;
      margin: 7px 0 6px;
      padding: 6px 10px;
      border-radius: 8px;
      background: ${displayBoxBg};
      border: 1px solid ${displayBoxBorder};
      text-align: center;
      box-sizing: border-box;
    }
    .smm-katex-node .katex-display-wrap .katex {
      font-size: 1.08em;
    }
    .smm-katex-node .katex-display-wrap .katex-display {
      margin: 0 !important;
      padding: 2px 0;
    }
    .smm-katex-node .katex-error-pill {
      display: inline-block;
      padding: 0 4px;
      border-radius: 4px;
      font-size: 0.85em;
      font-family: monospace;
      background: ${errorBg};
      border: 1px solid ${errorBorder};
      color: ${errorColor};
    }
  `
}
