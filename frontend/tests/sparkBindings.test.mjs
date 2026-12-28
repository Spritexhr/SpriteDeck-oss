import test from 'node:test'
import assert from 'node:assert/strict'
import {
  countSparkBindings,
  formatQuestionPaperLabel,
  formatSparkBindingsSummary,
  getBindingDetailRoute,
  normalizeBindingIdList,
  toggleBindingItem,
} from '../src/utils/sparkBindings.ts'

test('normalizeBindingIdList deduplicates mixed numeric, crq, and string inputs', () => {
  assert.deepEqual(
    normalizeBindingIdList([12, '12', 'crq-5', 'crq-5', '', null, undefined, 'bad']),
    [12, 'crq-5'],
  )
  assert.deepEqual(normalizeBindingIdList('1, 2，3 crq-9'), [1, 2, 3, 'crq-9'])
  assert.deepEqual(normalizeBindingIdList(''), [])
})

test('toggleBindingItem adds absent item and removes existing item by string id', () => {
  const start = [{ id: 1, name: 'A' }, { id: 'crq-2', name: 'B' }]
  const added = toggleBindingItem(start, { id: 3, name: 'C' })
  assert.deepEqual(added.map(x => x.id), [1, 'crq-2', 3])

  const removed = toggleBindingItem(added, { id: 'crq-2', name: 'B' })
  assert.deepEqual(removed.map(x => x.id), [1, 3])
})

test('formatQuestionPaperLabel builds readable paper and question label', () => {
  assert.equal(
    formatQuestionPaperLabel({
      id: 10,
      paper_label: '政治真题 · 2024',
      question_number: '12',
    }),
    '政治真题 · 2024 · 第 12 题',
  )
  assert.equal(
    formatQuestionPaperLabel({
      id: 'crq-8',
      paper_label: '',
      question_number: '',
    }),
    '卡带题 #8',
  )
  assert.equal(
    formatQuestionPaperLabel({
      id: 7,
      paper_label: '',
      question_number: '5',
    }),
    '第 5 题',
  )
})

test('getBindingDetailRoute builds target routes and blocks uninstalled cartridge questions', () => {
  assert.equal(getBindingDetailRoute('kp', { id: 4 }), '/knowledge-tree?kp=4')
  assert.equal(getBindingDetailRoute('mistake', { id: 9 }), '/mistakes/9')
  assert.equal(getBindingDetailRoute('question', { id: 15, is_installed: true }), '/questions/15')
  assert.equal(getBindingDetailRoute('question', { id: 'crq-22', is_installed: true }), '/questions/crq-22')
  assert.equal(getBindingDetailRoute('question', { id: 'crq-22', is_installed: false }), null)
})

test('countSparkBindings and formatSparkBindingsSummary compute totals accurately', () => {
  const note = {
    knowledge_points: [{ id: 1, name: 'K1' }, { id: 2, name: 'K2' }],
    related_mistakes: [{ id: 10, preview: 'M1' }],
    related_questions: [{ id: 20, preview: 'Q1' }, { id: 'crq-21', preview: 'Q2' }],
  }
  assert.equal(countSparkBindings(note), 5)
  assert.equal(formatSparkBindingsSummary(note), '考点 2 · 错题 1 · 题目 2')
  assert.equal(countSparkBindings({}), 0)
  assert.equal(formatSparkBindingsSummary({}), '')
})
