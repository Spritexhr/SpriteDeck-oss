/**
 * 总览仪表盘（DashboardView）展示辅助纯函数
 *
 * 定位为通用个人应试备考题库工作台：所有文案保持学科与考试中性，
 * 不写死特定考试名称、里程碑口号或日期。
 */
import type {
  DashboardStats,
  ExamCountdownData,
  MistakeRecord,
  SubjectSpark,
} from '@/types'

export type CountdownStatusTone = 'draft' | 'mounted' | 'danger' | 'unmounted'

export interface CountdownStatusMeta {
  label: string
  tone: CountdownStatusTone
}

export interface DashboardPrimaryAction {
  label: string
  to: '/mistakes' | '/questions'
  count: number
}

export interface MistakeRowMeta {
  preview: string
  subjectLabel: string
  reasonLabel: string
  isStarred: boolean
  to: string
}

export interface NoteRowMeta {
  title: string
  subjectLabel: string
  typeLabel: string
  shortDate: string
  to: string
}

/**
 * 映射倒计时状态到中性应试文案与 v2 语义色调
 */
export function getCountdownStatusMeta(
  status?: ExamCountdownData['status'] | null
): CountdownStatusMeta {
  switch (status) {
    case 'upcoming':
      return { label: '备考预备期', tone: 'draft' }
    case 'in_progress':
      return { label: '备考进行中', tone: 'mounted' }
    case 'exam_day':
      return { label: '考试进行中', tone: 'danger' }
    case 'completed':
      return { label: '本轮已结束', tone: 'unmounted' }
    default:
      return { label: '备考进行中', tone: 'unmounted' }
  }
}

/**
 * 将 ISO 日期（YYYY-MM-DD）转为紧凑月日（MM-DD）
 */
export function formatShortDate(isoDate?: string | null): string {
  const cleaned = String(isoDate ?? '').trim()
  const match = cleaned.match(/^\d{4}-(\d{2}-\d{2})/)
  if (match && match[1]) return match[1]
  const shortMatch = cleaned.match(/^(\d{2}-\d{2})/)
  if (shortMatch && shortMatch[1]) return shortMatch[1]
  return '--'
}

/**
 * 格式化目标考试起止日期区间
 */
export function formatExamDateRange(
  start?: string | null,
  end?: string | null
): string {
  const startText = formatShortDate(start)
  const endText = formatShortDate(end)
  if (startText === '--' && endText === '--') return '--'
  if (endText === '--' || startText === endText) return startText
  if (startText === '--') return endText
  return `${startText} 至 ${endText}`
}

/**
 * 推导总览页唯一实心主按钮的目标路由与文案
 */
export function resolveDashboardPrimaryAction(
  stats?: DashboardStats | null
): DashboardPrimaryAction {
  const dueCount = Number(stats?.due_mistakes ?? 0)
  if (dueCount > 0) {
    return {
      label: '开始错题复盘',
      to: '/mistakes',
      count: dueCount,
    }
  }
  return {
    label: '进入试卷库',
    to: '/questions',
    count: Number(stats?.total_questions ?? 0),
  }
}

interface MathSpan {
  start: number
  end: number
}

/**
 * 扫描文本中的成对 LaTeX 定界符区间（$$...$$、\[...\]、\(...\)、$...$）
 */
function findMathSpans(text: string): MathSpan[] {
  const spans: MathSpan[] = []
  let i = 0
  const len = text.length

  while (i < len) {
    if (text[i] === '\\' && i + 1 < len) {
      const next = text[i + 1]
      if (next === '$') {
        i += 2
        continue
      }
      if (next === '[') {
        const closeIdx = text.indexOf('\\]', i + 2)
        if (closeIdx !== -1) {
          spans.push({ start: i, end: closeIdx + 2 })
          i = closeIdx + 2
          continue
        }
      }
      if (next === '(') {
        const closeIdx = text.indexOf('\\)', i + 2)
        if (closeIdx !== -1) {
          spans.push({ start: i, end: closeIdx + 2 })
          i = closeIdx + 2
          continue
        }
      }
    }

    if (text[i] === '$') {
      const isDisplay = i + 1 < len && text[i + 1] === '$'
      const delim = isDisplay ? '$$' : '$'
      let searchFrom = i + delim.length
      let closeIdx = -1

      while (searchFrom < len) {
        const found = text.indexOf(delim, searchFrom)
        if (found === -1) break
        // 统计连续反斜杠数量，排除转义的 \$
        let backslashes = 0
        for (let b = found - 1; b >= 0 && text[b] === '\\'; b--) {
          backslashes++
        }
        if (backslashes % 2 === 1) {
          searchFrom = found + 1
          continue
        }
        // 单 $ 定界符不匹配 $$ 的前半段
        if (!isDisplay && text[found + 1] === '$') {
          searchFrom = found + 2
          continue
        }
        closeIdx = found
        break
      }

      if (closeIdx !== -1) {
        const end = closeIdx + delim.length
        spans.push({ start: i, end })
        i = end
        continue
      }
    }

    i++
  }

  return spans
}

/**
 * 剥离后端展示文案中自带的前置 Emoji / 符号图标，避免界面缺字方框与视觉噪音
 */
function stripLeadingSymbols(text: string): string {
  return text
    .replace(/^[\p{Extended_Pictographic}\p{Symbol}\uFE0F\u200D\s]+/gu, '')
    .trim()
}

/**
 * 提取安全的两行以内摘要预览，保证不会从 LaTeX 公式定界符内部截断
 */
export function extractSafeFormulaPreview(
  raw?: string | null,
  maxLen = 110
): string {
  if (!raw) return ''

  let normalized = String(raw)
    .replace(/\r\n/g, '\n')
    // 还原常见的字面量换行转义（排除 \ne, \neq, \nabla 等 LaTeX 指令）
    .replace(/\\n(?![a-zA-Z])/g, '\n')
    // 摘要中将图片 Markdown 替换为简洁占位符，避免大图破坏单行高度
    .replace(/!\[[^\]]*\]\([^)]*\)/g, '[图片]')
    .replace(/\n{2,}/g, '\n')
    .trim()

  if (!normalized) return ''

  const nonEmptyLines = normalized
    .split('\n')
    .map(line => line.trim())
    .filter(Boolean)

  normalized = nonEmptyLines.slice(0, 2).join(' ')
  if (normalized.length <= maxLen) return normalized

  const spans = findMathSpans(normalized)
  let cutIndex = maxLen

  for (const span of spans) {
    if (cutIndex > span.start && cutIndex < span.end) {
      // 如果截断点落在公式内部：公式不太长时完整保留；过长时退回公式起点之前
      const extraAllowance = 60
      if (span.end <= maxLen + extraAllowance) {
        cutIndex = span.end
      } else if (span.start > 0) {
        cutIndex = span.start
      } else {
        // 整段以超长公式开头，完整保留该公式避免破坏 KaTeX 渲染
        cutIndex = span.end
      }
      break
    }
  }

  let head = normalized.slice(0, cutIndex).trimEnd()
  if (cutIndex >= normalized.length) return head
  // 去掉截断末尾紧贴的连续下划线空格，避免出现“_____...”观感碎裂
  head = head.replace(/[_\s]+$/g, '')
  return head ? `${head}...` : '...'
}

/**
 * 组装单行待复盘错题的核心展示信息（严格限制 2-3 个元信息）
 */
export function buildMistakeRowMeta(m: MistakeRecord): MistakeRowMeta {
  const rawContent =
    m.question?.content || m.custom_content || m.my_mistake_detail || '未填写题干'
  const preview = extractSafeFormulaPreview(rawContent, 110) || '未填写题干'
  const subjectLabel =
    m.subject?.name ||
    m.question?.subject?.name ||
    m.source?.name ||
    m.source_category ||
    '未分类'
  const reasonLabel = (m.error_reason_type_display || '').trim()

  return {
    preview,
    subjectLabel,
    reasonLabel,
    isStarred: Boolean(m.is_starred),
    to: `/mistakes/${m.id}`,
  }
}

/**
 * 组装单行近期笔记的核心展示信息（严格限制 3 个元信息）
 */
export function buildNoteRowMeta(n: SubjectSpark): NoteRowMeta {
  const title =
    n.title?.trim() || extractSafeFormulaPreview(n.content, 80) || '未命名笔记'
  const subjectLabel = n.subject?.name || '通用笔记'
  const typeLabel = stripLeadingSymbols(
    (n.note_type_display || n.spark_type_display || '').trim()
  )
  const shortDate = formatShortDate((n.created_at || '').slice(0, 10))

  return {
    title,
    subjectLabel,
    typeLabel,
    shortDate,
    to: `/sparks?spark_id=${n.id}`,
  }
}

/**
 * 格式化今日专注时长
 */
export function formatFocusDuration(minutes: number): string {
  const safe = Math.max(0, Math.round(Number(minutes) || 0))
  if (safe === 0) return '0 分钟'
  if (safe < 60) return `${safe} 分钟`
  const hours = Math.floor(safe / 60)
  const rest = safe % 60
  if (rest === 0) return `${hours} 小时`
  return `${hours} 小时 ${rest} 分`
}
