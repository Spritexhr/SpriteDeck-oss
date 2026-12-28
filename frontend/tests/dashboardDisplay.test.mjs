import test from 'node:test'
import assert from 'node:assert/strict'
import {
  getCountdownStatusMeta,
  formatShortDate,
  formatExamDateRange,
  resolveDashboardPrimaryAction,
  extractSafeFormulaPreview,
  buildMistakeRowMeta,
  buildNoteRowMeta,
  formatFocusDuration,
} from '../src/utils/dashboardDisplay.ts'

test('getCountdownStatusMeta returns neutral non-exam-specific labels', () => {
  const cases = [
    ['upcoming', '备考预备期', 'draft'],
    ['in_progress', '备考进行中', 'mounted'],
    ['exam_day', '考试进行中', 'danger'],
    ['completed', '本轮已结束', 'unmounted'],
  ]
  for (const [status, expectedLabel, expectedTone] of cases) {
    const meta = getCountdownStatusMeta(status)
    assert.equal(meta.label, expectedLabel)
    assert.equal(meta.tone, expectedTone)
    assert.equal(/考研|初试/.test(meta.label), false)
  }
})

test('formatShortDate and formatExamDateRange handle full and missing dates', () => {
  assert.equal(formatShortDate('2026-12-19'), '12-19')
  assert.equal(formatShortDate('2026-09-14T00:00:00Z'), '09-14')
  assert.equal(formatShortDate(null), '--')
  assert.equal(formatExamDateRange('2026-12-19', '2026-12-20'), '12-19 至 12-20')
  assert.equal(formatExamDateRange('2026-12-19', '2026-12-19'), '12-19')
  assert.equal(formatExamDateRange(null, null), '--')
})

test('resolveDashboardPrimaryAction prioritizes pending mistakes over question bank', () => {
  assert.deepEqual(
    resolveDashboardPrimaryAction({ due_mistakes: 7, total_questions: 120 }),
    { label: '开始错题复盘', to: '/mistakes', count: 7 }
  )
  assert.deepEqual(
    resolveDashboardPrimaryAction({ due_mistakes: 0, total_questions: 120 }),
    { label: '进入试卷库', to: '/questions', count: 120 }
  )
  assert.deepEqual(resolveDashboardPrimaryAction(null), {
    label: '进入试卷库',
    to: '/questions',
    count: 0,
  })
})

test('extractSafeFormulaPreview preserves complete LaTeX delimiters', () => {
  const inlineText = '求极限 $f(x) = \\lim\\limits_{x \\to 0} \\frac{\\sin x - x}{x^3}$ 的值，并说明计算步骤与等价无穷小使用条件。'
  const inlinePreview = extractSafeFormulaPreview(inlineText, 24)
  assert.equal((inlinePreview.match(/\$/g) || []).length % 2, 0)
  assert.equal(inlinePreview.includes('$$'), false)
  assert.ok(inlinePreview.endsWith('...'))

  const displayText = '计算多重积分 $$\\iint\\limits_D (x^2 + y^2)\\,\\mathrm{d}x\\mathrm{d}y$$ 其中区域为圆盘边界。'
  const displayPreview = extractSafeFormulaPreview(displayText, 22)
  assert.equal((displayPreview.match(/\$\$/g) || []).length % 2, 0)

  const bracketText = '已知矩阵 \\[A = \\begin{pmatrix} 1 & 2 \\\\ 3 & 4 \\end{pmatrix}\\] 求特征值与特征向量以及正交相似对角化步骤。'
  const bracketPreview = extractSafeFormulaPreview(bracketText, 20)
  const opens = (bracketPreview.match(/\\\[/g) || []).length
  const closes = (bracketPreview.match(/\\\]/g) || []).length
  assert.equal(opens, closes)

  const withImage = '题干如下：\n![示意图](/media/questions/images/a.png)\n求参数范围'
  assert.equal(extractSafeFormulaPreview(withImage, 110), '题干如下： [图片]')
})

test('buildMistakeRowMeta exposes strictly 2-3 core metadata fields', () => {
  const meta = buildMistakeRowMeta({
    id: 42,
    question: { content: '求 $y=x^2$ 导数', subject: { id: 1, name: '高等数学' } },
    source: { id: 2, name: '练习册 A' },
    error_reason_type_display: '概念模糊',
    is_starred: true,
  })
  assert.equal(meta.preview, '求 $y=x^2$ 导数')
  assert.equal(meta.subjectLabel, '高等数学')
  assert.equal(meta.reasonLabel, '概念模糊')
  assert.equal(meta.isStarred, true)
  assert.equal(meta.to, '/mistakes/42')
  assert.deepEqual(Object.keys(meta).sort(), ['isStarred', 'preview', 'reasonLabel', 'subjectLabel', 'to'])
})

test('buildNoteRowMeta formats note link and compact metadata', () => {
  const meta = buildNoteRowMeta({
    id: 9,
    title: '多元微分 $f_x(x,y)$ 汇总',
    subject: { id: 1, name: '高等数学' },
    note_type_display: '📖 专题文章',
    created_at: '2026-12-20T08:30:00Z',
  })
  assert.equal(meta.title, '多元微分 $f_x(x,y)$ 汇总')
  assert.equal(meta.subjectLabel, '高等数学')
  assert.equal(meta.typeLabel, '专题文章')
  assert.equal(meta.shortDate, '12-20')
  assert.equal(meta.to, '/sparks?spark_id=9')
})

test('formatFocusDuration formats minutes cleanly', () => {
  assert.equal(formatFocusDuration(0), '0 分钟')
  assert.equal(formatFocusDuration(-5), '0 分钟')
  assert.equal(formatFocusDuration(25), '25 分钟')
  assert.equal(formatFocusDuration(60), '1 小时')
  assert.equal(formatFocusDuration(135), '2 小时 15 分')
})
