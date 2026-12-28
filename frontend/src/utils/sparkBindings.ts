export interface SparkBindingIdItem {
  id: number | string
}

export interface SparkQuestionLabelLike {
  id: number | string
  paper_label?: string
  question_number?: string
  is_readonly?: boolean
  is_installed?: boolean
}

export interface SparkBindingsSummaryLike {
  knowledge_points?: Array<{ id: number | string; name?: string }>
  related_mistakes?: Array<{ id: number | string }>
  related_questions?: Array<{ id: number | string }>
}

/** 规范化并去重绑定 ID 列表，兼容数字 ID、逗号/空格字符串以及 crq-<id> 卡带题标识。 */
export function normalizeBindingIdList(raw: unknown): Array<number | string> {
  const tokens: unknown[] = []
  if (Array.isArray(raw)) {
    tokens.push(...raw)
  } else if (typeof raw === 'string') {
    tokens.push(...raw.split(/[\s,，;；]+/).filter(Boolean))
  } else if (raw !== null && raw !== undefined && raw !== '') {
    tokens.push(raw)
  }

  const seen = new Set<string>()
  const result: Array<number | string> = []
  for (const item of tokens) {
    if (item === null || item === undefined) continue
    const str = String(item).trim()
    if (!str) continue
    let normalized: number | string | null = null
    if (/^\d+$/.test(str)) {
      normalized = Number(str)
    } else if (/^crq-\d+$/.test(str)) {
      normalized = str
    }
    if (normalized === null) continue
    const key = String(normalized)
    if (seen.has(key)) continue
    seen.add(key)
    result.push(normalized)
  }
  return result
}

/** 切换某个绑定项的选中状态（按字符串化 id 判断唯一性）。 */
export function toggleBindingItem<T extends SparkBindingIdItem>(list: T[], item: T): T[] {
  const targetKey = String(item.id)
  if (list.some(existing => String(existing.id) === targetKey)) {
    return list.filter(existing => String(existing.id) !== targetKey)
  }
  return [...list, item]
}

/** 格式化试卷题目卡片标题，如「政治真题 · 2024 · 第 12 题」。 */
export function formatQuestionPaperLabel(q: SparkQuestionLabelLike): string {
  const paper = (q.paper_label || '').trim()
  const qNum = (q.question_number || '').trim()
  const numPart = qNum ? `第 ${qNum} 题` : ''

  if (paper && numPart) return `${paper} · ${numPart}`
  if (paper) return paper
  if (numPart) return numPart

  const idStr = String(q.id)
  if (idStr.startsWith('crq-')) return `卡带题 #${idStr.slice(4)}`
  return `题目 #${idStr}`
}

/** 构建从笔记跳往考点 / 错题 / 题目的路由；卡带题目已卸载时返回 null 防死链。 */
export function getBindingDetailRoute(
  kind: 'kp' | 'mistake' | 'question',
  item: { id: number | string; is_installed?: boolean },
): string | null {
  if (kind === 'kp') {
    return `/knowledge-tree?kp=${encodeURIComponent(String(item.id))}`
  }
  if (kind === 'mistake') {
    return `/mistakes/${encodeURIComponent(String(item.id))}`
  }
  if (item.is_installed === false) {
    return null
  }
  return `/questions/${encodeURIComponent(String(item.id))}`
}

/** 计算笔记绑定的考点、错题、题目总数。 */
export function countSparkBindings(note?: SparkBindingsSummaryLike | null): number {
  if (!note) return 0
  return (
    (note.knowledge_points?.length || 0) +
    (note.related_mistakes?.length || 0) +
    (note.related_questions?.length || 0)
  )
}

/** 构建列表角标的悬停说明文案。 */
export function formatSparkBindingsSummary(note?: SparkBindingsSummaryLike | null): string {
  if (!note) return ''
  const parts: string[] = []
  const kpCount = note.knowledge_points?.length || 0
  const mCount = note.related_mistakes?.length || 0
  const qCount = note.related_questions?.length || 0
  if (kpCount > 0) parts.push(`考点 ${kpCount}`)
  if (mCount > 0) parts.push(`错题 ${mCount}`)
  if (qCount > 0) parts.push(`题目 ${qCount}`)
  return parts.join(' · ')
}
