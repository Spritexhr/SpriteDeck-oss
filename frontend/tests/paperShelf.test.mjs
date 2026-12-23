import test from 'node:test'
import assert from 'node:assert/strict'
import {
  groupPapersForShelf,
  findShelfCategory,
  groupCategoryPapersByDecade,
} from '../src/utils/paper.ts'

const subjects = [
  { id: 2, name: '考研数学2' },
  { id: 1, name: '考研英语1' },
  { id: 3, name: '考研政治' },
]

const papers = [
  { id: 1, subject_id: 1, category_name: '英语1真题', sequence: '2023', question_count: 10 },
  { id: 2, subject_id: 1, category_name: '英语1真题', sequence: '2025', question_count: 12 },
  { id: 3, subject_id: 2, category_name: '数学2真题', sequence: '2024', question_count: 22 },
  { id: 4, subject_id: 2, category_name: '数学2真题', sequence: '2025', question_count: 22 },
  { id: 5, subject_id: 3, category_name: '2027肖秀荣8套模拟卷', sequence: '第三套', question_count: 0 },
  { id: 6, subject_id: 3, category_name: '2027肖秀荣8套模拟卷', sequence: '第一套', question_count: 38 },
  { id: 7, subject_id: 3, category_name: '2027肖秀荣8套模拟卷', sequence: '第二套', question_count: 38 },
]

test('groupPapersForShelf handles empty inputs', () => {
  assert.deepEqual(groupPapersForShelf([], subjects), [])
  assert.deepEqual(groupPapersForShelf([], subjects, '2'), [])
})

test('groupPapersForShelf groups by subject order and sorts sequences correctly', () => {
  const sections = groupPapersForShelf(papers, subjects)
  assert.deepEqual(
    sections.map(s => s.subject_id),
    [2, 1, 3],
  )

  const math = sections[0]
  assert.equal(math.subject_name, '考研数学2')
  assert.equal(math.total_papers, 2)
  assert.equal(math.total_questions, 44)
  assert.deepEqual(
    math.categories[0].papers.map(p => [p.sequence, p.display_sequence]),
    [
      ['2025', '2025 年'],
      ['2024', '2024 年'],
    ],
  )

  const politics = sections[2]
  assert.equal(politics.total_papers, 3)
  assert.equal(politics.total_questions, 76)
  assert.deepEqual(
    politics.categories[0].papers.map(p => [p.sequence, p.display_sequence]),
    [
      ['第一套', '第一套'],
      ['第二套', '第二套'],
      ['第三套', '第三套'],
    ],
  )
})

test('groupPapersForShelf filters by selectedSubjectId as string or number', () => {
  const byStr = groupPapersForShelf(papers, subjects, '1')
  assert.equal(byStr.length, 1)
  assert.equal(byStr[0].subject_id, 1)
  assert.deepEqual(
    byStr[0].categories[0].papers.map(p => p.sequence),
    ['2025', '2023'],
  )

  const byNum = groupPapersForShelf(papers, subjects, 2)
  assert.equal(byNum.length, 1)
  assert.equal(byNum[0].subject_id, 2)

  assert.deepEqual(groupPapersForShelf(papers, subjects, 999), [])
})

test('groupPapersForShelf populates sequence_range, latest_sequence, and is_year_series', () => {
  const sections = groupPapersForShelf(papers, subjects)
  const mathCat = sections[0].categories[0]
  assert.equal(mathCat.is_year_series, true)
  assert.equal(mathCat.sequence_range, '2024 – 2025 年')
  assert.equal(mathCat.latest_sequence, '2025 年')

  const politicsCat = sections[2].categories[0]
  assert.equal(politicsCat.is_year_series, false)
  assert.equal(politicsCat.sequence_range, '第一套 – 第三套')
  assert.equal(politicsCat.latest_sequence, '第一套')

  const single = groupPapersForShelf(
    [{ id: 99, subject_id: 2, category_name: '单套卷', sequence: '2026', question_count: 22 }],
    subjects,
  )
  assert.equal(single[0].categories[0].sequence_range, '2026 年')
  assert.equal(single[0].categories[0].latest_sequence, '2026 年')
  assert.equal(single[0].categories[0].is_year_series, true)
})

test('findShelfCategory locates category by subject+name or falls back to name only', () => {
  const sections = groupPapersForShelf(papers, subjects)

  const exact = findShelfCategory(sections, '1', '英语1真题')
  assert.ok(exact)
  assert.equal(exact.subject_id, 1)
  assert.equal(exact.category_name, '英语1真题')

  const byNameOnly = findShelfCategory(sections, '', '2027肖秀荣8套模拟卷')
  assert.ok(byNameOnly)
  assert.equal(byNameOnly.subject_id, 3)

  assert.equal(findShelfCategory(sections, '2', '英语1真题'), null)
  assert.equal(findShelfCategory(sections, '1', '   '), null)
  assert.equal(findShelfCategory(sections, '1', '不存在的合集'), null)
})

test('groupCategoryPapersByDecade groups long multi-decade year series and keeps non-year items', () => {
  // 少于 10 套不分组
  const shortYearSeries = Array.from({ length: 6 }, (_, i) => ({
    id: i + 1,
    subject_id: 1,
    category_name: '短真题',
    sequence: String(2025 - i),
    question_count: 9,
    display_sequence: `${2025 - i} 年`,
  }))
  assert.deepEqual(groupCategoryPapersByDecade(shortYearSeries), [])

  // 即使 >= 10 套但仅单一年代也不分组
  const singleDecade = Array.from({ length: 10 }, (_, i) => ({
    id: i + 1,
    subject_id: 1,
    category_name: '2010s',
    sequence: String(2019 - i),
    question_count: 9,
    display_sequence: `${2019 - i} 年`,
  }))
  assert.deepEqual(groupCategoryPapersByDecade(singleDecade), [])

  // 跨 2000–2026 年并混入 1 套非年份卷次
  const fullSeries = Array.from({ length: 27 }, (_, i) => {
    const year = 2026 - i
    return {
      id: i + 1,
      subject_id: 1,
      category_name: '英语1真题',
      sequence: String(year),
      question_count: 9,
      display_sequence: `${year} 年`,
    }
  })
  fullSeries.push({
    id: 999,
    subject_id: 1,
    category_name: '英语1真题',
    sequence: '样卷',
    question_count: 5,
    display_sequence: '样卷',
  })

  const groups = groupCategoryPapersByDecade(fullSeries)
  assert.deepEqual(
    groups.map(g => ({ key: g.key, label: g.label, short_label: g.short_label, count: g.papers.length })),
    [
      { key: '2020s', label: '2020 – 2026 年', short_label: '2020s', count: 7 },
      { key: '2010s', label: '2010 – 2019 年', short_label: '2010s', count: 10 },
      { key: '2000s', label: '2000 – 2009 年', short_label: '2000s', count: 10 },
      { key: 'other', label: '其他卷次', short_label: '其他', count: 1 },
    ],
  )
})
