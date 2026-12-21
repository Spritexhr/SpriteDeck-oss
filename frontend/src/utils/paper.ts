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
