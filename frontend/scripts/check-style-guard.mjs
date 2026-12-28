/**
 * 前端设计系统与样式漂移静态门禁脚本 (npm run check:style)
 *
 * 检查规则：
 * 1. [Error - 阻断 CI] 禁止在 src/views 与 src/components 中调用浏览器原生 alert/confirm/prompt
 * 2. [Error - 阻断 CI] 禁止混用 Tailwind 默认灰阶 (slate/gray/zinc/neutral)，统一使用 Design System v3 语义 Token (surface- / ink- / border- / accent)
 * 3. [Warn  - 仅提示]  监控 src/views/*.vue 单文件超过 600 行的膨胀风险
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const FRONTEND_ROOT = path.resolve(__dirname, '..')
const SRC_DIR = path.join(FRONTEND_ROOT, 'src')

const SCAN_DIRS = [
  path.join(SRC_DIR, 'views'),
  path.join(SRC_DIR, 'components'),
]

const VALID_EXTENSIONS = new Set(['.vue', '.ts', '.tsx', '.js'])
const VIEW_LINE_WARN_THRESHOLD = 600

const NATIVE_DIALOG_REGEX = /\b(?:window\.)?(?:alert|confirm|prompt)\s*\(/g
const FORBIDDEN_GRAY_REGEX = /(?<![a-zA-Z0-9-])(?:text|bg|border|ring)-(?:slate|gray|zinc|neutral)-\d+(?:\/\d+)?/g

function walkFiles(dir) {
  const results = []
  if (!fs.existsSync(dir)) return results
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const fullPath = path.join(dir, entry.name)
    if (entry.isDirectory()) {
      results.push(...walkFiles(fullPath))
    } else if (VALID_EXTENSIONS.has(path.extname(entry.name))) {
      results.push(fullPath)
    }
  }
  return results
}

function isCommentLine(line) {
  const trimmed = line.trim()
  return (
    trimmed.startsWith('//') ||
    trimmed.startsWith('*') ||
    trimmed.startsWith('/*') ||
    trimmed.startsWith('<!--')
  )
}

function run() {
  const files = SCAN_DIRS.flatMap((dir) => walkFiles(dir)).sort()
  const errors = []
  const warnings = []

  for (const filePath of files) {
    const relPath = path.relative(FRONTEND_ROOT, filePath)
    const content = fs.readFileSync(filePath, 'utf8')
    const lines = content.split(/\r?\n/)

    lines.forEach((line, idx) => {
      const lineNo = idx + 1
      if (isCommentLine(line)) return

      const nativeMatches = line.match(NATIVE_DIALOG_REGEX)
      if (nativeMatches) {
        errors.push({
          file: relPath,
          line: lineNo,
          rule: 'no-native-dialog',
          detail: `检测到原生弹窗调用 (${nativeMatches.join(', ')})，请改用 useFeedback() 的 toast 或 confirmDialog`,
        })
      }

      const grayMatches = line.match(FORBIDDEN_GRAY_REGEX)
      if (grayMatches) {
        errors.push({
          file: relPath,
          line: lineNo,
          rule: 'apple-gray-token-only',
          detail: `检测到非设计系统灰阶 (${grayMatches.join(', ')})，请统一使用 Design System v3 语义 Token (surface-* / ink-* / border-* / accent)`,
        })
      }
    })

    // 监控顶层视图文件体积
    if (relPath.startsWith(`src${path.sep}views${path.sep}`) && relPath.endsWith('.vue')) {
      if (lines.length > VIEW_LINE_WARN_THRESHOLD) {
        warnings.push({
          file: relPath,
          lines: lines.length,
          detail: `视图文件共 ${lines.length} 行（建议阈值 ≤ ${VIEW_LINE_WARN_THRESHOLD} 行），建议拆分为子组件与 composables`,
        })
      }
    }
  }

  console.log(`\n[style-guard] 已扫描 ${files.length} 个前端视图/组件文件`)

  if (warnings.length > 0) {
    console.log(`\n⚠️  Warnings (${warnings.length}):`)
    for (const w of warnings) {
      console.log(`  - ${w.file}: ${w.detail}`)
    }
  }

  if (errors.length > 0) {
    console.error(`\n❌ Errors (${errors.length}):`)
    for (const err of errors) {
      console.error(`  - ${err.file}:${err.line} [${err.rule}] ${err.detail}`)
    }
    console.error('\n[style-guard] 样式门禁未通过，请参照 frontend/DESIGN_SYSTEM.md 修复上述 Error。\n')
    process.exit(1)
  }

  console.log('✅ [style-guard] 0 Errors，设计系统门禁检查通过！\n')
}

run()
