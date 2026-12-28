import test from 'node:test'
import assert from 'node:assert/strict'
import {
  extractChoiceAnswerLetters,
  isMultiChoiceQuestion,
  evaluateChoiceSelection,
  stripLeadingEmoji,
} from '../src/utils/choiceCheck.ts'

test('extractChoiceAnswerLetters parses single and multiple answers safely', () => {
  assert.deepEqual(extractChoiceAnswerLetters('B'), ['B'])
  assert.deepEqual(extractChoiceAnswerLetters('（D）'), ['D'])
  assert.deepEqual(extractChoiceAnswerLetters('答案：A、C'), ['A', 'C'])
  assert.deepEqual(extractChoiceAnswerLetters('【参考答案】BC'), ['B', 'C'])
  assert.deepEqual(extractChoiceAnswerLetters('B (略)'), ['B'])
  assert.deepEqual(extractChoiceAnswerLetters('', '选 D'), ['D'])
  assert.deepEqual(extractChoiceAnswerLetters('设 $A+B=C$ 则可得'), [])
  assert.deepEqual(extractChoiceAnswerLetters('当 x=0 时极值为 1'), [])
  assert.deepEqual(extractChoiceAnswerLetters(null, null), [])
})

test('isMultiChoiceQuestion detects MULTIPLE type or multiple answer letters', () => {
  assert.equal(isMultiChoiceQuestion('MULTIPLE', ['A']), true)
  assert.equal(isMultiChoiceQuestion('SINGLE', ['A', 'C']), true)
  assert.equal(isMultiChoiceQuestion('SINGLE', ['B']), false)
  assert.equal(isMultiChoiceQuestion('SINGLE', []), false)
})

test('evaluateChoiceSelection handles idle, ungraded, correct, and wrong states', () => {
  assert.equal(evaluateChoiceSelection([], ['A']).status, 'idle')
  assert.equal(evaluateChoiceSelection(['A'], []).status, 'ungraded')
  assert.equal(evaluateChoiceSelection(['b'], ['B']).status, 'correct')
  assert.equal(evaluateChoiceSelection(['A'], ['B']).status, 'wrong')
  assert.equal(evaluateChoiceSelection(['A'], ['A', 'C']).status, 'wrong')
  assert.equal(evaluateChoiceSelection(['C', 'A'], ['A', 'C']).status, 'correct')
})

test('stripLeadingEmoji removes leading pictographs and whitespace', () => {
  assert.equal(stripLeadingEmoji('📘 真题册'), '真题册')
  assert.equal(stripLeadingEmoji('  ⚠️ 易错陷阱'), '易错陷阱')
  assert.equal(stripLeadingEmoji('🔴 0星 - 完全未掌握 (需重做)'), '0星 - 完全未掌握 (需重做)')
  assert.equal(stripLeadingEmoji('🟢 3星 - 完全掌握'), '3星 - 完全掌握')
  assert.equal(stripLeadingEmoji('高等数学'), '高等数学')
  assert.equal(stripLeadingEmoji(null), '')
})
