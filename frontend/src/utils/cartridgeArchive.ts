export const ARCHIVE_EXTENSION = '.spritedeck'
export const ARCHIVE_CHUNK_SIZE = 8 * 1024 * 1024
export const ARCHIVE_CHUNK_THRESHOLD = 10 * 1024 * 1024
export const MAX_ARCHIVE_SIZE_BYTES = 500 * 1024 * 1024

export interface ArchiveChunkRange {
  index: number
  start: number
  end: number
}

export interface ArchiveUploadPlan {
  strategy: 'single' | 'chunked'
  totalChunks: number
  ranges: ArchiveChunkRange[]
}

/**
 * 规划 .spritedeck 离线包上传策略：
 * - ≤ threshold（默认 10MB）走单次 multipart 上传
 * - > threshold 自动按 chunkSize（默认 8MB）分片上传
 */
export function planArchiveUpload(
  fileSize: number,
  chunkSize: number = ARCHIVE_CHUNK_SIZE,
  threshold: number = ARCHIVE_CHUNK_THRESHOLD,
): ArchiveUploadPlan {
  const safeSize = Number.isFinite(fileSize) && fileSize > 0 ? Math.floor(fileSize) : 0
  const safeChunkSize = Number.isFinite(chunkSize) && chunkSize > 0 ? Math.floor(chunkSize) : ARCHIVE_CHUNK_SIZE
  const safeThreshold = Number.isFinite(threshold) && threshold >= 0 ? Math.floor(threshold) : ARCHIVE_CHUNK_THRESHOLD

  if (safeSize <= safeThreshold) {
    return {
      strategy: 'single',
      totalChunks: 1,
      ranges: [{ index: 0, start: 0, end: safeSize }],
    }
  }

  const totalChunks = Math.ceil(safeSize / safeChunkSize)
  const ranges: ArchiveChunkRange[] = []
  for (let index = 0; index < totalChunks; index += 1) {
    const start = index * safeChunkSize
    const end = Math.min(start + safeChunkSize, safeSize)
    ranges.push({ index, start, end })
  }

  return {
    strategy: 'chunked',
    totalChunks,
    ranges,
  }
}

/**
 * 将字节数格式化为易读字符串（B / KB / MB / GB）
 */
export function formatArchiveBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B'
  const KB = 1024
  const MB = KB * 1024
  const GB = MB * 1024

  if (bytes < KB) return `${Math.round(bytes)} B`
  if (bytes < MB) return `${(bytes / KB).toFixed(1)} KB`
  if (bytes < GB) return `${(bytes / MB).toFixed(1)} MB`
  return `${(bytes / GB).toFixed(2)} GB`
}

/**
 * 校验文件名是否为合法的 .spritedeck 离线包文件名
 */
export function validateArchiveFileName(name: string): boolean {
  const trimmed = (name || '').trim()
  if (!trimmed) return false
  const lower = trimmed.toLowerCase()
  if (!lower.endsWith(ARCHIVE_EXTENSION)) return false
  const stem = trimmed.slice(0, -ARCHIVE_EXTENSION.length).trim()
  return stem.length > 0
}

function sanitizeDownloadFilename(raw: string): string {
  const withoutControls = raw.replace(/[\u0000-\u001F\u007F]/g, '').trim()
  const baseName = withoutControls.split(/[/\\]/).pop() || ''
  return baseName.replace(/[<>:"|?*]/g, '_').trim()
}

/**
 * 解析 HTTP Content-Disposition 响应头中的文件名，
 * 优先支持 RFC 5987 filename*=UTF-8''... 中文编码，其次回退普通 filename="..."
 */
export function parseContentDispositionFilename(
  header: string | undefined | null,
  fallback: string,
): string {
  const safeFallback = sanitizeDownloadFilename(fallback) || `cartridge${ARCHIVE_EXTENSION}`
  if (!header || typeof header !== 'string') return safeFallback

  // 1. 优先解析 RFC 5987 扩展参数：filename*=UTF-8'lang'percent-encoded
  const extMatch = header.match(/filename\*\s*=\s*(?:UTF-8|utf-8)'[^']*'([^;\s]+)/i)
  if (extMatch?.[1]) {
    const rawValue = extMatch[1].replace(/^"(.*)"$/, '$1')
    try {
      const decoded = sanitizeDownloadFilename(decodeURIComponent(rawValue))
      if (decoded) return decoded
    } catch {
      const cleaned = sanitizeDownloadFilename(rawValue)
      if (cleaned) return cleaned
    }
  }

  // 2. 回退解析带引号的 filename="..."
  const quotedMatch = header.match(/filename\s*=\s*"((?:\\.|[^"\\])*)"/i)
  if (quotedMatch?.[1]) {
    const unescaped = quotedMatch[1].replace(/\\(.)/g, '$1')
    const cleaned = sanitizeDownloadFilename(unescaped)
    if (cleaned) return cleaned
  }

  // 3. 回退解析无引号的 filename=...
  const plainMatch = header.match(/filename\s*=\s*([^;\s]+)/i)
  if (plainMatch?.[1]) {
    const cleaned = sanitizeDownloadFilename(plainMatch[1])
    if (cleaned) return cleaned
  }

  return safeFallback
}

/**
 * 归一化后端 import/inspect 或 upload/complete 返回的 inspection 对象：
 * 兼容嵌套在 manifest 下的结构与扁平顶层结构，确保 UI 始终能从顶层稳定读取字段。
 */
export function normalizeImportInspection<T extends Record<string, any> = Record<string, any>>(
  raw: Record<string, any> | null | undefined,
): T {
  const top = raw && typeof raw === 'object' ? raw : {}
  const manifest = top.manifest && typeof top.manifest === 'object' ? top.manifest : {}

  const definedTop: Record<string, any> = {}
  for (const [key, value] of Object.entries(top)) {
    if (value !== undefined) definedTop[key] = value
  }

  const merged: Record<string, any> = {
    ...manifest,
    ...definedTop,
  }

  const resolvedStats =
    definedTop.stats && typeof definedTop.stats === 'object' && Object.keys(definedTop.stats).length > 0
      ? definedTop.stats
      : manifest.stats && typeof manifest.stats === 'object'
        ? manifest.stats
        : {}
  merged.stats = resolvedStats

  if (merged.export_profile !== 'light' && merged.export_profile !== 'full') {
    merged.export_profile = merged.include_raw_images === false ? 'light' : 'full'
  }
  merged.include_raw_images = Boolean(
    merged.include_raw_images ?? merged.export_profile === 'full',
  )
  merged.allow_fork = Boolean(merged.allow_fork ?? manifest.allow_fork)
  merged.can_import_personal = Boolean(
    definedTop.can_import_personal ?? merged.allow_fork,
  )
  merged.author = typeof merged.author === 'string' ? merged.author : ''
  merged.archive_checksum_sha256 =
    typeof merged.archive_checksum_sha256 === 'string'
      ? merged.archive_checksum_sha256
      : ''
  merged.existing_status =
    merged.existing_status === 'upgrade' || merged.existing_status === 'duplicate_version'
      ? merged.existing_status
      : 'new'

  return merged as T
}
