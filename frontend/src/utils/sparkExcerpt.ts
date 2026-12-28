/**
 * 学科笔记列表摘要与短日期纯函数工具。
 * 注意：严禁使用 `@/` 路径别名，以兼容 `npm test` 的 Node TS 加载器。
 */

/**
 * 将 Markdown / LaTeX 正文清洗为单行纯文本摘要，避免列表页出现裸语法杂讯。
 */
export function extractSparkExcerpt(content?: string | null, maxLength = 120): string {
  if (!content) return ''
  let text = String(content).replace(/\r\n/g, '\n')

  // 移除围栏代码标记行（保留代码内容但去掉 ```lang）
  text = text.replace(/```[^\n]*\n?/g, ' ')

  // 移除装饰性 emoji / 象形符号（避免列表摘要里出现杂讯或方框）
  text = text.replace(/\p{Extended_Pictographic}(?:\uFE0F|\u200D\p{Extended_Pictographic})*/gu, '')

  // 独立公式块简化为可读占位符
  text = text.replace(/\$\$[\s\S]*?\$\$/g, ' [公式] ')

  // 行内公式去掉 $ 定界符，保留简洁可读内容
  text = text.replace(/\$([^$\n]+?)\$/g, '$1')

  // Markdown 图片与链接：图片移除，链接保留文字
  text = text.replace(/!\[[^\]]*]\([^)]*\)/g, ' ')
  text = text.replace(/\[([^\]]+)]\([^)]*\)/g, '$1')

  // 逐行剥离标题、引用、无序列表前缀与表格分隔行
  const cleanedLines = text
    .split('\n')
    .map(rawLine => {
      const line = rawLine.trim()
      if (!line) return ''
      // 跳过纯表格分隔行（例如 |---|---|）
      if (/^\|?[\s:-]+(?:\|[\s:-]+)+\|?$/.test(line)) return ''
      return line
        .replace(/^#{1,6}\s+/, '')
        .replace(/^>\s*/, '')
        .replace(/^[-*+]\s+/, '')
        .replace(/^\d+\.\s+/, '')
        .replace(/\|/g, ' ')
    })
    .filter(Boolean)

  text = cleanedLines.join(' ')

  // 去掉粗体、斜体、删除线、行内代码标记
  text = text
    .replace(/(\*\*|__)(.*?)\1/g, '$2')
    .replace(/~~(.*?)~~/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/(^|\s)[*_]([^*_\s][^*_]*)[*_](?=\s|$)/g, '$1$2')

  // 摺叠空白字符并清除残留的空冒号前导空格
  text = text.replace(/\s+/g, ' ').replace(/^\s*[:：]\s*/, '').trim()

  if (!text) return ''
  if (maxLength > 0 && text.length > maxLength) {
    return `${text.slice(0, maxLength).trimEnd()}…`
  }
  return text
}

/**
 * 提取短日期用于列表行右侧等宽显示（优先 MM-DD，异常时返回原日期片段）。
 */
export function formatSparkListDate(dateStr?: string | null): string {
  if (!dateStr) return ''
  const datePart = String(dateStr).trim().split(/[\sT]/)[0] || ''
  const parts = datePart.split('-')
  if (parts.length >= 3 && parts[1] && parts[2]) {
    return `${parts[1]}-${parts[2]}`
  }
  return datePart
}
