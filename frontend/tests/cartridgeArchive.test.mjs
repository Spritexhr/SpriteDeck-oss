import test from 'node:test'
import assert from 'node:assert/strict'
import {
  ARCHIVE_EXTENSION,
  ARCHIVE_CHUNK_SIZE,
  ARCHIVE_CHUNK_THRESHOLD,
  MAX_ARCHIVE_SIZE_BYTES,
  normalizeImportInspection,
  planArchiveUpload,
  formatArchiveBytes,
  validateArchiveFileName,
  parseContentDispositionFilename,
} from '../src/utils/cartridgeArchive.ts'

test('archive constants match contract defaults', () => {
  assert.equal(ARCHIVE_EXTENSION, '.spritedeck')
  assert.equal(ARCHIVE_CHUNK_SIZE, 8 * 1024 * 1024)
  assert.equal(ARCHIVE_CHUNK_THRESHOLD, 10 * 1024 * 1024)
  assert.equal(MAX_ARCHIVE_SIZE_BYTES, 500 * 1024 * 1024)
})

test('planArchiveUpload handles 0B, 10MB, 10MB+1, and 85MB boundaries', () => {
  // 0 B
  const emptyPlan = planArchiveUpload(0)
  assert.equal(emptyPlan.strategy, 'single')
  assert.equal(emptyPlan.totalChunks, 1)
  assert.deepEqual(emptyPlan.ranges, [{ index: 0, start: 0, end: 0 }])

  // 10 MB exact threshold -> single upload
  const exactThreshold = 10 * 1024 * 1024
  const exactPlan = planArchiveUpload(exactThreshold)
  assert.equal(exactPlan.strategy, 'single')
  assert.equal(exactPlan.totalChunks, 1)
  assert.deepEqual(exactPlan.ranges, [{ index: 0, start: 0, end: exactThreshold }])

  // 10 MB + 1 byte -> chunked into 2 chunks of 8MB + (2MB+1B)
  const overThreshold = exactThreshold + 1
  const overPlan = planArchiveUpload(overThreshold)
  assert.equal(overPlan.strategy, 'chunked')
  assert.equal(overPlan.totalChunks, 2)
  assert.deepEqual(overPlan.ranges, [
    { index: 0, start: 0, end: 8 * 1024 * 1024 },
    { index: 1, start: 8 * 1024 * 1024, end: overThreshold },
  ])

  // 85 MB -> 11 chunks (10 x 8MB + 1 x 5MB)
  const size85MB = 85 * 1024 * 1024
  const plan85 = planArchiveUpload(size85MB)
  assert.equal(plan85.strategy, 'chunked')
  assert.equal(plan85.totalChunks, 11)
  assert.equal(plan85.ranges.length, 11)
  assert.deepEqual(plan85.ranges[0], { index: 0, start: 0, end: 8 * 1024 * 1024 })
  assert.deepEqual(plan85.ranges[10], { index: 10, start: 80 * 1024 * 1024, end: size85MB })
  // Ranges are contiguous and cover the entire file
  for (let i = 1; i < plan85.ranges.length; i += 1) {
    assert.equal(plan85.ranges[i].index, i)
    assert.equal(plan85.ranges[i].start, plan85.ranges[i - 1].end)
  }
})

test('parseContentDispositionFilename decodes RFC 5987 UTF-8 Chinese and plain headers', () => {
  const utf8Header = `attachment; filename="cartridge.spritedeck"; filename*=UTF-8''%E8%80%83%E7%A0%94%E6%95%B0%E5%AD%A62_v1.2.0.spritedeck`
  assert.equal(
    parseContentDispositionFilename(utf8Header, 'fallback.spritedeck'),
    '考研数学2_v1.2.0.spritedeck',
  )

  const langHeader = `attachment; filename*=utf-8'zh-CN'%E5%8C%96%E5%B7%A5%E5%8E%9F%E7%90%86_light.spritedeck`
  assert.equal(
    parseContentDispositionFilename(langHeader, 'fallback.spritedeck'),
    '化工原理_light.spritedeck',
  )

  assert.equal(
    parseContentDispositionFilename('attachment; filename="math2_v1.0.0.spritedeck"', 'fallback.spritedeck'),
    'math2_v1.0.0.spritedeck',
  )

  assert.equal(
    parseContentDispositionFilename('attachment; filename=simple_v2.spritedeck', 'fallback.spritedeck'),
    'simple_v2.spritedeck',
  )

  assert.equal(
    parseContentDispositionFilename(null, 'fallback.spritedeck'),
    'fallback.spritedeck',
  )

  assert.equal(
    parseContentDispositionFilename(undefined, 'fallback.spritedeck'),
    'fallback.spritedeck',
  )

  // Path traversal segments stripped
  assert.equal(
    parseContentDispositionFilename('attachment; filename="../../evil_pkg.spritedeck"', 'fallback.spritedeck'),
    'evil_pkg.spritedeck',
  )

  // Malformed percent-encoding degrades safely without throwing
  assert.equal(
    parseContentDispositionFilename("attachment; filename*=UTF-8''%E0%A4%A.spritedeck", 'fallback.spritedeck'),
    '%E0%A4%A.spritedeck',
  )
})

test('validateArchiveFileName validates .spritedeck extension strictly', () => {
  assert.equal(validateArchiveFileName('math2_v1.0.0.spritedeck'), true)
  assert.equal(validateArchiveFileName('考研数学2真题.SPRITEDECK'), true)
  assert.equal(validateArchiveFileName('  demo.spritedeck  '), true)
  assert.equal(validateArchiveFileName('.spritedeck'), false)
  assert.equal(validateArchiveFileName('   .spritedeck'), false)
  assert.equal(validateArchiveFileName('archive.zip'), false)
  assert.equal(validateArchiveFileName('archive.spritedeck.zip'), false)
  assert.equal(validateArchiveFileName(''), false)
})

test('formatArchiveBytes formats sizes across B, KB, MB, and GB', () => {
  assert.equal(formatArchiveBytes(0), '0 B')
  assert.equal(formatArchiveBytes(-12), '0 B')
  assert.equal(formatArchiveBytes(Number.NaN), '0 B')
  assert.equal(formatArchiveBytes(512), '512 B')
  assert.equal(formatArchiveBytes(1536), '1.5 KB')
  assert.equal(formatArchiveBytes(8 * 1024 * 1024), '8.0 MB')
  assert.equal(formatArchiveBytes(12.34 * 1024 * 1024), '12.3 MB')
  assert.equal(formatArchiveBytes(1.25 * 1024 * 1024 * 1024), '1.25 GB')
})

test('normalizeImportInspection handles nested manifest, flat payload, and precedence', () => {
  // Nested manifest payload (backend archive_service original shape)
  const nested = normalizeImportInspection({
    valid: true,
    existing_status: 'upgrade',
    existing_version: '1.0.0',
    can_import_personal: false,
    personal_import_disabled_reason: '原作者已关闭复刻',
    manifest: {
      title: '考研数学2真题合集',
      version: '1.1.0',
      export_profile: 'light',
      include_raw_images: false,
      cartridge_uid: 'c-uid-1',
      release_uid: 'r-uid-1',
      summary: '轻享示例',
      subject_tag: 'math2',
      subject_name: '考研数学2',
      allow_fork: false,
      author: '示例作者',
      archive_checksum_sha256: 'abcdef1234567890',
      stats: { papers_count: 5, questions_count: 100, notes_count: 2, mindmaps_count: 1 },
    },
  })
  assert.equal(nested.title, '考研数学2真题合集')
  assert.equal(nested.version, '1.1.0')
  assert.equal(nested.export_profile, 'light')
  assert.equal(nested.include_raw_images, false)
  assert.equal(nested.author, '示例作者')
  assert.equal(nested.archive_checksum_sha256, 'abcdef1234567890')
  assert.equal(nested.existing_status, 'upgrade')
  assert.equal(nested.can_import_personal, false)
  assert.equal(nested.stats.questions_count, 100)

  // Top-level flat payload takes precedence over nested manifest; undefined does not clobber
  const merged = normalizeImportInspection({
    title: '顶层标题',
    version: undefined,
    existing_status: 'duplicate_version',
    stats: { papers_count: 1, questions_count: 10 },
    manifest: {
      title: '旧标题',
      version: '2.0.0',
      allow_fork: true,
      include_raw_images: true,
      stats: { papers_count: 9, questions_count: 90 },
    },
  })
  assert.equal(merged.title, '顶层标题')
  assert.equal(merged.version, '2.0.0')
  assert.equal(merged.export_profile, 'full')
  assert.equal(merged.allow_fork, true)
  assert.equal(merged.can_import_personal, true)
  assert.equal(merged.existing_status, 'duplicate_version')
  assert.equal(merged.stats.questions_count, 10)

  // Defaults safely when empty
  const empty = normalizeImportInspection(null)
  assert.equal(empty.existing_status, 'new')
  assert.equal(empty.author, '')
  assert.equal(empty.archive_checksum_sha256, '')
  assert.equal(empty.export_profile, 'full')
  assert.deepEqual(empty.stats, {})
})
