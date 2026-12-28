/**
 * 选择题临时自测判定与展示辅助纯函数
 *
 * 所有状态仅驻留前端当前会话，不写回数据库。
 * 字母提取规则与 mistakeAnswer.ts 保持一致，严格排除含 $ 公式行以防误判。
 */

export type ChoiceCheckStatus = 'idle' | 'ungraded' | 'correct' | 'wrong'

export interface ChoiceEvaluation {
  status: ChoiceCheckStatus
  selectedSet: Set<string>
  correctSet: Set<string>
}

/**
 * 剥离后端展示文案中自带的前置 Emoji / 符号图标，避免缺字方框与视觉噪音
 */
export function stripLeadingEmoji(text?: string | null): string {
  if (!text) return ''
  return String(text)
    .replace(/^[\p{Extended_Pictographic}\p{Symbol}\uFE0F\u200D\s]+/gu, '')
    .trim()
}

function extractLettersFromAnswer(rawAnswer: string, allowShortLeading: boolean): string[] {
  const result: string[] = []
  const seen = new Set<string>()
  const pushLetter = (ch: string) => {
    const upper = ch.toUpperCase()
    if (/[A-H]/.test(upper) && !seen.has(upper)) {
      seen.add(upper)
      result.push(upper)
    }
  }

  const trimmed = rawAnswer.trim()
  if (!trimmed) return result

  const firstLine = trimmed
    .split(/\r?\n/)[0]
    .replace(/[*_`]/g, '')
    .trim()

  if (!firstLine || firstLine.includes('$')) {
    return result
  }

  // 1. 纯选项字母串，如 "B"、"BC"、"A、C"、"（D）"、"A, B, D."
  const pureMatch = firstLine.match(
    /^[（(\[\s]*([A-H](?:[\s,，、；;./]*[A-H])*)[）)\].。\s]*$/i
  )
  if (pureMatch) {
    for (const ch of pureMatch[1].toUpperCase().replace(/[^A-H]/g, '')) {
      pushLetter(ch)
    }
    return result
  }

  // 2. 带常见答案前缀的首行，如 "答案：B"、"【参考答案】AC"、"选 D"
  const prefixedMatch = firstLine.match(
    /^(?:【?(?:标准|参考|正确)?答案】?\s*[：:]\s*|【(?:标准|参考|正确)?答案】\s*|选\s*)([A-H](?:[\s,，、；;./]*[A-H])*)(?:[\s。.;；!！)）]|$)/i
  )
  if (prefixedMatch) {
    for (const ch of prefixedMatch[1].toUpperCase().replace(/[^A-H]/g, '')) {
      pushLetter(ch)
    }
    return result
  }

  // 3. 标准答案字段中的极短前缀写法，如 "B (解析略)"
  if (allowShortLeading && firstLine.length <= 16) {
    const leadingMatch = firstLine.match(/^([A-H](?:[\s,，、；;]*[A-H])*)(?=[\s（(【]|$)/i)
    if (leadingMatch) {
      for (const ch of leadingMatch[1].toUpperCase().replace(/[^A-H]/g, '')) {
        pushLetter(ch)
      }
    }
  }

  return result
}

/**
 * 保守从标准答案或自定义答案中提取有序去重的选项字母数组
 */
export function extractChoiceAnswerLetters(
  rawAnswer?: string | null,
  customAnswer?: string | null
): string[] {
  if (rawAnswer && rawAnswer.trim()) {
    const extracted = extractLettersFromAnswer(rawAnswer, true)
    if (extracted.length > 0) return extracted
  }
  if (customAnswer && customAnswer.trim()) {
    const extracted = extractLettersFromAnswer(customAnswer, false)
    if (extracted.length > 0) return extracted
  }
  return []
}

/**
 * 判断当前选择题是否为多选模式
 */
export function isMultiChoiceQuestion(
  questionType?: string | null,
  correctLetters?: string[]
): boolean {
  if (String(questionType || '').toUpperCase() === 'MULTIPLE') return true
  return (correctLetters?.length ?? 0) > 1
}

/**
 * 判定用户临时勾选结果与标准答案的一致性
 */
export function evaluateChoiceSelection(
  selectedKeys: string[],
  correctLetters: string[]
): ChoiceEvaluation {
  const selectedSet = new Set(
    selectedKeys.map(k => String(k).trim().toUpperCase()).filter(Boolean)
  )
  const correctSet = new Set(
    correctLetters.map(k => String(k).trim().toUpperCase()).filter(Boolean)
  )

  if (selectedSet.size === 0) {
    return { status: 'idle', selectedSet, correctSet }
  }

  if (correctSet.size === 0) {
    return { status: 'ungraded', selectedSet, correctSet }
  }

  if (selectedSet.size !== correctSet.size) {
    return { status: 'wrong', selectedSet, correctSet }
  }

  for (const key of selectedSet) {
    if (!correctSet.has(key)) {
      return { status: 'wrong', selectedSet, correctSet }
    }
  }

  return { status: 'correct', selectedSet, correctSet }
}
