import test from 'node:test'
import assert from 'node:assert/strict'
import { extractSparkExcerpt, formatSparkListDate } from '../src/utils/sparkExcerpt.ts'

test('extractSparkExcerpt strips markdown headings, tables, emphasis, links and code fences', () => {
  const raw = [
    '## 一、核心速查表',
    '> 读题先看关键词，**优先背熟** `三段式` 与 [原理映射](https://example.com)',
    '| 关键词 | 对应原理 |',
    '| --- | --- |',
    '| 因地制宜 | 矛盾特殊性 |',
    '```text',
    '模板要点',
    '```',
  ].join('\n')

  const excerpt = extractSparkExcerpt(raw, 200)
  assert.ok(!excerpt.includes('##'))
  assert.ok(!excerpt.includes('**'))
  assert.ok(!excerpt.includes('`'))
  assert.ok(!excerpt.includes('---'))
  assert.ok(!excerpt.includes('https://example.com'))
  assert.ok(!excerpt.includes('```'))
  assert.ok(excerpt.includes('一、核心速查表'))
  assert.ok(excerpt.includes('优先背熟'))
  assert.ok(excerpt.includes('原理映射'))
  assert.ok(excerpt.includes('因地制宜'))
})

test('extractSparkExcerpt normalizes block and inline LaTeX formulas', () => {
  const raw = '利用泰勒展开：$$f(x) = f(0) + f\'(0)x$$ 可得 $\\lim_{x \\to 0} \\frac{\\sin x}{x} = 1$。'
  const excerpt = extractSparkExcerpt(raw, 200)
  assert.ok(!excerpt.includes('$$'))
  assert.ok(!excerpt.includes('$'))
  assert.ok(excerpt.includes('[公式]'))
  assert.ok(excerpt.includes('\\lim_{x \\to 0}'))
})

test('extractSparkExcerpt removes decorative emojis from plain text excerpts', () => {
  const raw = '## 🎯 核心定位\n💡 遇到三阶矩阵先看零行直置'
  const excerpt = extractSparkExcerpt(raw, 200)
  assert.ok(!excerpt.includes('🎯'))
  assert.ok(!excerpt.includes('💡'))
  assert.ok(excerpt.includes('核心定位'))
  assert.ok(excerpt.includes('遇到三阶矩阵先看零行直置'))
})

test('extractSparkExcerpt handles empty values and truncates long text with ellipsis', () => {
  assert.equal(extractSparkExcerpt(null), '')
  assert.equal(extractSparkExcerpt('   \n  '), '')
  const longText = '微积分核心概念辨析'.repeat(20)
  const truncated = extractSparkExcerpt(longText, 20)
  assert.equal(truncated.length, 21)
  assert.ok(truncated.endsWith('…'))
})

test('formatSparkListDate returns MM-DD for ISO timestamps and degrades cleanly', () => {
  assert.equal(formatSparkListDate('2026-12-10 13:22'), '12-10')
  assert.equal(formatSparkListDate('2026-11-14T09:05:00Z'), '11-14')
  assert.equal(formatSparkListDate('11-13'), '11-13')
  assert.equal(formatSparkListDate(''), '')
  assert.equal(formatSparkListDate(null), '')
})
