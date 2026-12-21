<template>
  <div class="formula-content leading-relaxed select-text" v-html="renderedHtml"></div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { marked } from 'marked'
import {
  isBareLatexExpression,
  normalizeEscapedNewlines,
  renderKatex as renderKatexCore,
} from '@/utils/latexEngine'
import { normalizeBareFormulasToLatex } from '@/utils/mindmapFormulaAuto'

const props = defineProps<{
  content?: string
  /** 是否对无定界符裸工程公式启用自动转 LaTeX（默认关闭，仅思维导图节点标题等显式开启） */
  autoNormalizeBareMath?: boolean
}>()

/**
 * 安全渲染单条 KaTeX 公式（复用统一 latexEngine，含 mhchem 化学式与考研宏表）
 */
function renderKatex(tex: string, display: boolean): string {
  return renderKatexCore(tex, { display, output: 'htmlAndMathml' })
}

/**
 * 核心渲染管线：
 *   Step 0  预处理：安全还原转义的字面量换行符（如 \n1. 或 \n$$），排除合法以 \n 开头的 LaTeX 关键字（\ne, \neq, \nabla 等）
 *   Step 1  提取并保护 $$...$$ 块级公式（跨行非贪婪，保留内部矩阵、对齐环境）
 *   Step 2  提取并保护 \[...\] 块级公式
 *   Step 3  提取并保护 \(...\) 行内公式
 *   Step 4  提取并保护 $...$ 行内公式（排除转义 \$ 与空公式，支持包含行内矩阵与多项式）
 *   Step 5  兜底提取未带定界符的独立 \begin{...}...\end{...} 块级公式环境（如裸写 cases、align 等）
 *   Step 6  通过 marked 解析 Markdown，占位符使用纯字母数字 KATEXMATHSLOT...TOKEN，杜绝 %（LaTeX 注释）与 Markdown 斜体干扰
 *   Step 7  精确还原所有占位符为已渲染的 KaTeX HTML，去除 display 公式的多余 <p> 嵌套
 */
const renderedHtml = computed((): string => {
  if (!props.content) return ''

  let raw = String(props.content)

  // ── Step 0：预处理字面量换行符与 LaTeX 答题占位符 ───────────────────────────
  raw = normalizeEscapedNewlines(raw)

  // 预处理选择题答题括号：如 (\quad), （\quad）, (\qquad), （\qquad） 等转为标准中文答题括号 （　　）
  // 1) 修复形如 $...= （\quad）$ 答题括号被错误包含在 $ 结尾内的情况，将其从公式中分离
  raw = raw.replace(/(=|\s)\s*([（(]\s*\\(?:quad|qquad)+\s*[）)])\s*\$/g, '$1$ （　　）')
  // 2) 统一转换所有括号包裹的未转义 \quad / \qquad 占位符为标准中文全角答题括号
  raw = raw.replace(/[（(]\s*\\(?:quad|qquad)+\s*[）)]/g, '（　　）')

  // ── Step 0.2：自动补齐未带 /media/ 前缀的真题示意图与媒体相对路径 ───────────
  raw = raw.replace(/!\[(.*?)\]\((?!\/|https?:)(questions|mistakes|sparks)\//g, '![$1](/media/$2/')

  // ── Step 0.5：检测无 $ 包裹的纯 LaTeX 公式，或在显式开启时转换导图裸工程公式 ──
  if (isBareLatexExpression(raw)) {
    raw = `$${raw.trim()}$`
  } else if (props.autoNormalizeBareMath) {
    raw = normalizeBareFormulasToLatex(raw).text
  }

  interface MathSlot {
    html: string
    display: boolean
  }
  const mathSlots: MathSlot[] = []

  function protect(tex: string, display: boolean): string {
    const html = renderKatex(tex, display)
    const idx = mathSlots.length
    mathSlots.push({ html, display })
    return `KATEXMATHSLOT${idx}TOKEN`
  }

  // ── Step 1：$$ ... $$ 块级公式（跨行，非贪婪）───────────────────────────
  raw = raw.replace(/\$\$([\s\S]*?)\$\$/g, (_, tex) => {
    return protect(tex.trim(), true)
  })

  // ── Step 2：\[ ... \] 块级公式 ──────────────────────────────────────────
  raw = raw.replace(/\\\[([\s\S]*?)\\\]/g, (_, tex) => {
    return protect(tex.trim(), true)
  })

  // ── Step 3：\( ... \) 行内公式 ──────────────────────────────────────────
  raw = raw.replace(/\\\(([\s\S]*?)\\\)/g, (_, tex) => {
    return protect(tex.trim(), false)
  })

  // ── Step 4：$ ... $ 行内公式 ──────────────────────────────────────────────
  // 匹配成对出现的 $...$，允许公式内部换行但限制在单段落内（不能跨空行 \n\n）
  raw = raw.replace(/(?<!\\)\$((?:\\\$|[^\$\n]|\n(?!\n))+?)(?<!\\)\$/g, (match, tex) => {
    const trimmed = tex.trim()
    if (!trimmed) return match
    return protect(trimmed, false)
  })

  // ── Step 4.5：兜底捕获未被 $ 包裹的裸露填空下划线（如 \underline{\hspace{2.5cm}}）─────
  raw = raw.replace(/\\underline\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}/g, (match) => {
    return protect(match, false)
  })

  // ── Step 5：兜底未带定界符的独立 \begin{...}...\end{...} ────────────────
  raw = raw.replace(/\\begin\{([a-zA-Z0-9*]+)\}([\s\S]*?)\\end\{\1\}/g, (_, env, body) => {
    const tex = `\\begin{${env}}${body}\\end{${env}}`
    return protect(tex, true)
  })

  // ── Step 6：Markdown 解析 ─────────────────────────────────────────────────
  let html = marked.parse(raw, { async: false, breaks: true }) as string

  // ── Step 7：还原所有占位符 ───────────────────────────────────────────────
  mathSlots.forEach(({ html: mathHtml, display }, i) => {
    const token = `KATEXMATHSLOT${i}TOKEN`
    if (display) {
      // 若 marked 将块级公式用 <p> 标签包裹，替换掉外层 <p> 避免多余外边距与内联破坏
      const pWrapped = new RegExp(`<p>\\s*${token}\\s*<\\/p>`, 'g')
      html = html.replace(pWrapped, `<div class="katex-display-wrapper my-2 overflow-x-auto">${mathHtml}</div>`)
    }
    const finalHtml = display
      ? `<div class="katex-display-wrapper my-2 overflow-x-auto">${mathHtml}</div>`
      : mathHtml
    html = html.replaceAll(token, finalHtml)
  })

  return html
})
</script>

<style>
/* ── 基础排版 ── */
.formula-content {
  word-break: break-word;
}
.formula-content p {
  margin-bottom: 0.5rem;
}
.formula-content p:last-child {
  margin-bottom: 0;
}
.formula-content ul {
  list-style-type: disc;
  padding-left: 1.25rem;
  margin: 0.5rem 0;
}
.formula-content ol {
  list-style-type: decimal;
  padding-left: 1.25rem;
  margin: 0.5rem 0;
}
.formula-content pre {
  background: #1e1e1e;
  color: #f8fafc;
  padding: 0.75rem 1rem;
  border-radius: 0.5rem;
  font-family: monospace;
  overflow-x: auto;
  margin: 0.5rem 0;
}
.formula-content code:not(pre code) {
  background: rgba(0, 0, 0, 0.06);
  color: #0f172a;
  padding: 0.15rem 0.35rem;
  border-radius: 0.25rem;
  font-family: monospace;
  font-size: 0.9em;
}

/* ── Markdown 表格排版 (适用于完形填空选项表等) ── */
.formula-content table {
  width: 100%;
  border-collapse: separate;
  border-spacing: 0;
  margin: 1.25rem 0;
  font-size: 0.925rem;
  border: 1px solid rgba(0, 0, 0, 0.08);
  border-radius: 0.75rem;
  overflow: hidden;
  background: #ffffff;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.02);
}
.formula-content th,
.formula-content td {
  padding: 0.65rem 0.85rem;
  border-bottom: 1px solid rgba(0, 0, 0, 0.05);
  border-right: 1px solid rgba(0, 0, 0, 0.04);
}
.formula-content th:last-child,
.formula-content td:last-child {
  border-right: none;
}
.formula-content tr:last-child td {
  border-bottom: none;
}
.formula-content th {
  background: rgba(0, 0, 0, 0.03);
  font-weight: 600;
  color: #334155;
  text-align: left;
}
.formula-content th:first-child,
.formula-content td:first-child {
  text-align: center;
  font-variant-numeric: tabular-nums;
}
.formula-content tr:hover td {
  background: rgba(0, 0, 0, 0.015);
}

/* ── KaTeX 公式排版微调 ── */
.formula-content .katex {
  font-size: 1.06em;
  line-height: 1.25;
  text-rendering: auto;
}

.formula-content .katex .frac-line {
  min-height: 0.04em;
}

.formula-content .katex-display {
  overflow-x: auto;
  overflow-y: hidden;
  padding: 4px 2px;
  margin: 0.55em 0 !important;
}

.formula-content .katex-display-wrapper {
  overflow-x: auto;
  max-width: 100%;
}

/* ── LaTeX 渲染失败降级样式 ── */
.formula-content .katex-error,
.formula-content .katex-error-pill {
  background: #fff1f2;
  color: #be123c;
  border: 1px solid #fecdd3;
  padding: 0.1rem 0.4rem;
  border-radius: 0.35rem;
  font-size: 0.85em;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}
</style>
