import type { CartridgeStats } from '@/types'

const TAG_NAMES: Record<string, string> = {
  math1: '考研数学1',
  math2: '考研数学2',
  math3: '考研数学3',
  english1: '考研英语1',
  english2: '考研英语2',
  politics: '思想政治',
  cs408: '408计算机综合',
  chem803: '化工原理',
  custom: '自定义学科',
}

/**
 * 统一规范化学科展示名称（如将「考研数学二」统一为「考研数学2」）
 */
export function normalizeSubjectLabel(subjectName?: string, subjectTag?: string): string {
  const raw = (subjectName || '').trim()
  if (raw) {
    return raw
      .replace(/考研数学一/g, '考研数学1')
      .replace(/考研数学二/g, '考研数学2')
      .replace(/考研数学三/g, '考研数学3')
      .replace(/考研英语一/g, '考研英语1')
      .replace(/考研英语二/g, '考研英语2')
  }
  const tag = (subjectTag || '').trim().toLowerCase()
  return TAG_NAMES[tag] || tag
}

/**
 * 格式化卡带单行内容规模摘要，严格隐藏所有 0 值计数
 */
export function formatCartridgeCompactStats(stats?: CartridgeStats | null): string {
  if (!stats) return ''
  const parts: string[] = []
  const papers = stats.papers_count ?? 0
  const notes = stats.notes_count ?? 0
  const mindmaps = stats.mindmaps_count ?? 0
  const questions = stats.questions_count ?? 0

  if (papers > 0) parts.push(`${papers} 份试卷`)
  if (notes > 0) parts.push(`${notes} 篇笔记`)
  if (mindmaps > 0) parts.push(`${mindmaps} 张导图`)
  if (questions > 0) parts.push(`${questions} 题`)

  return parts.join(' · ')
}

/**
 * 判断简介是否为存量迁移脚本自动生成的系统占位提示文案
 */
export function isSystemDraftPlaceholder(summary?: string | null): boolean {
  if (!summary) return false
  return summary.includes('自动生成的初始卡带草稿')
}

/**
 * 从粘贴文本或分享链接中提取规范分享口令（如 SD-XXXX-XXXX）
 */
export function extractShareCode(raw: string): string {
  const text = raw.trim()
  if (!text) return ''
  const pathMatch = text.match(/\/cartridges\/share\/([A-Za-z0-9-]+)/i)
  if (pathMatch?.[1]) return pathMatch[1].toUpperCase()
  const codeMatch = text.match(/\b(SD-[A-Za-z0-9]{4}-[A-Za-z0-9]{4})\b/i)
  if (codeMatch?.[1]) return codeMatch[1].toUpperCase()
  return text.toUpperCase()
}

export type CartridgeSortKey = 'recent' | 'questions_desc' | 'installs_desc' | 'title_asc'

interface SortableCartridgeLike {
  title: string
  stats?: CartridgeStats
  install_count?: number
  updated_at?: string | null
  installed_at?: string | null
}

/**
 * 对卡带列表进行纯前端稳定排序
 */
export function sortCartridgeItems<T extends SortableCartridgeLike>(items: T[], sortBy: CartridgeSortKey): T[] {
  const list = [...items]
  if (sortBy === 'questions_desc') {
    return list.sort((a, b) => (b.stats?.questions_count ?? 0) - (a.stats?.questions_count ?? 0))
  }
  if (sortBy === 'installs_desc') {
    return list.sort((a, b) => (b.install_count ?? 0) - (a.install_count ?? 0))
  }
  if (sortBy === 'title_asc') {
    return list.sort((a, b) => a.title.localeCompare(b.title, 'zh-CN'))
  }
  return list.sort((a, b) => {
    const ta = Date.parse(a.updated_at || a.installed_at || '') || 0
    const tb = Date.parse(b.updated_at || b.installed_at || '') || 0
    return tb - ta
  })
}

export type SubjectIconKind = 'math' | 'chem' | 'english' | 'cs' | 'politics' | 'default'

/**
 * 将学科标签或名称映射为统一线性 SVG 图标类型
 */
export function resolveSubjectIconKind(subjectTag?: string, subjectName?: string, title?: string): SubjectIconKind {
  const probe = `${subjectTag || ''} ${subjectName || ''} ${title || ''}`.toLowerCase()
  if (/math|数学|高数|线代/.test(probe)) return 'math'
  if (/chem|化工|化学/.test(probe)) return 'chem'
  if (/english|英语/.test(probe)) return 'english'
  if (/408|cs|计算机|算法/.test(probe)) return 'cs'
  if (/politic|政治|马原/.test(probe)) return 'politics'
  return 'default'
}
