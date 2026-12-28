/**
 * 题库试卷架兼容分组工具函数
 *
 * 兼容个人数字 ID 与卡带快照字符串 ID（如 crg-xxx / crp-xxx），
 * 从 QuestionListView 抽离以降低单文件复杂度并便于单元测试。
 */
import type { QuestionSubjectMeta } from '@/stores/questions'
import { compareSequence, sequenceOptionLabel } from './paper.ts'

export interface CompatShelfPaperItem {
  id: number | string
  subject_id: number | string
  category_name: string
  sequence: string
  question_count: number
  display_sequence: string
  is_readonly?: boolean
}

export interface CompatShelfCategoryGroup {
  category_name: string
  subject_id: number | string
  subject_name: string
  papers: CompatShelfPaperItem[]
  total_questions: number
  sequence_range: string
  latest_sequence: string
  is_year_series: boolean
  is_readonly?: boolean
}

export interface CompatShelfSubjectSection {
  subject_id: number | string
  subject_name: string
  categories: CompatShelfCategoryGroup[]
  total_papers: number
  total_questions: number
  is_readonly?: boolean
}

export const ORDER_LABELS: Record<string, string> = {
  '-year': '版本年由新到旧',
  year_asc: '版本年由早到晚',
  difficulty_desc: '难度由高到低',
  difficulty_asc: '难度由低到高',
}

function isFourDigitYear(seq: string): boolean {
  return /^\d{4}$/.test(seq)
}

function computeSeqRange(papers: CompatShelfPaperItem[], isYearSeries: boolean): string {
  if (papers.length === 0) return ''
  if (papers.length === 1) return papers[0].display_sequence
  if (isYearSeries) {
    return `${papers[papers.length - 1].sequence} 至 ${papers[0].sequence} 年`
  }
  return `${papers[0].display_sequence} 至 ${papers[papers.length - 1].display_sequence}`
}

/**
 * 按学科与合集分组试卷，保留原始学科顺序并自动识别年份系列
 */
export function groupPapersCompat(
  papers: any[],
  subjects: QuestionSubjectMeta[],
  selectedSubjectId?: string | number | null
): CompatShelfSubjectSection[] {
  if (!Array.isArray(papers) || papers.length === 0) return []
  const filterKey =
    selectedSubjectId === null || selectedSubjectId === undefined
      ? ''
      : String(selectedSubjectId).trim()
  const subjectMetaMap = new Map<string, { meta: QuestionSubjectMeta; idx: number }>()
  subjects.forEach((s, idx) => {
    subjectMetaMap.set(String(s.id), { meta: s, idx })
  })

  const sectionMap = new Map<string, Map<string, CompatShelfPaperItem[]>>()
  for (const p of papers) {
    const subKey = String(p.subject_id)
    if (filterKey && subKey !== filterKey) continue
    let catMap = sectionMap.get(subKey)
    if (!catMap) {
      catMap = new Map()
      sectionMap.set(subKey, catMap)
    }
    let bucket = catMap.get(p.category_name)
    if (!bucket) {
      bucket = []
      catMap.set(p.category_name, bucket)
    }
    bucket.push({
      id: p.id,
      subject_id: p.subject_id,
      category_name: p.category_name,
      sequence: p.sequence,
      question_count: Number(p.question_count) || 0,
      display_sequence: sequenceOptionLabel(p.category_name, p.sequence),
      is_readonly: Boolean(p.is_readonly || String(p.subject_id).startsWith('crg-')),
    })
  }

  const sections: CompatShelfSubjectSection[] = []
  for (const [subKey, catMap] of sectionMap.entries()) {
    const entry = subjectMetaMap.get(subKey)
    const isReadonly = Boolean(entry?.meta.is_readonly || subKey.startsWith('crg-'))
    const subjectName = entry?.meta.name || `学科 #${subKey}`
    const categories: CompatShelfCategoryGroup[] = []
    let totalPapers = 0
    let totalQuestions = 0

    for (const [catName, items] of catMap.entries()) {
      const sorted = items.slice().sort((a, b) => compareSequence(a.sequence, b.sequence))
      const catQuestions = sorted.reduce((sum, item) => sum + item.question_count, 0)
      const isYearSeries =
        sorted.length > 0 && sorted.every(item => isFourDigitYear(item.sequence))
      categories.push({
        category_name: catName,
        subject_id: entry?.meta.id ?? subKey,
        subject_name: subjectName,
        papers: sorted,
        total_questions: catQuestions,
        sequence_range: computeSeqRange(sorted, isYearSeries),
        latest_sequence: sorted[0]?.display_sequence || '',
        is_year_series: isYearSeries,
        is_readonly: isReadonly,
      })
      totalPapers += sorted.length
      totalQuestions += catQuestions
    }
    if (categories.length === 0) continue
    sections.push({
      subject_id: entry?.meta.id ?? subKey,
      subject_name: subjectName,
      categories,
      total_papers: totalPapers,
      total_questions: totalQuestions,
      is_readonly: isReadonly,
    })
  }

  sections.sort((a, b) => {
    const orderA = subjectMetaMap.get(String(a.subject_id))?.idx ?? Number.MAX_SAFE_INTEGER
    const orderB = subjectMetaMap.get(String(b.subject_id))?.idx ?? Number.MAX_SAFE_INTEGER
    if (orderA !== orderB) return orderA - orderB
    return String(a.subject_id).localeCompare(String(b.subject_id))
  })
  return sections
}

/**
 * 在分组结果中查找指定学科与合集名对应的合集卡片数据
 */
export function findShelfCategoryCompat(
  sections: CompatShelfSubjectSection[],
  subjectId: string | number | null | undefined,
  categoryName: string
): CompatShelfCategoryGroup | null {
  const trimmed = (categoryName || '').trim()
  if (!trimmed || sections.length === 0) return null
  const subKey =
    subjectId === null || subjectId === undefined ? '' : String(subjectId).trim()
  if (subKey) {
    const sec = sections.find(s => String(s.subject_id) === subKey)
    if (!sec) return null
    return sec.categories.find(c => c.category_name === trimmed) || null
  }
  for (const sec of sections) {
    const matched = sec.categories.find(c => c.category_name === trimmed)
    if (matched) return matched
  }
  return null
}
