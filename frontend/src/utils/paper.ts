/** 一张卷：科目之下的试卷类别和卷次。 */

export interface PaperRef {
  category_name: string
  sequence: string
}

const MOCK_SEQUENCE_ORDER = [
  '第一套',
  '第二套',
  '第三套',
  '第四套',
  '第五套',
  '第六套',
  '第七套',
  '第八套',
]

export function paperLabel(
  question?: { paper?: PaperRef | null; year?: number | null } | null,
): string {
  if (!question) return ''
  const paper = question.paper
  if (paper?.category_name && paper.sequence) {
    if (/^\d+$/.test(paper.sequence)) {
      return `${paper.category_name} ${paper.sequence}年`
    }
    return `${paper.category_name} ${paper.sequence}`
  }
  if (question.year) return `${question.year}年`
  return ''
}

export function sequenceOptionLabel(categoryName: string, sequence: string): string {
  if (/^\d+$/.test(sequence)) {
    return `${sequence} 年`
  }
  return sequence
}

export function compareSequence(left: string, right: string): number {
  const leftMock = MOCK_SEQUENCE_ORDER.indexOf(left)
  const rightMock = MOCK_SEQUENCE_ORDER.indexOf(right)
  if (leftMock >= 0 || rightMock >= 0) {
    return (leftMock < 0 ? 99 : leftMock) - (rightMock < 0 ? 99 : rightMock)
  }
  const leftNumber = Number(left)
  const rightNumber = Number(right)
  if (Number.isFinite(leftNumber) && Number.isFinite(rightNumber)) {
    return rightNumber - leftNumber
  }
  return left.localeCompare(right, 'zh')
}

export interface ShelfPaperInput {
  id: number
  subject_id: number
  category_name: string
  sequence: string
  question_count: number
}

export interface ShelfPaperItem extends ShelfPaperInput {
  display_sequence: string
}

export interface ShelfCategoryGroup {
  category_name: string
  subject_id: number
  subject_name: string
  papers: ShelfPaperItem[]
  total_questions: number
  sequence_range: string
  latest_sequence: string
  is_year_series: boolean
}

export interface ShelfPaperDecadeGroup {
  key: string
  label: string
  short_label: string
  papers: ShelfPaperItem[]
}

export interface ShelfSubjectSection {
  subject_id: number
  subject_name: string
  categories: ShelfCategoryGroup[]
  total_papers: number
  total_questions: number
}

function isFourDigitYear(sequence: string): boolean {
  return /^\d{4}$/.test(sequence)
}

function computeSequenceRange(papers: ShelfPaperItem[], isYearSeries: boolean): string {
  if (papers.length === 0) return ''
  if (papers.length === 1) return papers[0].display_sequence
  if (isYearSeries) {
    const newest = papers[0].sequence
    const oldest = papers[papers.length - 1].sequence
    return `${oldest} – ${newest} 年`
  }
  return `${papers[0].display_sequence} – ${papers[papers.length - 1].display_sequence}`
}

/** 将试卷元数据按学科与试卷类别分组，供「试卷架」两级钻取展示。 */
export function groupPapersForShelf(
  papers: ShelfPaperInput[],
  subjects: Array<{ id: number; name: string }>,
  selectedSubjectId?: string | number | null,
): ShelfSubjectSection[] {
  if (!Array.isArray(papers) || papers.length === 0) return []

  const filterRaw = selectedSubjectId === null || selectedSubjectId === undefined ? '' : String(selectedSubjectId).trim()
  const filterId = filterRaw ? Number(filterRaw) : null
  const subjectNameMap = new Map<number, string>()
  const subjectOrderMap = new Map<number, number>()
  subjects.forEach((s, idx) => {
    subjectNameMap.set(s.id, s.name)
    subjectOrderMap.set(s.id, idx)
  })

  const sectionMap = new Map<number, Map<string, ShelfPaperItem[]>>()
  for (const paper of papers) {
    if (filterId !== null && Number.isFinite(filterId) && paper.subject_id !== filterId) {
      continue
    }
    let catMap = sectionMap.get(paper.subject_id)
    if (!catMap) {
      catMap = new Map<string, ShelfPaperItem[]>()
      sectionMap.set(paper.subject_id, catMap)
    }
    let bucket = catMap.get(paper.category_name)
    if (!bucket) {
      bucket = []
      catMap.set(paper.category_name, bucket)
    }
    bucket.push({
      ...paper,
      display_sequence: sequenceOptionLabel(paper.category_name, paper.sequence),
    })
  }

  const sections: ShelfSubjectSection[] = []
  for (const [subjectId, catMap] of sectionMap.entries()) {
    const subjectName = subjectNameMap.get(subjectId) || `学科 #${subjectId}`
    const categories: ShelfCategoryGroup[] = []
    let totalPapers = 0
    let totalQuestions = 0

    for (const [categoryName, items] of catMap.entries()) {
      const sorted = items.slice().sort((a, b) => compareSequence(a.sequence, b.sequence))
      const catQuestions = sorted.reduce((sum, p) => sum + (Number(p.question_count) || 0), 0)
      const isYearSeries = sorted.length > 0 && sorted.every(p => isFourDigitYear(p.sequence))
      categories.push({
        category_name: categoryName,
        subject_id: subjectId,
        subject_name: subjectName,
        papers: sorted,
        total_questions: catQuestions,
        sequence_range: computeSequenceRange(sorted, isYearSeries),
        latest_sequence: sorted[0]?.display_sequence || '',
        is_year_series: isYearSeries,
      })
      totalPapers += sorted.length
      totalQuestions += catQuestions
    }

    if (categories.length === 0) continue
    sections.push({
      subject_id: subjectId,
      subject_name: subjectName,
      categories,
      total_papers: totalPapers,
      total_questions: totalQuestions,
    })
  }

  sections.sort((a, b) => {
    const orderA = subjectOrderMap.has(a.subject_id) ? subjectOrderMap.get(a.subject_id)! : Number.MAX_SAFE_INTEGER
    const orderB = subjectOrderMap.has(b.subject_id) ? subjectOrderMap.get(b.subject_id)! : Number.MAX_SAFE_INTEGER
    if (orderA !== orderB) return orderA - orderB
    return a.subject_id - b.subject_id
  })

  return sections
}

/** 在已分组的试卷架中定位目标合集；未指定学科时按合集名匹配首个。 */
export function findShelfCategory(
  sections: ShelfSubjectSection[],
  subjectId: string | number | null | undefined,
  categoryName: string,
): ShelfCategoryGroup | null {
  const trimmedName = (categoryName || '').trim()
  if (!trimmedName || !Array.isArray(sections) || sections.length === 0) return null

  const rawSubject = subjectId === null || subjectId === undefined ? '' : String(subjectId).trim()
  const parsedSubjectId = rawSubject ? Number(rawSubject) : null

  if (parsedSubjectId !== null && Number.isFinite(parsedSubjectId)) {
    const section = sections.find(s => s.subject_id === parsedSubjectId)
    if (!section) return null
    return section.categories.find(c => c.category_name === trimmedName) || null
  }

  for (const section of sections) {
    const matched = section.categories.find(c => c.category_name === trimmedName)
    if (matched) return matched
  }
  return null
}

/** 当合集卷次 ≥ 10 且 4 位年份跨 ≥ 2 个年代时按年代倒序分组；否则返回空数组以平铺展示。 */
export function groupCategoryPapersByDecade(papers: ShelfPaperItem[]): ShelfPaperDecadeGroup[] {
  if (!Array.isArray(papers) || papers.length < 10) return []

  const decadeMap = new Map<number, ShelfPaperItem[]>()
  const otherPapers: ShelfPaperItem[] = []

  for (const paper of papers) {
    if (isFourDigitYear(paper.sequence)) {
      const year = Number(paper.sequence)
      const decade = Math.floor(year / 10) * 10
      let bucket = decadeMap.get(decade)
      if (!bucket) {
        bucket = []
        decadeMap.set(decade, bucket)
      }
      bucket.push(paper)
    } else {
      otherPapers.push(paper)
    }
  }

  if (decadeMap.size < 2) return []

  const sortedDecades = Array.from(decadeMap.keys()).sort((a, b) => b - a)
  const groups: ShelfPaperDecadeGroup[] = sortedDecades.map((decade) => {
    const items = decadeMap.get(decade)!.slice().sort((a, b) => compareSequence(a.sequence, b.sequence))
    const years = items.map(p => Number(p.sequence))
    const minYear = Math.min(...years)
    const maxYear = Math.max(...years)
    return {
      key: `${decade}s`,
      label: minYear === maxYear ? `${maxYear} 年` : `${minYear} – ${maxYear} 年`,
      short_label: `${decade}s`,
      papers: items,
    }
  })

  if (otherPapers.length > 0) {
    groups.push({
      key: 'other',
      label: '其他卷次',
      short_label: '其他',
      papers: otherPapers,
    })
  }

  return groups
}
