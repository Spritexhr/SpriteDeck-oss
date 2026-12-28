import test from 'node:test'
import assert from 'node:assert/strict'
import {
  formatCartridgeCompactStats,
  normalizeSubjectLabel,
  isSystemDraftPlaceholder,
  extractShareCode,
  sortCartridgeItems,
  resolveSubjectIconKind,
} from '../src/utils/cartridgeDisplay.ts'

test('formatCartridgeCompactStats hides zero-value metrics', () => {
  assert.equal(
    formatCartridgeCompactStats({ papers_count: 24, notes_count: 0, mindmaps_count: 0, questions_count: 541 }),
    '24 份试卷 · 541 题'
  )
  assert.equal(
    formatCartridgeCompactStats({ papers_count: 0, notes_count: 5, mindmaps_count: 2, questions_count: 0 }),
    '5 篇笔记 · 2 张导图'
  )
  assert.equal(formatCartridgeCompactStats({ papers_count: 0, notes_count: 0, mindmaps_count: 0, questions_count: 0 }), '')
  assert.equal(formatCartridgeCompactStats(null), '')
})

test('normalizeSubjectLabel unifies numeric subject names', () => {
  assert.equal(normalizeSubjectLabel('考研数学二', 'math2'), '考研数学2')
  assert.equal(normalizeSubjectLabel('考研英语一', 'english1'), '考研英语1')
  assert.equal(normalizeSubjectLabel('', 'math2'), '考研数学2')
  assert.equal(normalizeSubjectLabel('化工原理(浙工大803)', 'chem803'), '化工原理(浙工大803)')
})

test('isSystemDraftPlaceholder detects auto-generated migration copy', () => {
  assert.equal(
    isSystemDraftPlaceholder('由存量试卷类别「数学2真题」自动生成的初始卡带草稿（请在卡带工坊按需一键发版）'),
    true
  )
  assert.equal(isSystemDraftPlaceholder('精选历年高数计算压轴题'), false)
})

test('extractShareCode extracts share code from URL, sentence, or raw code', () => {
  assert.equal(extractShareCode('https://kb.example.com/cartridges/share/sd-8k2m-4p9x'), 'SD-8K2M-4P9X')
  assert.equal(extractShareCode('推荐口令 SD-ab12-cd34 拿去刷'), 'SD-AB12-CD34')
  assert.equal(extractShareCode('  sd-9999-xxxx  '), 'SD-9999-XXXX')
  assert.equal(extractShareCode('   '), '')
})

test('sortCartridgeItems sorts by questions, installs, title, and updated time', () => {
  const sample = [
    { title: '乙', stats: { questions_count: 100 }, install_count: 2, updated_at: '2026-12-01T00:00:00Z' },
    { title: '甲', stats: { questions_count: 500 }, install_count: 10, updated_at: '2026-12-03T00:00:00Z' },
    { title: '丙', stats: { questions_count: 300 }, install_count: 5, updated_at: '2026-12-02T00:00:00Z' },
  ]
  assert.deepEqual(sortCartridgeItems(sample, 'questions_desc').map(i => i.title), ['甲', '丙', '乙'])
  assert.deepEqual(sortCartridgeItems(sample, 'installs_desc').map(i => i.title), ['甲', '丙', '乙'])
  assert.deepEqual(sortCartridgeItems(sample, 'recent').map(i => i.title), ['甲', '丙', '乙'])
  assert.deepEqual(sortCartridgeItems(sample, 'title_asc').map(i => i.title), ['丙', '甲', '乙'])
})

test('resolveSubjectIconKind maps subjects to stable icon categories', () => {
  assert.equal(resolveSubjectIconKind('math2', '考研数学二'), 'math')
  assert.equal(resolveSubjectIconKind('chem803', '化工原理'), 'chem')
  assert.equal(resolveSubjectIconKind('english1', '考研英语一'), 'english')
  assert.equal(resolveSubjectIconKind('cs408', '408计算机综合'), 'cs')
  assert.equal(resolveSubjectIconKind('custom', '杂项'), 'default')
})
