/**
 * 思维导图节点公式水合/清洗、导图列表分组与错题展示纯函数工具
 *
 * 与 Vue 组件解耦，便于单元测试并在导图画布、抽屉与候选错题弹窗间复用。
 */
import {
  escapeHtml,
  renderMindMapRichText,
  type RenderMindMapRichTextOptions,
} from './latexEngine.ts'
import { hasBareFormulaSyntax, normalizeBareFormulasToLatex } from './mindmapFormulaAuto.ts'
import { extractTagText, styleTagForRender } from './mindmapThemes.ts'
import { paperLabel } from './paper.ts'

export { escapeHtml, hasBareFormulaSyntax, normalizeBareFormulasToLatex }

export interface MindMapSectionItem {
  id: string
  title: string
  description?: string
  subject_id?: number | null
  subject_name?: string
  is_system?: boolean
  is_default?: boolean
  mistake_count?: number
  updated_at?: string
}

export interface GallerySection<T extends MindMapSectionItem = MindMapSectionItem> {
  key: string
  subjectId: number | null
  subjectName: string
  systemMap: T | null
  userMaps: T[]
}

/**
 * 将文本中的 LaTeX 公式（含自动识别的裸工程公式、$...$、$$...$$、\(...\)、\[...\]、\begin{...}、\ce{...}）
 * 与轻量格式解析并渲染为安全的 KaTeX 矢量 HTML 片段
 */
export function formatFormulaText(
  rawText: string,
  options?: RenderMindMapRichTextOptions,
): {
  html: string
  hasMath: boolean
  hasRichContent: boolean
} {
  return renderMindMapRichText(rawText, options)
}

/**
 * 遍历思维导图树：
 * 1. 将带有 LaTeX 公式（含裸工程公式自动兜底）或行内强调的文本转换为安全 KaTeX HTML 并开启 richText；
 * 2. 保持 node.data.raw_text 原文无副作用，不主动改写未保存源码；
 * 3. 将纯字符串标签装饰为语义化高可读药丸胶囊对象（保存时自动无损还原为字符串数组）。
 */
export function hydrateTreeForRender(node: any): void {
  if (!node || !node.data) return

  const rawText = node.data.raw_text !== undefined ? node.data.raw_text : (node.data.text || '')
  node.data.raw_text = rawText

  const { html, hasRichContent } = formatFormulaText(rawText)
  if (hasRichContent) {
    node.data.text = html
    node.data.richText = true
  } else {
    node.data.text = rawText
    node.data.richText = false
  }

  if (Array.isArray(node.data.tag) && node.data.tag.length > 0) {
    node.data.tag = node.data.tag
      .map((item: any) => styleTagForRender(item))
      .filter((item: { text: string }) => item.text.length > 0)
  }

  if (node.children && Array.isArray(node.children)) {
    node.children.forEach((child: any) => hydrateTreeForRender(child))
  }
}

/**
 * 递归将整棵思维导图树中的裸工程公式永久升级为标准 LaTeX 源码（$...$ 与居中块级 $$...$$），
 * 并同步重新水合渲染结果；返回发生源码升级的节点数量（供一键规范化与保存持久化使用）。
 */
export function normalizeTreeFormulasToLatex(node: any): number {
  if (!node || !node.data) return 0

  let updatedCount = 0
  const currentRaw =
    node.data.raw_text !== undefined ? String(node.data.raw_text) : String(node.data.text || '')
  const normalized = normalizeBareFormulasToLatex(currentRaw)

  if (normalized.changed) {
    node.data.raw_text = normalized.text
    const { html, hasRichContent } = formatFormulaText(normalized.text)
    node.data.text = hasRichContent ? html : normalized.text
    node.data.richText = hasRichContent
    updatedCount += 1
  }

  if (node.children && Array.isArray(node.children)) {
    for (const child of node.children) {
      updatedCount += normalizeTreeFormulasToLatex(child)
    }
  }

  return updatedCount
}

/**
 * 保存到后端时，深度递归还原为干净的 raw_text 与纯字符串 tag 数组，剥离所有临时富文本标记
 */
export function sanitizeTreeForSave(node: any): void {
  if (!node || !node.data) return

  if (node.data.raw_text !== undefined) {
    node.data.text = node.data.raw_text
    delete node.data.raw_text
  }
  if (Array.isArray(node.data.tag)) {
    const plainTags = node.data.tag
      .map((item: any) => extractTagText(item).trim())
      .filter(Boolean)
    node.data.tag = plainTags.length > 0 ? plainTags : undefined
  }
  delete node.data.raw_tags
  delete node.data.richText
  delete node.data.resetRichText

  if (node.children && Array.isArray(node.children)) {
    node.children.forEach((child: any) => sanitizeTreeForSave(child))
  }
}

/**
 * 按学科把系统全景图和自定义专题收成同一节。
 * 学科顺序跟列表接口里的系统导图顺序走。
 */
export function collectMindMapSections<T extends MindMapSectionItem>(list: {
  system_maps: T[]
  user_maps: T[]
}): GallerySection<T>[] {
  const sections: GallerySection<T>[] = []
  const byKey = new Map<string, GallerySection<T>>()

  function ensure(key: string, subjectId: number | null, subjectName: string) {
    let section = byKey.get(key)
    if (!section) {
      section = { key, subjectId, subjectName, systemMap: null, userMaps: [] }
      byKey.set(key, section)
      sections.push(section)
    }
    return section
  }

  for (const item of list.system_maps || []) {
    const subjectId = item.subject_id ?? null
    const key = subjectId == null ? 'none' : String(subjectId)
    ensure(key, subjectId, item.subject_name || '未命名学科').systemMap = item
  }
  for (const item of list.user_maps || []) {
    const subjectId = item.subject_id ?? null
    const key = subjectId == null ? 'none' : String(subjectId)
    const name = subjectId == null ? '跨学科 / 综合' : (item.subject_name || '未命名学科')
    ensure(key, subjectId, name).userMaps.push(item)
  }
  return sections
}

/** 从导图分组构建顶部学科筛选标签列表 */
export function buildSubjectChips<T extends MindMapSectionItem>(
  sections: GallerySection<T>[],
  list: { system_maps: T[]; user_maps: T[] },
): Array<{ id: number | 'all' | 'none'; name: string; count: number }> {
  const totalCount = (list.system_maps?.length || 0) + (list.user_maps?.length || 0)
  const chips: Array<{ id: number | 'all' | 'none'; name: string; count: number }> = [
    { id: 'all', name: '全部', count: totalCount },
  ]
  const seen = new Set<number>()
  for (const section of sections) {
    if (section.subjectId == null || seen.has(section.subjectId)) continue
    seen.add(section.subjectId)
    const count = (section.systemMap ? 1 : 0) + section.userMaps.length
    chips.push({ id: section.subjectId, name: section.subjectName, count })
  }
  if ((list.user_maps || []).some(item => item.subject_id == null)) {
    const noneCount = sections.find(s => s.subjectId == null)?.userMaps.length || 0
    chips.push({ id: 'none', name: '跨学科', count: noneCount })
  }
  return chips
}

/** 按学科筛选与搜索关键词过滤导图库分组 */
export function filterGallerySections<T extends MindMapSectionItem>(
  sections: GallerySection<T>[],
  subjectFilter: number | 'all' | 'none',
  galleryQuery: string,
): GallerySection<T>[] {
  const query = galleryQuery.trim().toLowerCase()
  const matches = (item: T) => {
    if (!query) return true
    return (
      item.title.toLowerCase().includes(query) ||
      (item.description || '').toLowerCase().includes(query)
    )
  }

  return sections
    .map(section => ({
      ...section,
      systemMap: section.systemMap && matches(section.systemMap) ? section.systemMap : null,
      userMaps: section.userMaps.filter(matches),
    }))
    .filter(section => {
      const visible = Boolean(section.systemMap) || section.userMaps.length > 0
      if (!visible) return false
      if (subjectFilter === 'all') return true
      if (subjectFilter === 'none') return section.key === 'none'
      return section.key === String(subjectFilter)
    })
}

/** 构建画布顶部下拉切换器的分组选项 */
export function buildMapSelectGroups<T extends MindMapSectionItem>(
  sections: GallerySection<T>[],
): Array<{ label: string; maps: T[] }> {
  const groups: Array<{ label: string; maps: T[] }> = []
  for (const section of sections) {
    if (section.systemMap) {
      groups.push({ label: `${section.subjectName} · 考纲全景`, maps: [section.systemMap] })
    }
    if (section.userMaps.length > 0) {
      groups.push({ label: `${section.subjectName} · 我的专题`, maps: section.userMaps })
    }
  }
  return groups
}

/** 从导图列表提取去重后的学科清单 */
export function extractSubjectsFromMapList<T extends MindMapSectionItem>(list: {
  system_maps: T[]
  user_maps: T[]
}): Array<{ id: number; name: string }> {
  const seen = new Set<number>()
  const subjects: Array<{ id: number; name: string }> = []
  for (const item of [...(list.system_maps || []), ...(list.user_maps || [])]) {
    if (item.subject_id == null || seen.has(item.subject_id)) continue
    seen.add(item.subject_id)
    subjects.push({ id: item.subject_id, name: item.subject_name || '未命名学科' })
  }
  return subjects
}

/** 格式化候选错题所属试卷标签 */
export function candidatePaperLabel(candidate: {
  paper_category?: string
  paper_sequence?: string
}): string {
  if (!candidate.paper_category || !candidate.paper_sequence) return ''
  return paperLabel({
    paper: {
      category_name: candidate.paper_category,
      sequence: candidate.paper_sequence,
    },
  })
}

/** 提取错题用于抽屉卡片展示的题干文本 */
export function getMistakeContent(m: {
  question?: { content?: string } | null
  custom_content?: string | null
}): string {
  return m.question?.content || m.custom_content || '（拍照错题，请查阅详情附件）'
}

/** 根据掌握星级返回统一状态胶囊样式类名 */
export function getMasteryBadgeClass(level: number): string {
  switch (level) {
    case 0:
      return 'bg-rose-500/10 text-rose-700 dark:text-rose-300 border border-rose-500/20 dark:border-rose-400/25'
    case 1:
      return 'bg-amber-500/10 text-amber-700 dark:text-amber-300 border border-amber-500/20 dark:border-amber-400/25'
    case 2:
      return 'bg-blue-500/10 text-blue-700 dark:text-blue-300 border border-blue-500/20 dark:border-blue-400/25'
    case 3:
      return 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/20 dark:border-emerald-400/25'
    default:
      return 'bg-surface-inset dark:bg-dark-surface-inset text-apple-gray-600 dark:text-dark-ink-secondary'
  }
}
