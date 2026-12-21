/**
 * 统一 LaTeX 数学与化学公式渲染内核（单一真相源）
 *
 * 同时服务于思维导图画布节点、编辑实时预览浮条与全站 FormulaRenderer：
 * - 内置 katex/contrib/mhchem 扩展，原生支持 \ce{...} 化学方程式与 \pu{...} 物理单位；
 * - 统一维护考研数学与化工原理宏表，并按次浅拷贝防止跨公式宏污染；
 * - 使用占位符隔离管线严格转义公式外 HTML 字符，彻底杜绝不等式 (<, >) 吞字或破坏 DOM；
 * - 为 SVG foreignObject 导图节点提供 output:'html' 轻量渲染与 KaTeX 字体就绪预加载。
 */
import katex from 'katex'
import 'katex/contrib/mhchem'
import { normalizeBareFormulasToLatex } from './mindmapFormulaAuto.ts'

/** 考研数学与化工原理统一 KaTeX 宏定义 */
export const KATEX_MACROS: Record<string, string> = {
  '\\d': '\\mathrm{d}',
  '\\e': '\\mathrm{e}',
  '\\i': '\\mathrm{i}',
  '\\bm': '\\boldsymbol',
  '\\ne': '\\neq',
  '\\ge': '\\geqslant',
  '\\le': '\\leqslant',
  '\\geq': '\\geqslant',
  '\\leq': '\\leqslant',
  '\\R': '\\mathbb{R}',
  '\\N': '\\mathbb{N}',
  '\\Z': '\\mathbb{Z}',
  '\\Q': '\\mathbb{Q}',
  '\\C': '\\mathbb{C}',
  '\\empty': '\\emptyset',
}

/** 独立无定界符纯 LaTeX 表达式特征（用于兜底识别如答案字段或单个纯公式节点） */
const BARE_LATEX_COMMAND_RE =
  /^[-+±(]?\s*\\(?:frac|dfrac|tfrac|sqrt|mathrm|mathbf|mathbb|mathcal|mathfrak|mathsf|mathtt|boldsymbol|bm|text|operatorname|left|right|int|iint|iiint|oint|sum|prod|lim|limsup|liminf|partial|nabla|sin|cos|tan|cot|sec|csc|arcsin|arccos|arctan|sinh|cosh|tanh|ln|log|lg|exp|det|max|min|sup|inf|arg|dim|ker|rank|alpha|beta|gamma|delta|Delta|varepsilon|epsilon|theta|vartheta|lambda|mu|nu|xi|pi|rho|sigma|tau|phi|varphi|chi|psi|omega|Omega|infty|times|cdot|cdots|ldots|dots|le|ge|ne|leq|geq|leqslant|geqslant|pm|mp|ce|pu|vec|hat|bar|tilde|overline|underline)\b/

export interface RenderKatexOptions {
  display?: boolean
  output?: 'html' | 'htmlAndMathml' | 'mathml'
}

export interface RenderMindMapRichTextOptions {
  /** 是否自动将无定界符的裸工程/数学公式规范化为标准 LaTeX（导图场景默认开启） */
  autoNormalizeBareMath?: boolean
}

export interface MindMapRichTextResult {
  html: string
  hasMath: boolean
  hasRichContent: boolean
}

/** HTML 特殊字符安全转义 */
export function escapeHtml(str: string): string {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;')
}

/**
 * 预处理原始文本中的转义字面量换行符（保留 \ne、\nabla 等合法 LaTeX 命令）
 */
export function normalizeEscapedNewlines(raw: string): string {
  return raw.replace(/(?<!\\)(?:\\r)?\\n(?=[^a-zA-Z]|$)/g, '\n')
}

/**
 * 预处理真题填空横线、中文下标与常见公式微调，确保基准高度与可见性
 */
export function prepareLatexExpression(tex: string): string {
  let prepared = tex.trim()
  prepared = prepared.replace(
    /\\underline\{\s*\\hspace\{([^}]+)\}\s*\}/g,
    '\\underline{\\vphantom{A}\\hspace{$1}}',
  )
  prepared = prepared.replace(
    /\\underline\{\s*(?:\\quad\s*)+\}/g,
    '\\underline{\\vphantom{A}\\hspace{2.5em}}',
  )
  prepared = prepared.replace(
    /\\underline\{\s*(?:\\qquad\s*)+\}/g,
    '\\underline{\\vphantom{A}\\hspace{3.5em}}',
  )
  // 容错手写中文裸下标（例如 $r_外$、$\Delta t_总$ -> $r_{\text{外}}$）
  prepared = prepared.replace(/_([\u4e00-\u9fa5]{1,3})/g, '_{\\text{$1}}')
  prepared = prepared.replace(/_\{([\u4e00-\u9fa5\s]+)\}/g, (_m, inner: string) => `_{\\text{${inner.trim()}}}`)
  return prepared
}

/**
 * 安全渲染单条 KaTeX 公式（含 mhchem 化学式与考研宏表）
 */
export function renderKatex(tex: string, options: RenderKatexOptions = {}): string {
  const display = options.display ?? false
  const output = options.output ?? 'htmlAndMathml'
  const preparedTex = prepareLatexExpression(tex)

  if (!preparedTex) return ''

  try {
    return katex.renderToString(preparedTex, {
      displayMode: display,
      output,
      throwOnError: false,
      strict: false,
      trust: true,
      errorColor: '#dc2626',
      macros: { ...KATEX_MACROS },
    })
  } catch {
    const escaped = escapeHtml(tex)
    const delim = display ? '$$' : '$'
    return `<code class="katex-error-pill" title="LaTeX 语法解析失败">${delim}${escaped}${delim}</code>`
  }
}

/**
 * 检测文本中是否包含裸写的纯 LaTeX 表达式（无定界符但直接以常见 LaTeX 命令开头）
 */
export function isBareLatexExpression(raw: string): boolean {
  const trimmed = raw.trim()
  if (!trimmed) return false
  if (
    trimmed.includes('$') ||
    trimmed.includes('\\(') ||
    trimmed.includes('\\[') ||
    trimmed.includes('\\begin{')
  ) {
    return false
  }
  return BARE_LATEX_COMMAND_RE.test(trimmed)
}

/**
 * 将思维导图节点文本解析并渲染为安全、高精度 KaTeX 富文本 HTML
 *
 * 特性：
 * 1. 默认自动识别并升级无定界符的裸工程/数学公式（复杂主方程自动升格居中块级 $$...$$）；
 * 2. 严格保护 $$...$$、\[...\]、\(...\)、$...$（忽略转义 \$）及裸 \begin{...}...\end{...}；
 * 3. 对公式外部的所有纯文本执行 escapeHtml，防止 <、>、&（如金属 > 非金属）破坏 DOM；
 * 4. 采用 output:'html' 渲染数学公式，杜绝 SVG foreignObject 中的 MathML 双影与冗余 DOM；
 * 5. 行内公式保持自然基线对齐（不使用 align-middle），并支持轻量 **加粗** 与 `行内标记`。
 */
export function renderMindMapRichText(
  rawText: string,
  options: RenderMindMapRichTextOptions = {},
): MindMapRichTextResult {
  if (!rawText || typeof rawText !== 'string') {
    return { html: rawText || '', hasMath: false, hasRichContent: false }
  }

  const autoNormalizeBareMath = options.autoNormalizeBareMath ?? true
  let working = normalizeEscapedNewlines(rawText)

  // 兜底识别无定界符纯公式（例如用户直接输入 \frac{a}{\varepsilon^3} 或 \ce{CO2}）
  if (isBareLatexExpression(working)) {
    working = `$${working.trim()}$`
  } else if (autoNormalizeBareMath) {
    // 自动将存量或手写的裸写工程公式（如 q_L = 2π(t_1-t_2)/Σ[...]）升级为标准 LaTeX
    working = normalizeBareFormulasToLatex(working).text
  }

  interface MathSlot {
    html: string
    display: boolean
    raw: string
  }
  const mathSlots: MathSlot[] = []

  function protectMath(tex: string, display: boolean): string {
    const trimmed = tex.trim()
    const rendered = renderKatex(trimmed, { display, output: 'html' })
    const idx = mathSlots.length
    mathSlots.push({ html: rendered, display, raw: trimmed })
    return `KDBMATHSLOT${idx}END`
  }

  // 1. 块级公式 $$...$$（支持跨行非贪婪）
  working = working.replace(/(?<!\\)\$\$([\s\S]+?)(?<!\\)\$\$/g, (match, tex: string) => {
    if (!tex.trim()) return match
    return protectMath(tex, true)
  })

  // 2. 块级公式 \[...\]（支持跨行）
  working = working.replace(/\\\[([\s\S]+?)\\\]/g, (match, tex: string) => {
    if (!tex.trim()) return match
    return protectMath(tex, true)
  })

  // 3. 行内公式 \(...\)（支持跨行）
  working = working.replace(/\\\(([\s\S]+?)\\\)/g, (match, tex: string) => {
    if (!tex.trim()) return match
    return protectMath(tex, false)
  })

  // 4. 行内公式 $...$（忽略转义 \$，允许单段内换行，禁止跨空行）
  working = working.replace(/(?<!\\)\$((?:\\\$|[^\$\n]|\n(?!\n))+?)(?<!\\)\$/g, (match, tex: string) => {
    const trimmed = tex.trim()
    if (!trimmed) return match
    return protectMath(trimmed, false)
  })

  // 5. 兜底未带定界符的独立 LaTeX 环境（如 \begin{cases}...\end{cases}）
  working = working.replace(/\\begin\{([a-zA-Z0-9*]+)\}([\s\S]*?)\\end\{\1\}/g, (_match, env: string, body: string) => {
    return protectMath(`\\begin{${env}}${body}\\end{${env}}`, true)
  })

  const hasMath = mathSlots.length > 0
  const hasInlineFormatting =
    /\*\*[^*\n]+?\*\*/.test(working) || /`[^`\n]+?`/.test(working)

  // 无数学公式且无行内加粗/代码时，保持纯文本模式（使用原生 SVG Text 极速渲染）
  if (!hasMath && !hasInlineFormatting) {
    return { html: rawText, hasMath: false, hasRichContent: false }
  }

  // 还原公式外部的转义货币符号 \$ -> $
  working = working.replace(/\\\$/g, '$')

  // 安全转义公式外部所有纯文本字符（彻底杜绝 < / > / & 吞字）
  let safeHtml = escapeHtml(working)

  // 轻量行内代码 `...`
  const codeSlots: string[] = []
  safeHtml = safeHtml.replace(/`([^`\n]+?)`/g, (_m, code: string) => {
    const idx = codeSlots.length
    codeSlots.push(`<code class="smm-inline-code">${code}</code>`)
    return `KDBCODESLOT${idx}END`
  })

  // 轻量行内加粗 **...**
  safeHtml = safeHtml.replace(/\*\*([^*\n]+?)\*\*/g, '<strong class="smm-inline-bold">$1</strong>')

  // 还原行内代码槽位
  codeSlots.forEach((snippet, i) => {
    safeHtml = safeHtml.replace(`KDBCODESLOT${i}END`, snippet)
  })

  // 换行处理
  safeHtml = safeHtml.replace(/\n/g, '<br>')

  // 还原所有数学公式槽位（行内公式保持自然基线对齐）
  mathSlots.forEach(({ html: mathHtml, display, raw }, i) => {
    const token = `KDBMATHSLOT${i}END`
    const aria = escapeHtml(raw)
    const wrapped = display
      ? `<div class="katex-display-wrap" aria-label="${aria}">${mathHtml}</div>`
      : `<span class="katex-inline-wrap" aria-label="${aria}">${mathHtml}</span>`
    safeHtml = safeHtml.replace(token, wrapped)
  })

  // 清理块级公式前后多余的 <br>，避免节点内部出现大段空行
  safeHtml = safeHtml
    .replace(/(?:<br>\s*)+(<div class="katex-display-wrap")/g, '$1')
    .replace(/(<\/div>)(?:\s*<br>)+/g, '$1')

  return {
    html: `<div class="smm-katex-node">${safeHtml}</div>`,
    hasMath,
    hasRichContent: true,
  }
}

let fontsPreloadPromise: Promise<void> | null = null

/**
 * 预热并等待核心 KaTeX 数学字体就绪，避免画布初次测算节点宽高时因回退字体偏差导致裁切或重叠
 */
export function preloadKatexFonts(timeoutMs = 600): Promise<void> {
  if (typeof document === 'undefined' || !('fonts' in document)) {
    return Promise.resolve()
  }
  if (!fontsPreloadPromise) {
    const fontSet = document.fonts
    const loadTasks: Promise<unknown>[] = [
      fontSet.ready,
      fontSet.load('14px KaTeX_Main'),
      fontSet.load('italic 14px KaTeX_Math'),
      fontSet.load('14px KaTeX_Size1'),
    ]
    const allSettled = Promise.allSettled(loadTasks).then(() => undefined)
    const timeout = new Promise<void>(resolve => {
      setTimeout(resolve, timeoutMs)
    })
    fontsPreloadPromise = Promise.race([allSettled, timeout])
  }
  return fontsPreloadPromise
}
