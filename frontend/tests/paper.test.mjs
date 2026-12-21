import test from 'node:test'
import assert from 'node:assert/strict'
import {
  paperLabel,
  sequenceOptionLabel,
  compareSequence,
} from '../src/utils/paper.ts'

test('paperLabel 格式化年份卷、套卷与兜底年份', () => {
  assert.equal(paperLabel(null), '')
  assert.equal(paperLabel({}), '')
  assert.equal(
    paperLabel({ paper: { category_name: '全国统考真题', sequence: '2024' } }),
    '全国统考真题 2024年',
  )
  assert.equal(
    paperLabel({ paper: { category_name: '李林6套卷', sequence: '第二套' } }),
    '李林6套卷 第二套',
  )
  assert.equal(paperLabel({ year: 2019 }), '2019年')
})

test('sequenceOptionLabel 正确附加年份后缀', () => {
  assert.equal(sequenceOptionLabel('真题', '2025'), '2025 年')
  assert.equal(sequenceOptionLabel('模拟卷', '第一套'), '第一套')
})

test('compareSequence 正确排序模拟卷与倒序年份', () => {
  const mocks = ['第三套', '第一套', '第二套']
  mocks.sort(compareSequence)
  assert.deepEqual(mocks, ['第一套', '第二套', '第三套'])

  const years = ['2018', '2024', '2020']
  years.sort(compareSequence)
  assert.deepEqual(years, ['2024', '2020', '2018'])
})
