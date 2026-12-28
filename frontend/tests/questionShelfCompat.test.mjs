import test from 'node:test'
import assert from 'node:assert/strict'
import {
  groupPapersCompat,
  findShelfCategoryCompat,
} from '../src/utils/questionShelfCompat.ts'

test('groupPapersCompat handles numeric personal IDs and string cartridge IDs', () => {
  const subjects = [
    { id: 1, name: '高等数学', is_readonly: false },
    { id: 'crg-9', name: '卡带合集', is_readonly: true },
  ]
  const papers = [
    { id: 10, subject_id: 1, category_name: '历年真题', sequence: '2023', question_count: 22 },
    { id: 11, subject_id: 1, category_name: '历年真题', sequence: '2024', question_count: 22 },
    { id: 'crp-1', subject_id: 'crg-9', category_name: '精选套卷', sequence: '第1套', question_count: 15, is_readonly: true },
  ]

  const all = groupPapersCompat(papers, subjects, '')
  assert.equal(all.length, 2)
  assert.equal(all[0].subject_id, 1)
  assert.equal(all[0].categories[0].sequence_range, '2023 至 2024 年')
  assert.equal(all[0].categories[0].total_questions, 44)
  assert.equal(all[1].is_readonly, true)

  const filtered = groupPapersCompat(papers, subjects, 'crg-9')
  assert.equal(filtered.length, 1)
  assert.equal(filtered[0].subject_name, '卡带合集')

  const found = findShelfCategoryCompat(all, 1, '历年真题')
  assert.ok(found)
  assert.equal(found.papers.length, 2)
  assert.equal(findShelfCategoryCompat(all, 1, '不存在'), null)
})
