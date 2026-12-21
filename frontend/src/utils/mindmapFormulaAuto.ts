/**
 * 思维导图裸写工程/数学公式自动规范化为标准 LaTeX 引擎
 *
 * 专为思维导图中的存量与手写“无 $...$ 定界符伪 LaTeX / Unicode 工程公式”设计：
 * - 精准识别并保护已有 $...$ / $$...$$ / \(...\) / \[...\] / \begin{...} / 行内代码 / URL；
 * - 严格防误杀：跳过纯中文比较链（金属 > 非金属）、日期/章节斜杠（2024/05/01、选择/填空）、
 *   编程 snake_case 标识符（custom_block）与普通英文单词；
 * - 确定性转化：Unicode 希腊字母与算子、中文/多字母物理下标（Δt_总 -> \Delta t_{\text{总}}、
 *   d_cr -> d_{\mathrm{cr}}）、物理单位正体保护、微分与括号平衡分层分式；
 * - 复杂主方程自动换行居中升格为独立块级公式 $$...$$，并收敛紧邻行首的孤立标点；
 * - KaTeX throwOnError 严格校验兜底：任何语法异常均安全回退原文，零红色报错。
 */
import katex from 'katex'
import 'katex/contrib/mhchem'

export interface BareFormulaNormalizeResult {
  text: string
  changed: boolean
  convertedCount: number
  blockCount: number
}

/** Unicode 希腊字母与常用数学符号映射表 */
const UNICODE_SYMBOL_MAP: Record<string, string> = {
  'α': '\\alpha',
  'β': '\\beta',
  'γ': '\\gamma',
  'δ': '\\delta',
  'ε': '\\varepsilon',
  'ζ': '\\zeta',
  'η': '\\eta',
  'θ': '\\theta',
  'ι': '\\iota',
  'κ': '\\kappa',
  'λ': '\\lambda',
  'μ': '\\mu',
  'ν': '\\nu',
  'ξ': '\\xi',
  'π': '\\pi',
  'ρ': '\\rho',
  'σ': '\\sigma',
  'τ': '\\tau',
  'υ': '\\upsilon',
  'φ': '\\varphi',
  'χ': '\\chi',
  'ψ': '\\psi',
  'ω': '\\omega',
  'Γ': '\\Gamma',
  'Δ': '\\Delta',
  'Θ': '\\Theta',
  'Λ': '\\Lambda',
  'Ξ': '\\Xi',
  'Π': '\\Pi',
  'Σ': '\\sum',
  'Φ': '\\Phi',
  'Ψ': '\\Psi',
  'Ω': '\\Omega',
  '∫': '\\int',
  '∂': '\\partial',
  '∇': '\\nabla',
  '√': '\\sqrt',
  '∞': '\\infty',
  '∝': '\\propto',
  '≈': '\\approx',
  '≠': '\\neq',
  '≤': '\\leqslant',
  '≥': '\\geqslant',
  '±': '\\pm',
  '∓': '\\mp',
  '×': '\\times',
  '·': '\\cdot',
  '⋅': '\\cdot',
  '÷': '\\div',
  '∼': '\\sim',
  '~': '\\sim',
  '→': '\\to',
  '⇒': '\\implies',
  '↔': '\\leftrightarrow',
  '⇔': '\\iff',
  '↑': '\\uparrow',
  '↓': '\\downarrow',
  '′': "'",
}

const UNICODE_SUP_MAP: Record<string, string> = {
  '⁰': '0',
  '¹': '1',
  '²': '2',
  '³': '3',
  '⁴': '4',
  '⁵': '5',
  '⁶': '6',
  '⁷': '7',
  '⁸': '8',
  '⁹': '9',
  '⁺': '+',
  '⁻': '-',
}

const UNICODE_SUB_MAP: Record<string, string> = {
  '₀': '0',
  '₁': '1',
  '₂': '2',
  '₃': '3',
  '₄': '4',
  '₅': '5',
  '₆': '6',
  '₇': '7',
  '₈': '8',
  '₉': '9',
  '₊': '+',
  '₋': '-',
}

/** 物理/化工标准多字母无因次数与常见符号（不视作编程 snake_case） */
const DIMENSIONLESS_NAMES = new Set([
  'Re',
  'Nu',
  'Pr',
  'Gr',
  'Sc',
  'Sh',
  'Pe',
  'St',
  'Bi',
  'Fo',
  'Eu',
  'Fr',
  'Le',
  'NTU',
  'HTU',
  'LMTD',
])

/** 标准数学函数名 */
const MATH_FUNCTIONS = new Set([
  'ln',
  'lg',
  'log',
  'sin',
  'cos',
  'tan',
  'cot',
  'sec',
  'csc',
  'arcsin',
  'arccos',
  'arctan',
  'sinh',
  'cosh',
  'tanh',
  'exp',
  'lim',
  'max',
  'min',
  'sup',
  'inf',
  'det',
])

const GREEK_CHARS = 'αβγδεζηθικλμνξπρστυφχψωΓΔΘΛΞΠΣΦΨΩ'
const UNICODE_MATH_OPS = '∫∂∇√∞∝≈≠≤≥±∓×·⋅÷~∼→⇒↔⇔↑↓°℃′'
const UNICODE_SCRIPTS = '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻₀₁₂₃₄₅₆₇₈₉₊₋'
const MATH_BASE_CHAR_RE = new RegExp(
  `[A-Za-z0-9${GREEK_CHARS}${UNICODE_MATH_OPS}${UNICODE_SCRIPTS}_^+\\-*/=<>|()\\[\\]{}.,\\s]`,
)
const GREEK_ONLY_RE = new RegExp(`[${GREEK_CHARS}]`)
const RELATION_RAW_RE = /[=∝≈≠≤≥<>~∼→⇒↔⇔]/
const CJK_RE = /[\u4e00-\u9fa5]/

/** 紧跟在单字母前后表示选项/编号/类型的中文语境词（防止把"选A"、"D型"误当物理量） */
const OPTION_BEFORE_RE = /(?:选|选项|答案|为|是|第|图|表|式|法|组|类|型|级|卷|篇|章|节|题|版|项|步|点|看|按)\s*$/
const OPTION_AFTER_RE = /^\s*(?:项|选项|错|对|正确|错误|型|类|级|组|卷|篇|章|节|题|版|式|法|表|图|步|点)/

/** 识别复合/常见物理单位后缀（如 W/(m·℃)、W/(m²·K)、kPa、kg/m³、m/s、mm） */
const TRAILING_UNIT_RE =
  /(\d+(?:\.\d+)?)\s*(W\/\(m[²^2]?[·⋅*](?:℃|°C|K)\)|k?J\/\(k?g[·⋅*](?:℃|°C|K)\)|k?J\/\(k?mol[·⋅*](?:℃|°C|K)\)|W\/m[²2]|k?Pa[·⋅*]s|N[·⋅*]s\/m[²2]|k?g\/\(m[·⋅*]s\)|k?g\/m[³3]|k?g\/k?g|m[²³23]?\/(?:s|h|min)|k?mol\/(?:L|h|s|m[³3])|mmHg|MPa|kPa|Pa|kW|kJ|mm|cm|km|m|℃|°C|K|s|h)(?=$|[\s,;)）\]】=<>≤≥≈∝])/g

interface RawSpan {
  start: number
  end: number
  raw: string
}

/** 保护已有 LaTeX 定界符、行内代码、URL 与加粗标记，避免二次加工 */
function protectExistingSegments(input: string): { text: string; slots: string[] } {
  const slots: string[] = []
  const stash = (match: string): string => {
    const idx = slots.length
    slots.push(match)
    return `\uE000${idx}\uE001`
  }

  let working = input
  working = working.replace(/(?<!\\)\$\$[\s\S]+?(?<!\\)\$\$/g, stash)
  working = working.replace(/\\\[[\s\S]+?\\\]/g, stash)
  working = working.replace(/\\\([\s\S]+?\\\)/g, stash)
  working = working.replace(/(?<!\\)\$(?:\\\$|[^\$\n]|\n(?!\n))+?(?<!\\)\$/g, stash)
  working = working.replace(/\\begin\{([a-zA-Z0-9*]+)\}[\s\S]*?\\end\{\1\}/g, stash)
  working = working.replace(/`[^`\n]+?`/g, stash)
  working = working.replace(/https?:\/\/[^\s)）\]】]+/g, stash)
  working = working.replace(/\*\*/g, stash)

  return { text: working, slots }
}

/** 还原被保护的占位槽位 */
function restoreProtectedSegments(input: string, slots: string[]): string {
  return input.replace(/\uE000(\d+)\uE001/g, (_m, idxStr: string) => slots[Number(idxStr)] ?? '')
}

/** 检查字符串是否被一整对最外层圆括号严密包裹 */
function isWrappedByOuterParens(expr: string): boolean {
  const trimmed = expr.trim()
  if (trimmed.length < 2 || trimmed[0] !== '(' || trimmed[trimmed.length - 1] !== ')') {
    return false
  }
  let depth = 0
  for (let i = 0; i < trimmed.length; i++) {
    const ch = trimmed[i]
    if (ch === '(') depth += 1
    else if (ch === ')') {
      depth -= 1
      if (depth === 0 && i < trimmed.length - 1) return false
    }
  }
  return depth === 0
}

/** 剥离数学片段两端的空白、多余孤立标点与不配对的边界括号 */
function trimMathSpanBounds(text: string, rawStart: number, rawEnd: number): RawSpan | null {
  let start = rawStart
  let end = rawEnd

  // 去除两端空白
  while (start < end && /\s/.test(text[start])) start += 1
  while (end > start && /\s/.test(text[end - 1])) end -= 1

  // 去除两端明显不属于公式起止的孤立标点（如句尾英文句号、逗号等）
  while (start < end && /^[.,;:]$/.test(text[start])) start += 1
  while (end > start && /^[.,;:]$/.test(text[end - 1])) end -= 1

  // 收敛不配对的前导/尾随括号（例如 "(λ 小)" 中的前导 "("）
  let changed = true
  while (changed && start < end) {
    changed = false
    const slice = text.slice(start, end)
    // 检查前导 '(' / '[' 是否在片段内找不到匹配右括号
    if (slice[0] === '(' || slice[0] === '[') {
      const openCh = slice[0]
      const closeCh = openCh === '(' ? ')' : ']'
      let depth = 0
      let matched = false
      for (let i = 0; i < slice.length; i++) {
        if (slice[i] === openCh) depth += 1
        else if (slice[i] === closeCh) {
          depth -= 1
          if (depth === 0) {
            matched = true
            break
          }
        }
      }
      if (!matched) {
        start += 1
        while (start < end && /\s/.test(text[start])) start += 1
        changed = true
        continue
      }
    }
    // 检查尾随 ')' / ']' 是否在片段内找不到匹配左括号
    if (slice[slice.length - 1] === ')' || slice[slice.length - 1] === ']') {
      const closeCh = slice[slice.length - 1]
      const openCh = closeCh === ')' ? '(' : '['
      let depth = 0
      let matched = false
      for (let i = slice.length - 1; i >= 0; i--) {
        if (slice[i] === closeCh) depth += 1
        else if (slice[i] === openCh) {
          depth -= 1
          if (depth === 0) {
            matched = true
            break
          }
        }
      }
      if (!matched) {
        end -= 1
        while (end > start && /\s/.test(text[end - 1])) end -= 1
        changed = true
        continue
      }
    }
    // 如果整段被一对 ASCII 圆括号包裹且内部包含关系符（如 "(u < u_F)"、"(D < 0.8m)"），剥离外括号留给正文
    if (isWrappedByOuterParens(slice) && RELATION_RAW_RE.test(slice)) {
      start += 1
      end -= 1
      while (start < end && /\s/.test(text[start])) start += 1
      while (end > start && /\s/.test(text[end - 1])) end -= 1
      changed = true
    }
  }

  if (start >= end) return null
  return { start, end, raw: text.slice(start, end) }
}

/** 扫描文本中全部候选裸数学片段（允许内部携带显式中文下标 _总 / _{外}） */
function scanCandidateMathSpans(text: string): RawSpan[] {
  const spans: RawSpan[] = []
  let i = 0
  const len = text.length

  while (i < len) {
    // 跳过保护槽位
    if (text[i] === '\uE000') {
      const close = text.indexOf('\uE001', i + 1)
      i = close !== -1 ? close + 1 : i + 1
      continue
    }

    if (!MATH_BASE_CHAR_RE.test(text[i]) || /\s/.test(text[i])) {
      i += 1
      continue
    }

    const runStart = i
    while (i < len) {
      const ch = text[i]
      if (ch === '\uE000' || ch === '\n' || ch === '\r') break

      // 允许显式中文/复合下标（例如 Δt_总、r_外、r_{i+1}、Δt_{总}）作为数学原子继续延伸
      if (ch === '_' || ch === '^') {
        if (text[i + 1] === '{') {
          const closeBrace = text.indexOf('}', i + 2)
          if (closeBrace !== -1 && closeBrace - i <= 24) {
            i = closeBrace + 1
            continue
          }
        } else if (ch === '_') {
          const rest = text.slice(i + 1)
          const cjkSub = rest.match(/^[\u4e00-\u9fa5]{1,3}/)
          if (cjkSub) {
            i += 1 + cjkSub[0].length
            continue
          }
        }
      }

      if (MATH_BASE_CHAR_RE.test(ch)) {
        i += 1
      } else {
        break
      }
    }

    const trimmed = trimMathSpanBounds(text, runStart, i)
    if (trimmed) {
      spans.push(trimmed)
    }
  }

  return spans
}

/** 判断一个候选片段是否是编程 snake_case 标识符（防止误杀 custom_block、mistake_ids 等） */
function isProgrammingSnakeCase(span: string): boolean {
  const tokens = span.match(/[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+/g)
  if (!tokens) return false
  // 若整段只有一个标识符且下划线前为 >=3 位纯小写英文单词（不在物理无因次数名单内），判定为编程标识符
  if (tokens.length === 1 && tokens[0] === span) {
    const head = tokens[0].split('_')[0]
    if (head.length >= 3 && /^[a-z]+$/.test(head) && !DIMENSIONLESS_NAMES.has(head)) {
      return true
    }
    if (tokens[0].split('_').length >= 3 && /^[a-z0-9_]+$/.test(tokens[0])) {
      return true
    }
  }
  return false
}

/** 判断片段是否具备强数学/工程公式特征（绝不误杀纯中文对比、日期、普通英文词） */
function isStrongMathSpan(raw: string): boolean {
  const s = raw.trim()
  if (!s) return false

  // 排除纯数字、版本号、日期（2024/05/01）、纯数字区间（3~5、5~7、0.5~0.85）
  if (/^[\d\s.,:/\-~%()]+$/.test(s)) return false
  // 排除编号如 No.12、v0.10.3、6mm、0.8m（无关系符的孤立数量词）
  if (/^(?:No\.\d+|v?\d+(?:\.\d+)+|\d+(?:\.\d+)?\s*(?:mm|cm|km|m|s|h|min|kg|kPa|MPa|Pa|℃|°C|K|%|分|次))$/i.test(s)) {
    return false
  }
  // 排除纯运算符（例如 "金属 > 非金属" 中夹着的孤立 ">"）
  if (/^[=<>+\-*/~∼→⇒↔⇔|·⋅×÷\s()[\]{}]+$/.test(s)) return false
  // 排除纯英文普通单词/短语（不含下标、上标、关系符、斜杠、希腊字母、数学算子）
  if (/^[A-Za-z][A-Za-z0-9\s.'-]*$/.test(s)) return false
  // 排除纯大写缩写斜杠（如 A/B、PNG/SVG、TCP/IP、ON/OFF）与纯英文单词斜杠（如 foo/bar）
  if (/^[A-Za-z]{2,}(?:\s*\/\s*[A-Za-z]{2,})+$/.test(s) && !/^d[A-Za-z]\s*\/\s*d[A-Za-z]$/.test(s)) {
    return false
  }
  if (/^[A-Z]\s*\/\s*[A-Z](?:\s*\/\s*[A-Z])*$/.test(s)) return false
  // 排除孤立物理单位（无关系符且无变量，如 W/(m·℃)、kg/m³）
  if (
    /^(?:W\/\(m[²^2]?[·⋅*](?:℃|°C|K)\)|k?J\/\(k?g[·⋅*](?:℃|°C|K)\)|k?g\/k?g|k?g\/m[³3]|m[²³23]?\/[sh]|Pa[·⋅*]s)$/.test(
      s,
    )
  ) {
    return false
  }
  // 排除编程 snake_case
  if (isProgrammingSnakeCase(s)) return false

  // 强信号 1：含希腊字母（包括独立 λ、α、Δt、2π 等）
  if (GREEK_ONLY_RE.test(s)) return true

  // 强信号 2：含关系符（=、∝、≈、≠、≤、≥、<、>、~、→、⇒）且至少有一侧含有效数学变量/符号
  if (RELATION_RAW_RE.test(s)) {
    // 排除纯英文词 + 箭头/比较，要求至少出现数字、单/双字母变量、上下标、括号算式或希腊字母
    const hasOperand = /[A-Za-z]/.test(s) || /\d/.test(s)
    const isLongProseWords = /^[A-Za-z]{4,}\s*[<>→⇒=~]\s*[A-Za-z]{4,}$/.test(s)
    if (hasOperand && !isLongProseWords) return true
  }

  // 强信号 3：含显式上下标（_i、_{i+1}、_总、^2、^{0.8}、²³⁻¹₀₁₂）
  if (/[A-Za-z\u0370-\u03ff)）\]](?:_(?:\{[^{}]+\}|[A-Za-z0-9\u4e00-\u9fa5]+)|\^(?:\{[^{}]+\}|-?[A-Za-z0-9.]+))/.test(s)) {
    return true
  }
  if (new RegExp(`[A-Za-z0-9)）][${UNICODE_SCRIPTS}]`).test(s)) {
    return true
  }

  // 强信号 4：含明确微分、绝对值算式、数学函数调用或积分/求和/偏导/根号
  if (/[∫∂∇√∞∝]/.test(s)) return true
  if (/(?<![A-Za-z])d[A-Za-z]\s*\/\s*d[A-Za-z](?![A-Za-z])/.test(s)) return true
  if (/\b(?:ln|lg|log|sin|cos|tan|exp|lim)\s*\(/.test(s)) return true

  // 强信号 5：含乘法点号变量表达式（如 a_w·Z·A_T 或 Q·R）
  if (/[A-Za-z]\s*[·⋅×]\s*[A-Za-z]/.test(s)) return true

  return false
}

/** 判断在已包含强公式的节点内，片段是否为可安全升级的独立单字母物理量或函数名（如 Q、q、ln） */
function isContextMathAtom(raw: string, before: string, after: string): boolean {
  const s = raw.trim()
  if (!s) return false

  // 独立函数名（如 "ln 比值更大" 中的 ln）
  if (s === 'ln' || s === 'lg' || s === 'log') {
    const hasCjkContext = CJK_RE.test(before.slice(-4)) || CJK_RE.test(after.slice(0, 4))
    return hasCjkContext
  }

  // 单个 ASCII 物理量字母（如 "热流量 Q 与热通量 q 处处相等"、"散热损失 Q 最小"）
  if (/^[A-Za-z]$/.test(s)) {
    // 两侧不能紧连其他英文字母，且至少一侧邻近中文/中文标点
    const prevChar = before.slice(-1)
    const nextChar = after.slice(0, 1)
    if (/[A-Za-z0-9]/.test(prevChar) || /[A-Za-z0-9]/.test(nextChar)) return false
    if (!CJK_RE.test(before.slice(-6)) && !CJK_RE.test(after.slice(0, 6))) return false
    if (OPTION_BEFORE_RE.test(before.slice(-8)) || OPTION_AFTER_RE.test(after.slice(0, 6))) {
      return false
    }
    return true
  }

  return false
}

/** 将物理单位文本规范化为 LaTeX 正体 \mathrm{...} */
function formatPhysicalUnit(unit: string): string {
  // 先将纯字母单位词包裹为 \mathrm{...}，再替换 ℃/°C、上标与点乘，杜绝双重 \mathrm{\mathrm{C}}
  const withUprightLetters = unit.replace(/[A-Za-z]+/g, word => `\\mathrm{${word}}`)
  const normalized = withUprightLetters
    .replace(/℃|°\\mathrm\{C\}/g, '{}^{\\circ}\\mathrm{C}')
    .replace(/²/g, '^2')
    .replace(/³/g, '^3')
    .replace(/[·⋅*]/g, '\\cdot ')
  return `\\,${normalized}`
}

/** 将单段裸上下标、中文下标、Unicode 符号、微分与初等函数转为规范 LaTeX 符号流 */
function normalizeMathTokens(span: string): { expr: string; unitSlots: string[] } {
  const unitSlots: string[] = []

  // 1. 先保护数值后的物理单位（如 0.12 W/(m·℃)、0.8m），防止被当作斜体变量拆成分式
  let expr = span.replace(TRAILING_UNIT_RE, (_m, num: string, unit: string) => {
    const idx = unitSlots.length
    unitSlots.push(formatPhysicalUnit(unit))
    return `${num} \uE010${idx}\uE011`
  })

  // 2. Unicode 上下标转 ASCII ^ / _
  expr = expr.replace(/[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+/g, m => {
    const mapped = Array.from(m)
      .map(ch => UNICODE_SUP_MAP[ch] ?? ch)
      .join('')
    return mapped.length > 1 ? `^{${mapped}}` : `^${mapped}`
  })
  expr = expr.replace(/[₀₁₂₃₄₅₆₇₈₉₊₋]+/g, m => {
    const mapped = Array.from(m)
      .map(ch => UNICODE_SUB_MAP[ch] ?? ch)
      .join('')
    return mapped.length > 1 ? `_{${mapped}}` : `_${mapped}`
  })

  // 3. 规范化花括号内的中文下标（如 r_{外} -> r_{\text{外}}）
  expr = expr.replace(/_\{([^{}]+)\}/g, (_m, inner: string) => {
    if (!CJK_RE.test(inner)) return `_{${inner.trim()}}`
    const trimmed = inner.trim()
    if (/^[\u4e00-\u9fa5\s]+$/.test(trimmed)) {
      return `_{\\text{${trimmed}}}`
    }
    const wrapped = trimmed.replace(/([\u4e00-\u9fa5]+)/g, '\\text{$1}')
    return `_{${wrapped}}`
  })

  // 4. 规范化裸中文下标（如 Δt_总 -> Δt_{\text{总}}、r_外 -> r_{\text{外}}）
  expr = expr.replace(/_([\u4e00-\u9fa5]{1,3})/g, '_{\\text{$1}}')

  // 5. 规范化裸多字符英文/数字下标（防止 KaTeX 把 d_cr 渲染成 d_c r）
  expr = expr.replace(/_([A-Za-z0-9]{2,})/g, (_m, sub: string) => {
    if (/^[a-z]{2,}$/.test(sub)) {
      return `_{\\mathrm{${sub}}}`
    }
    return `_{${sub}}`
  })

  // 6. 规范化裸多字符或负号/小数上标（如 Re^0.8 -> Re^{0.8}、10^-3 -> 10^{-3}）
  expr = expr.replace(/\^(-?[0-9]+(?:\.[0-9]+)?|-?[A-Za-z]{2,})/g, (_m, sup: string) => {
    return sup.length > 1 ? `^{${sup}}` : `^${sup}`
  })

  // 7. 识别标准微分表达式 dt/dx、dT/dx、∂t/∂x（用特殊槽位防二次拆分）
  expr = expr.replace(/(?<![A-Za-z\\])d([A-Za-z])\s*\/\s*d([A-Za-z])(?![A-Za-z])/g, '\\frac{\\mathrm{d}$1}{\\mathrm{d}$2}')
  expr = expr.replace(/∂([A-Za-z])\s*\/\s*∂([A-Za-z])/g, '\\frac{\\partial $1}{\\partial $2}')

  // 8. 替换 Unicode 希腊字母与数学算子（后接英文字母时自动补空格防止命令粘连）
  let replaced = ''
  for (let i = 0; i < expr.length; i++) {
    const ch = expr[i]
    const cmd = UNICODE_SYMBOL_MAP[ch]
    if (cmd) {
      const next = expr[i + 1] || ''
      const needsSpace = cmd.startsWith('\\') && /[A-Za-z]/.test(next)
      replaced += needsSpace ? `${cmd} ` : cmd
    } else if (ch === '℃') {
      replaced += '{}^{\\circ}\\mathrm{C}'
    } else if (ch === '°') {
      replaced += '{}^{\\circ}'
    } else {
      replaced += ch
    }
  }
  expr = replaced

  // 9. 标准初等函数与无因次数规范化（跳过已带反斜杠的命令及下标内部 \mathrm{...}）
  const funcPattern = new RegExp(`(?<![A-Za-z\\\\])(${Array.from(MATH_FUNCTIONS).join('|')})(?![A-Za-z])`, 'g')
  expr = expr.replace(funcPattern, (_m, fn: string, offset: number, full: string) => {
    const before = full.slice(Math.max(0, offset - 10), offset)
    if (before.endsWith('\\mathrm{') || before.endsWith('\\text{')) return fn
    return `\\${fn}`
  })

  const dimPattern = new RegExp(`(?<![A-Za-z\\\\])(${Array.from(DIMENSIONLESS_NAMES).join('|')})(?![A-Za-z])`, 'g')
  expr = expr.replace(dimPattern, (_m, name: string, offset: number, full: string) => {
    const before = full.slice(Math.max(0, offset - 10), offset)
    if (before.endsWith('\\mathrm{') || before.endsWith('\\text{')) return name
    const prevNonSpace = full.slice(0, offset).trimEnd().slice(-1)
    const prefix = /[0-9}]/.test(prevNonSpace) ? '\\,' : ''
    return `${prefix}\\mathrm{${name}}`
  })

  return { expr, unitSlots }
}

/** 按顶层分隔符列表拆分表达式（忽略圆括号、方括号、花括号与绝对值内部） */
function splitTopLevelByOperators(
  expr: string,
  operators: string[],
  ignoreLeadingUnary = false,
): Array<{ text: string; opAfter: string }> {
  const parts: Array<{ text: string; opAfter: string }> = []
  let paren = 0
  let bracket = 0
  let brace = 0
  let absOpen = false
  let segStart = 0
  let i = 0

  while (i < expr.length) {
    const ch = expr[i]
    if (ch === '(') paren += 1
    else if (ch === ')' && paren > 0) paren -= 1
    else if (ch === '[') bracket += 1
    else if (ch === ']' && bracket > 0) bracket -= 1
    else if (ch === '{') brace += 1
    else if (ch === '}' && brace > 0) brace -= 1
    else if (ch === '|') absOpen = !absOpen

    if (paren === 0 && bracket === 0 && brace === 0 && !absOpen) {
      let matchedOp = ''
      for (const op of operators) {
        if (!expr.startsWith(op, i)) continue
        // 命令型运算符后不能紧跟字母（如 \to 不匹配 \top）
        if (op.startsWith('\\') && /[A-Za-z]/.test(expr[i + op.length] || '')) continue
        matchedOp = op
        break
      }

      if (matchedOp) {
        const beforeSeg = expr.slice(segStart, i).trim()
        if (ignoreLeadingUnary && (matchedOp === '+' || matchedOp === '-') && !beforeSeg) {
          i += matchedOp.length
          continue
        }
        parts.push({ text: expr.slice(segStart, i), opAfter: matchedOp })
        i += matchedOp.length
        segStart = i
        continue
      }
    }
    i += 1
  }

  parts.push({ text: expr.slice(segStart), opAfter: '' })
  return parts
}

/** 找出顶层（括号深度为 0）的所有斜杠 '/' 位置 */
function findTopLevelSlashes(expr: string): number[] {
  const indices: number[] = []
  let paren = 0
  let bracket = 0
  let brace = 0
  let absOpen = false

  for (let i = 0; i < expr.length; i++) {
    const ch = expr[i]
    if (ch === '(') paren += 1
    else if (ch === ')' && paren > 0) paren -= 1
    else if (ch === '[') bracket += 1
    else if (ch === ']' && bracket > 0) bracket -= 1
    else if (ch === '{') brace += 1
    else if (ch === '}' && brace > 0) brace -= 1
    else if (ch === '|') absOpen = !absOpen
    else if (ch === '/' && paren === 0 && bracket === 0 && brace === 0 && !absOpen) {
      indices.push(i)
    }
  }
  return indices
}

/** 递归把成对括号 () / [] 与绝对值 || 内部的裸分式转为规范 LaTeX 分式并自适应 \left / \right */
function convertNestedGroups(expr: string, depth: number): string {
  let out = ''
  let i = 0

  while (i < expr.length) {
    const ch = expr[i]

    // 绝对值 |...|
    if (ch === '|') {
      const close = expr.indexOf('|', i + 1)
      if (close !== -1) {
        const inner = convertAdditiveFractions(expr.slice(i + 1, close).trim(), depth)
        out += `\\left|${inner}\\right|`
        i = close + 1
        continue
      }
    }

    // 圆括号 (...) 或方括号 [...]
    if (ch === '(' || ch === '[') {
      const openCh = ch
      const closeCh = openCh === '(' ? ')' : ']'
      let level = 0
      let close = -1
      for (let j = i; j < expr.length; j++) {
        if (expr[j] === openCh) level += 1
        else if (expr[j] === closeCh) {
          level -= 1
          if (level === 0) {
            close = j
            break
          }
        }
      }
      if (close !== -1) {
        const rawInner = expr.slice(i + 1, close).trim()
        const prevWordMatch = out.match(/\\([a-zA-Z]+)\s*$/)
        const prevCmd = prevWordMatch ? prevWordMatch[1] : ''

        // 1. 在分式深度 0（外层尚无大分数线）下：
        //    - 函数参数如 \ln(r_外/r_内) -> \ln\frac{r_外}{r_内}
        //    - 独立分式因子如 (1/\lambda) -> \frac{1}{\lambda}
        if (depth === 0 && openCh === '(') {
          const innerSlashes = findTopLevelSlashes(rawInner)
          const innerAdditive = splitTopLevelByOperators(rawInner, ['+', '-'], true)
          if (innerAdditive.length === 1 && innerSlashes.length === 1) {
            const innerConv = convertAdditiveFractions(rawInner, 0)
            if (prevCmd === 'ln' || prevCmd === 'lg' || prevCmd === 'log') {
              out = out.replace(/\s*$/, '') + innerConv
              i = close + 1
              continue
            }
            if (prevCmd !== 'sum' && !/[A-Za-z0-9]$/.test(out.trim())) {
              out += innerConv
              i = close + 1
              continue
            }
          }
        }

        // 2. 在分式深度 1 的方括号复合体内部（如 \sum[ (1/\lambda_i) \ln(r_{i+1}/r_i) ]）：
        //    允许将内部显式括号分式因子 (1/\lambda_i) 转为紧凑 \frac，同时保留 ln(r_{i+1}/r_i) 避免三层叠分式
        const sep = prevCmd === 'sum' && !out.endsWith(' ') ? ' ' : ''
        if (openCh === '[' && depth <= 1) {
          const innerConv = convertBracketProduct(rawInner, depth)
          if (innerConv.includes('\\frac')) {
            out += `${sep}\\left[${innerConv}\\right]`
          } else {
            out += `${sep}[${innerConv}]`
          }
          i = close + 1
          continue
        }

        // 3. 普通圆括号/方括号：深度 0 时递归转换内部，深度 >= 1 时保持紧凑斜杠避免叠罗汉分式
        const innerConv = depth === 0 ? convertAdditiveFractions(rawInner, depth) : rawInner
        if (innerConv.includes('\\frac')) {
          out += openCh === '(' ? `${sep}\\left(${innerConv}\\right)` : `${sep}\\left[${innerConv}\\right]`
        } else {
          out += `${sep}${openCh}${innerConv}${closeCh}`
        }
        i = close + 1
        continue
      }
    }

    out += ch
    i += 1
  }

  return out
}

/** 处理方括号内复合乘积项（如 (1/\lambda_i) \ln(r_{i+1}/r_i)），将独立分式因子转紧凑 \frac */
function convertBracketProduct(expr: string, depth: number): string {
  let out = ''
  let i = 0
  while (i < expr.length) {
    if (expr[i] === '(') {
      let level = 0
      let close = -1
      for (let j = i; j < expr.length; j++) {
        if (expr[j] === '(') level += 1
        else if (expr[j] === ')') {
          level -= 1
          if (level === 0) {
            close = j
            break
          }
        }
      }
      if (close !== -1) {
        const rawInner = expr.slice(i + 1, close).trim()
        const prevWordMatch = out.match(/\\([a-zA-Z]+)\s*$/)
        const prevCmd = prevWordMatch ? prevWordMatch[1] : ''
        const innerSlashes = findTopLevelSlashes(rawInner)
        const innerAdd = splitTopLevelByOperators(rawInner, ['+', '-'], true)

        if (innerAdd.length === 1 && innerSlashes.length === 1) {
          const num = rawInner.slice(0, innerSlashes[0]).trim()
          const den = rawInner.slice(innerSlashes[0] + 1).trim()
          if (num && den) {
            if (prevCmd === 'ln' || prevCmd === 'lg' || prevCmd === 'log') {
              out = out.replace(/\s*$/, '') + `\\frac{${num}}{${den}}`
            } else {
              out += `\\frac{${num}}{${den}}`
            }
            i = close + 1
            continue
          }
        }
        out += `(${rawInner})`
        i = close + 1
        continue
      }
    }
    out += expr[i]
    i += 1
  }
  return depth <= 1 ? out : expr
}

/** 转换加减表达式中的顶层分式（优先拆分 + / -，防止把 a + b/c 错拼成 (a+b)/c） */
function convertAdditiveFractions(expr: string, depth: number): string {
  const additiveParts = splitTopLevelByOperators(expr, ['+', '-'], true)
  return additiveParts
    .map(part => {
      const term = part.text.trim()
      const converted = convertSingleTermFraction(term, depth)
      return part.opAfter ? `${converted} ${part.opAfter} ` : converted
    })
    .join('')
    .trim()
}

/** 转换单个乘除项中的顶层斜杠为 \frac{num}{den} */
function convertSingleTermFraction(term: string, depth: number): string {
  if (!term) return ''
  const slashes = findTopLevelSlashes(term)

  if (slashes.length === 1 && depth === 0) {
    let rawNum = term.slice(0, slashes[0]).trim()
    let rawDen = term.slice(slashes[0] + 1).trim()
    if (!rawNum || !rawDen) return term

    if (isWrappedByOuterParens(rawNum)) {
      rawNum = rawNum.slice(1, -1).trim()
    }
    if (isWrappedByOuterParens(rawDen)) {
      rawDen = rawDen.slice(1, -1).trim()
    }

    const num = convertNestedGroups(rawNum, depth + 1)
    const den = convertNestedGroups(rawDen, depth + 1)
    return `\\frac{${num}}{${den}}`
  }

  return convertNestedGroups(term, depth)
}

const TOP_RELATIONS = [
  '\\leqslant',
  '\\geqslant',
  '\\propto',
  '\\approx',
  '\\neq',
  '\\implies',
  '\\leftrightarrow',
  '\\iff',
  '\\sim',
  '\\to',
  '=',
  '<',
  '>',
]

/** 将整段规范化后的公式 token 流进行关系拆解与分式构造 */
function buildStructuredLatex(normalizedExpr: string): string {
  const relParts = splitTopLevelByOperators(normalizedExpr, TOP_RELATIONS, false)
  return relParts
    .map(part => {
      const side = convertAdditiveFractions(part.text.trim(), 0)
      return part.opAfter ? `${side} ${part.opAfter} ` : side
    })
    .join('')
    .replace(/\s{2,}/g, ' ')
    .trim()
}

/** 判断公式前方的文本是否处于尚未闭合的括号内部 */
function isInsideOpenParentheses(beforeText: string): boolean {
  // 仅检查当前句内（从最后一个换行开始）
  const lineStart = beforeText.lastIndexOf('\n')
  const recent = lineStart === -1 ? beforeText : beforeText.slice(lineStart + 1)
  let depth = 0
  for (const ch of recent) {
    if (ch === '（' || ch === '(') depth += 1
    else if ((ch === '）' || ch === ')') && depth > 0) depth -= 1
  }
  return depth > 0
}

/** 判断是否应将一条裸公式自动升格为独立换行居中的块级主方程（$$...$$） */
function shouldPromoteToDisplayBlock(
  latex: string,
  beforeText: string,
  afterText: string,
): boolean {
  // 1. 必须同时包含关系符与高复杂度结构（分式、求和、积分、极限、根号）
  const hasRelation = /(?:=|\\propto|\\approx|\\leqslant|\\geqslant|<|>)/.test(latex)
  const hasComplexStructure = /\\(?:frac|dfrac|sum|int|prod|lim|sqrt)\b/.test(latex)
  if (!hasRelation || !hasComplexStructure) return false

  // 2. 位于括号补充说明内部时保持行内，不打断括号结构
  if (isInsideOpenParentheses(beforeText)) return false

  // 3. 紧跟中文逗号、顿号或连词续接从句时保持行内，避免断句生硬
  const trimmedAfter = afterText.trimStart()
  if (/^[，,、与和及的或]/.test(trimmedAfter)) return false

  return true
}

/** 行内含分式的公式将顶层 \frac 升级为 \dfrac，提升小字号下的清晰度 */
function upgradeInlineFractionsToDfrac(latex: string): string {
  return latex.replace(/\\frac\{/g, '\\dfrac{')
}

/** 使用 KaTeX 严格模式校验生成的 LaTeX 是否 100% 合法无错 */
function validateLatexWithKatex(tex: string, displayMode: boolean): boolean {
  if (!tex.trim()) return false
  try {
    katex.renderToString(tex, {
      displayMode,
      output: 'html',
      throwOnError: true,
      strict: false,
      trust: true,
    })
    return true
  } catch {
    return false
  }
}

/** 将单条裸数学片段转化为经过 KaTeX 严格校验的 LaTeX 文本 */
function convertBareSpan(
  rawSpan: string,
  beforeText: string,
  afterText: string,
): { latex: string; display: boolean } | null {
  const { expr, unitSlots } = normalizeMathTokens(rawSpan)
  let latex = buildStructuredLatex(expr)

  // 还原受保护的物理单位
  latex = latex.replace(/\s*\uE010(\d+)\uE011/g, (_m, idxStr: string) => unitSlots[Number(idxStr)] ?? '')
  latex = latex.replace(/\s{2,}/g, ' ').trim()

  if (!latex) return null

  const display = shouldPromoteToDisplayBlock(latex, beforeText, afterText)
  const finalLatex = display ? latex : upgradeInlineFractionsToDfrac(latex)

  if (!validateLatexWithKatex(finalLatex, display)) {
    return null
  }
  return { latex: finalLatex, display }
}

/**
 * 将文本中的裸写工程/数学公式无损规范化为标准 LaTeX（$...$ 与居中块级 $$...$$）
 */
export function normalizeBareFormulasToLatex(rawText: string): BareFormulaNormalizeResult {
  if (!rawText || typeof rawText !== 'string') {
    return { text: rawText || '', changed: false, convertedCount: 0, blockCount: 0 }
  }

  const { text: protectedText, slots } = protectExistingSegments(rawText)
  const candidates = scanCandidateMathSpans(protectedText)
  if (candidates.length === 0) {
    return { text: rawText, changed: false, convertedCount: 0, blockCount: 0 }
  }

  // 第一轮：判定哪些片段具备强数学信号
  const strongFlags = candidates.map(item => isStrongMathSpan(item.raw))
  const nodeHasStrongMath = strongFlags.some(Boolean)
  if (!nodeHasStrongMath) {
    return { text: rawText, changed: false, convertedCount: 0, blockCount: 0 }
  }

  // 第二轮：在含强公式的节点内，顺带识别独立物理量字母（如 Q、q）与独立函数名（如 ln）
  const activeFlags = candidates.map((item, idx) => {
    if (strongFlags[idx]) return true
    const before = protectedText.slice(0, item.start)
    const after = protectedText.slice(item.end)
    return isContextMathAtom(item.raw, before, after)
  })

  // 自左向右组装结果，并在主方程升格为块级 $$...$$ 时自动收敛后方紧邻的孤立分号/句号
  let result = ''
  let cursor = 0
  let convertedCount = 0
  let blockCount = 0

  for (let idx = 0; idx < candidates.length; idx++) {
    if (!activeFlags[idx]) continue
    const span = candidates[idx]
    if (span.start < cursor) continue

    const beforeText = protectedText.slice(0, span.start)
    const afterText = protectedText.slice(span.end)
    const converted = convertBareSpan(span.raw, beforeText, afterText)
    if (!converted) continue

    let prefix = protectedText.slice(cursor, span.start)
    let nextCursor = span.end

    if (converted.display) {
      // 块级公式前清理多余行尾空格，避免出现奇怪空隙
      prefix = prefix.replace(/[ \t]+$/, '')
      const needLeadingNewline = prefix.length > 0 && !prefix.endsWith('\n') && (result.length > 0 || prefix.length > 0)

      // 吸收块级公式后紧邻的孤立分隔标点（；/。/;），防止下一行以裸标点开头
      let restAfter = protectedText.slice(nextCursor)
      const orphanPunctMatch = restAfter.match(/^[ \t]*[；。;][ \t]*/)
      if (orphanPunctMatch) {
        const remainder = restAfter.slice(orphanPunctMatch[0].length)
        // 若后方还有实质内容则收敛该孤立标点为自然换行；若已是行尾也无需保留孤立句号
        if (remainder.trim().length > 0 || orphanPunctMatch[0].includes('；') || orphanPunctMatch[0].includes(';')) {
          nextCursor += orphanPunctMatch[0].length
          restAfter = protectedText.slice(nextCursor)
        }
      } else {
        const leadingSpace = restAfter.match(/^[ \t]+/)
        if (leadingSpace) {
          nextCursor += leadingSpace[0].length
          restAfter = protectedText.slice(nextCursor)
        }
      }

      const needTrailingNewline = restAfter.length > 0 && !restAfter.startsWith('\n')
      result += prefix
      result += `${needLeadingNewline ? '\n' : ''}$$${converted.latex}$$${needTrailingNewline ? '\n' : ''}`
      blockCount += 1
    } else {
      result += prefix
      result += `$${converted.latex}$`
    }

    convertedCount += 1
    cursor = nextCursor
  }

  if (convertedCount === 0) {
    return { text: rawText, changed: false, convertedCount: 0, blockCount: 0 }
  }

  result += protectedText.slice(cursor)
  const restored = restoreProtectedSegments(result, slots).replace(/\n{3,}/g, '\n\n')

  return {
    text: restored,
    changed: restored !== rawText,
    convertedCount,
    blockCount,
  }
}

/** 快速检测一段文本是否包含可自动规范化的裸工程/数学公式 */
export function hasBareFormulaSyntax(rawText: string): boolean {
  return normalizeBareFormulasToLatex(rawText).changed
}
