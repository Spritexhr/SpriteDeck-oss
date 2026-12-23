import test from 'node:test'
import assert from 'node:assert/strict'
import {
  DEFAULT_POMODORO_SUBJECTS,
  normalizePomodoroSubjects,
  pickValidSubjectKey,
  resolveSubjectColorClass,
  subjectGridColsClass,
} from '../src/utils/pomodoroSubjects.ts'

test('normalizePomodoroSubjects falls back to defaults for empty or invalid payloads', () => {
  assert.deepEqual(normalizePomodoroSubjects(null), DEFAULT_POMODORO_SUBJECTS)
  assert.deepEqual(normalizePomodoroSubjects([]), DEFAULT_POMODORO_SUBJECTS)
  assert.deepEqual(normalizePomodoroSubjects([{ key: '', name: '无效' }]), DEFAULT_POMODORO_SUBJECTS)
  assert.deepEqual(
    DEFAULT_POMODORO_SUBJECTS.map(item => [item.key, item.short_label, item.color]),
    [
      ['english', '英语', 'purple'],
      ['politics', '政治', 'red'],
      ['major1', '专业课1', 'blue'],
      ['major2', '专业课2', 'orange'],
    ],
  )
})

test('normalizePomodoroSubjects trims, deduplicates, and derives short_label and color', () => {
  const result = normalizePomodoroSubjects([
    { key: 'CS408', name: '408计算机基础综合', short_label: '', color: 'indigo', order: 20 },
    { key: 'cs408', name: '重复项', short_label: '重复', color: 'red', order: 30 },
    { key: 'bio', name: '生物化学', short_label: '生化', color: 'unknown', order: 10 },
  ])
  assert.equal(result.length, 2)
  assert.deepEqual(result[0], {
    key: 'cs408',
    name: '408计算机基础综合',
    short_label: '408计',
    color: 'indigo',
    order: 20,
    linked_subject_id: null,
  })
  assert.equal(result[1].color, 'blue')
})

test('pickValidSubjectKey keeps existing valid key or falls back to first item', () => {
  const list = [
    { key: 'cs408', name: '408计算机基础综合', short_label: '408', color: 'indigo', order: 10 },
    { key: 'major1', name: '专业课1', short_label: '专业课1', color: 'blue', order: 20 },
  ]
  assert.equal(pickValidSubjectKey('MAJOR1', list), 'major1')
  assert.equal(pickValidSubjectKey('chem', list), 'cs408')
  assert.equal(pickValidSubjectKey(null, list), 'cs408')
  assert.equal(pickValidSubjectKey(null, []), 'english')
})

test('resolveSubjectColorClass handles explicit colors, legacy keys, gray, and custom keys', () => {
  assert.equal(resolveSubjectColorClass('cs408', 'green'), 'bg-apple-green')
  assert.equal(resolveSubjectColorClass('major1'), 'bg-apple-blue')
  assert.equal(resolveSubjectColorClass('major2'), 'bg-apple-orange')
  assert.equal(resolveSubjectColorClass('math'), 'bg-apple-blue')
  assert.equal(resolveSubjectColorClass('chem'), 'bg-apple-orange')
  assert.equal(resolveSubjectColorClass('deleted', 'gray'), 'bg-apple-gray-300')
  const customClass = resolveSubjectColorClass('custom-topic')
  assert.match(customClass, /^bg-apple-(blue|orange|purple|red|green|teal|indigo|pink)$/)
  assert.equal(resolveSubjectColorClass('custom-topic'), customClass)
})

test('subjectGridColsClass chooses balanced grid columns', () => {
  assert.equal(subjectGridColsClass(1), 'grid-cols-1')
  assert.equal(subjectGridColsClass(2), 'grid-cols-2')
  assert.equal(subjectGridColsClass(3), 'grid-cols-3')
  assert.equal(subjectGridColsClass(4), 'grid-cols-4')
  assert.equal(subjectGridColsClass(5), 'grid-cols-3')
  assert.equal(subjectGridColsClass(6), 'grid-cols-3')
  assert.equal(subjectGridColsClass(7), 'grid-cols-4')
})
