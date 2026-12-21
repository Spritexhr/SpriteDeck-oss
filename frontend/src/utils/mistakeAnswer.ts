import type { MistakeRecord } from '@/types'

/**
 * 错题快速预览答案的结构化视图模型
 */
export interface MistakeAnswerPreview {
  /** 是否存在任意可展示的答案、解析、陷阱或答案配图 */
  hasAnswer: boolean
  /** 顶部主答案文本 */
  answer: string
  /** 主答案区域标签文案 */
  answerLabel: string
  /** 主答案是否为包含多段解析/标题的合并文本（用于区分字重排版） */
  isCombinedCustomAnswer: boolean
  /** 拆分出的推导突破口与解析文本 */
  analysis: string
  /** 关联真题的命题陷阱与避坑警示文本 */
  trapAnalysis: string
  /** 关联真题的参考答案配图 URL */
  answerImage: string | null
}

/**
 * 从错题记录及其关联真题中汇总并去重答案与解析内容。
 *
 * 兼容 4 种数据形态：
 * 1. 仅自定义错题（仅有 custom_answer，可能由录入服务拼接了突破口与陷阱段落）
 * 2. 仅关联真题（仅有 question.answer / analysis / trap_analysis / answer_image）
 * 3. 双重入库错题（question 与 custom_answer 同时存在，自动去重避免答案重复显示）
 * 4. 尚无任何答案内容（hasAnswer = false）
 */
export function resolveMistakeAnswerPreview(item: MistakeRecord): MistakeAnswerPreview {
  const qAnswer = (item.question?.answer || '').trim()
  const qAnalysis = (item.question?.analysis || '').trim()
  const qTrap = (item.question?.trap_analysis || '').trim()
  const qAnswerImage = item.question?.answer_image || null
  const customAnswer = (item.custom_answer || '').trim()

  if (!qAnswer && !qAnalysis && !qTrap && !qAnswerImage && !customAnswer) {
    return {
      hasAnswer: false,
      answer: '',
      answerLabel: '标准参考答案:',
      isCombinedCustomAnswer: false,
      analysis: '',
      trapAnalysis: '',
      answerImage: null,
    }
  }

  let answer = ''
  let answerLabel = '标准参考答案:'
  let isCombinedCustomAnswer = false
  let analysis = ''

  if (qAnswer) {
    answer = qAnswer
    if (!customAnswer || customAnswer === qAnswer) {
      analysis = qAnalysis
    } else if (customAnswer.startsWith(qAnswer)) {
      const remainder = customAnswer.slice(qAnswer.length).trim()
      analysis = remainder || qAnalysis
    } else {
      // 用户在错题中单独改写或补充了自定义解析，保持与 MistakeDetailView 一致的优先级
      analysis = customAnswer
    }
  } else if (customAnswer) {
    answer = customAnswer
    isCombinedCustomAnswer = customAnswer.includes('###') || customAnswer.includes('\n')
    answerLabel = isCombinedCustomAnswer ? '参考答案与解析:' : '标准参考答案:'
    analysis = qAnalysis && !customAnswer.includes(qAnalysis) ? qAnalysis : ''
  } else {
    analysis = qAnalysis
  }

  const trapAnalysis =
    qTrap && !answer.includes(qTrap) && !analysis.includes(qTrap)
      ? qTrap
      : ''

  return {
    hasAnswer: true,
    answer,
    answerLabel,
    isCombinedCustomAnswer,
    analysis,
    trapAnalysis,
    answerImage: qAnswerImage,
  }
}

/**
 * 从答案文本中保守提取明确的选择题选项字母集合（A-H），
 * 避免长解析文本中的 LaTeX 公式字母（如 $A+B=C$）导致误高亮。
 */
function extractCorrectOptionLetters(rawAnswer: string, allowShortLeading: boolean): Set<string> {
  const letters = new Set<string>()
  const trimmed = rawAnswer.trim()
  if (!trimmed) return letters

  // 取首行并剥离常见 Markdown 加粗/行内代码修饰
  const firstLine = trimmed
    .split(/\r?\n/)[0]
    .replace(/[*_`]/g, '')
    .trim()

  if (!firstLine || firstLine.includes('$')) {
    return letters
  }

  // 1. 纯选项字母串，如 "B"、"BC"、"A、C"、"（D）"、"A, B, D."
  const pureMatch = firstLine.match(
    /^[（(\[\s]*([A-H](?:[\s,，、；;./]*[A-H])*)[）)\].。\s]*$/i
  )
  if (pureMatch) {
    for (const ch of pureMatch[1].toUpperCase().replace(/[^A-H]/g, '')) {
      letters.add(ch)
    }
    return letters
  }

  // 2. 带常见答案前缀的首行，如 "答案：B"、"【参考答案】AC"、"选 D"
  const prefixedMatch = firstLine.match(
    /^(?:【?(?:标准|参考|正确)?答案】?\s*[：:]\s*|【(?:标准|参考|正确)?答案】\s*|选\s*)([A-H](?:[\s,，、；;./]*[A-H])*)(?:[\s。.;；!！)）]|$)/i
  )
  if (prefixedMatch) {
    for (const ch of prefixedMatch[1].toUpperCase().replace(/[^A-H]/g, '')) {
      letters.add(ch)
    }
    return letters
  }

  // 3. 来自真题标准答案字段且为极短前缀写法，如 "B (解析略)"
  if (allowShortLeading && firstLine.length <= 16) {
    const leadingMatch = firstLine.match(/^([A-H](?:[\s,，、；;]*[A-H])*)(?=[\s（(【]|$)/i)
    if (leadingMatch) {
      for (const ch of leadingMatch[1].toUpperCase().replace(/[^A-H]/g, '')) {
        letters.add(ch)
      }
    }
  }

  return letters
}

/**
 * 判断关联选择题的某个选项是否为正确选项。
 * 仅在当前卡片已展开答案预览时返回 true，收起态一律返回 false 防止剧透。
 */
export function isMistakeOptionCorrect(
  item: MistakeRecord,
  key: string | number,
  expanded: boolean
): boolean {
  if (!expanded) return false
  const normalizedKey = String(key).trim().toUpperCase()
  if (normalizedKey.length !== 1 || !/[A-H]/.test(normalizedKey)) {
    return false
  }

  const qAnswer = (item.question?.answer || '').trim()
  if (qAnswer) {
    const qLetters = extractCorrectOptionLetters(qAnswer, true)
    if (qLetters.size > 0) {
      return qLetters.has(normalizedKey)
    }
  }

  const customAnswer = (item.custom_answer || '').trim()
  if (customAnswer) {
    const cLetters = extractCorrectOptionLetters(customAnswer, false)
    if (cLetters.size > 0) {
      return cLetters.has(normalizedKey)
    }
  }

  return false
}
