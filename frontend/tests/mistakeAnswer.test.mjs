import test from 'node:test'
import assert from 'node:assert/strict'
import {
  resolveMistakeAnswerPreview,
  isMistakeOptionCorrect,
} from '../src/utils/mistakeAnswer.ts'

function baseMistake(overrides = {}) {
  return {
    id: 1,
    question: null,
    subject: { id: 1, name: '考研数学2' },
    source: null,
    source_category: '考研数学660',
    custom_content: '测试题干',
    custom_image: null,
    custom_answer: '',
    error_reason_type: 'CONCEPT',
    error_reason_type_display: '概念模糊',
    mastery_level: 0,
    mastery_level_display: '0星',
    error_count: 1,
    review_count: 0,
    is_due_review: true,
    is_starred: false,
    is_resolved: false,
    knowledge_points: [],
    created_at: '2026-11-18 10:00',
    ...overrides,
  }
}

test('1. 无任何答案数据时 hasAnswer 为 false', () => {
  const res = resolveMistakeAnswerPreview(baseMistake())
  assert.equal(res.hasAnswer, false)
  assert.equal(res.answer, '')
  assert.equal(res.analysis, '')
  assert.equal(res.trapAnalysis, '')
  assert.equal(res.answerImage, null)
})

test('2. 仅自定义短答案', () => {
  const res = resolveMistakeAnswerPreview(baseMistake({ custom_answer: '$\\frac{1}{2}$' }))
  assert.equal(res.hasAnswer, true)
  assert.equal(res.answer, '$\\frac{1}{2}$')
  assert.equal(res.answerLabel, '标准参考答案:')
  assert.equal(res.isCombinedCustomAnswer, false)
  assert.equal(res.analysis, '')
})

test('3. 仅自定义合并型答案解析（含 Markdown 标题）', () => {
  const full = '选 B\n\n### 💡 解题突破口与思路分析\n利用等价无穷小替换。'
  const res = resolveMistakeAnswerPreview(baseMistake({ custom_answer: full }))
  assert.equal(res.hasAnswer, true)
  assert.equal(res.answer, full)
  assert.equal(res.answerLabel, '参考答案与解析:')
  assert.equal(res.isCombinedCustomAnswer, true)
  assert.equal(res.analysis, '')
})

test('4. 仅关联真题（含标准答案、解析、陷阱与配图）', () => {
  const res = resolveMistakeAnswerPreview(
    baseMistake({
      question: {
        id: 10,
        question_type: 'SINGLE_CHOICE',
        question_type_display: '单选题',
        score: 5,
        difficulty: 3,
        content: '求极限',
        answer: 'C',
        analysis: '洛必达法则求解。',
        trap_analysis: '注意 0/0 型验证。',
        answer_image: '/media/questions/answers/q10.png',
      },
    })
  )
  assert.equal(res.hasAnswer, true)
  assert.equal(res.answer, 'C')
  assert.equal(res.answerLabel, '标准参考答案:')
  assert.equal(res.analysis, '洛必达法则求解。')
  assert.equal(res.trapAnalysis, '注意 0/0 型验证。')
  assert.equal(res.answerImage, '/media/questions/answers/q10.png')
})

test('5. 双重入库且 custom_answer 与 question.answer 完全相同：去重不重复展示', () => {
  const res = resolveMistakeAnswerPreview(
    baseMistake({
      custom_answer: 'B',
      question: {
        id: 11,
        question_type: 'SINGLE_CHOICE',
        question_type_display: '单选题',
        score: 5,
        difficulty: 3,
        content: '题干',
        answer: 'B',
        analysis: '标准推导步骤。',
        trap_analysis: '符号陷阱。',
      },
    })
  )
  assert.equal(res.hasAnswer, true)
  assert.equal(res.answer, 'B')
  assert.equal(res.analysis, '标准推导步骤。')
  assert.equal(res.trapAnalysis, '符号陷阱。')
})

test('6. 双重入库且 custom_answer 以 question.answer 为前缀（intake_service 拼接格式）：剥离前缀且陷阱不重复', () => {
  const res = resolveMistakeAnswerPreview(
    baseMistake({
      custom_answer: 'D\n\n### 💡 解题突破口与思路分析\n分部积分。\n\n### ⚠️ 易错陷阱与避坑警示\n别漏掉常数项 C。',
      question: {
        id: 12,
        question_type: 'SINGLE_CHOICE',
        question_type_display: '单选题',
        score: 5,
        difficulty: 4,
        content: '题干',
        answer: 'D',
        analysis: '分部积分。',
        trap_analysis: '别漏掉常数项 C。',
      },
    })
  )
  assert.equal(res.hasAnswer, true)
  assert.equal(res.answer, 'D')
  assert.ok(!res.analysis.startsWith('D'))
  assert.ok(res.analysis.includes('分部积分'))
  assert.equal(res.trapAnalysis, '')
})

test('7. 双重入库且用户改写了自定义解析：保留标准答案与自定义解析，补充未包含的陷阱', () => {
  const res = resolveMistakeAnswerPreview(
    baseMistake({
      custom_answer: '我自己的泰勒展开速解法：$e^x = 1 + x + \\frac{x^2}{2}$',
      question: {
        id: 13,
        question_type: 'CALCULATION',
        question_type_display: '计算题',
        score: 10,
        difficulty: 4,
        content: '题干',
        answer: '$\\frac{1}{2}$',
        analysis: '原解析',
        trap_analysis: '阶数需展开到二阶。',
      },
    })
  )
  assert.equal(res.answer, '$\\frac{1}{2}$')
  assert.equal(res.analysis, '我自己的泰勒展开速解法：$e^x = 1 + x + \\frac{x^2}{2}$')
  assert.equal(res.trapAnalysis, '阶数需展开到二阶。')
})

test('8. 仅有答案配图时 hasAnswer 仍为 true', () => {
  const res = resolveMistakeAnswerPreview(
    baseMistake({
      question: {
        id: 14,
        question_type: 'CALCULATION',
        question_type_display: '计算题',
        score: 10,
        difficulty: 3,
        content: '题干',
        answer: '',
        analysis: '',
        answer_image: '/media/answers/14.png',
      },
    })
  )
  assert.equal(res.hasAnswer, true)
  assert.equal(res.answer, '')
  assert.equal(res.answerImage, '/media/answers/14.png')
})

test('9. 选择题选项高亮：收起时不剧透，展开时正确高亮单选/多选/前缀格式', () => {
  const single = baseMistake({
    question: { id: 20, question_type: 'SINGLE_CHOICE', question_type_display: '单选', score: 5, difficulty: 2, content: 'c', answer: 'B' },
  })
  assert.equal(isMistakeOptionCorrect(single, 'B', false), false)
  assert.equal(isMistakeOptionCorrect(single, 'B', true), true)
  assert.equal(isMistakeOptionCorrect(single, 'A', true), false)

  const multi = baseMistake({
    question: { id: 21, question_type: 'MULTI_CHOICE', question_type_display: '多选', score: 2, difficulty: 3, content: 'c', answer: 'A、C、D' },
  })
  assert.equal(isMistakeOptionCorrect(multi, 'A', true), true)
  assert.equal(isMistakeOptionCorrect(multi, 'B', true), false)
  assert.equal(isMistakeOptionCorrect(multi, 'C', true), true)
  assert.equal(isMistakeOptionCorrect(multi, 'D', true), true)

  const prefixed = baseMistake({
    custom_answer: '**参考答案：BC**\n\n### 解析\n由矩阵 $A+B=D$ 可知...',
  })
  assert.equal(isMistakeOptionCorrect(prefixed, 'B', true), true)
  assert.equal(isMistakeOptionCorrect(prefixed, 'C', true), true)
  assert.equal(isMistakeOptionCorrect(prefixed, 'A', true), false)
  assert.equal(isMistakeOptionCorrect(prefixed, 'D', true), false)
})

test('10. 选择题选项高亮防御：含公式字母的长解析绝不误高亮选项', () => {
  const formulaOnly = baseMistake({
    custom_answer: '由 $A + B = C$ 且 $D = E$ 推导可得结果',
    question: { id: 22, question_type: 'SINGLE_CHOICE', question_type_display: '单选', score: 5, difficulty: 3, content: 'c', answer: '' },
  })
  for (const k of ['A', 'B', 'C', 'D']) {
    assert.equal(isMistakeOptionCorrect(formulaOnly, k, true), false)
  }
})
