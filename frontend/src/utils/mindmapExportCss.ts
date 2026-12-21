/**
 * 思维导图导出（PNG / SVG）KaTeX 样式与字体内联保真工具
 *
 * 浏览器将 SVG 通过 Image 绘制到 Canvas 导出 PNG 时，出于安全沙箱策略不会加载外链字体。
 * 本模块仅在用户触发导出时按需扫描已加载的 KaTeX 样式表，将本地 woff2 字体转为
 * data:font/woff2;base64,... 内联进导出 SVG 的 <style> 中，并做内存缓存（零首屏体积成本）。
 */

let cachedExportKatexCss: string | null = null
let pendingBuildPromise: Promise<string> | null = null

function arrayBufferToBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer)
  let binary = ''
  const chunkSize = 0x8000
  for (let i = 0; i < bytes.length; i += chunkSize) {
    const chunk = bytes.subarray(i, i + chunkSize)
    binary += String.fromCharCode(...chunk)
  }
  return btoa(binary)
}

async function fetchFontAsDataUri(url: string): Promise<string | null> {
  try {
    const resp = await fetch(url)
    if (!resp.ok) return null
    const buf = await resp.arrayBuffer()
    const ext = url.split('?')[0].split('.').pop()?.toLowerCase()
    const mime =
      ext === 'woff2'
        ? 'font/woff2'
        : ext === 'woff'
          ? 'font/woff'
          : 'font/ttf'
    return `data:${mime};base64,${arrayBufferToBase64(buf)}`
  } catch {
    return null
  }
}

/**
 * 从当前文档样式表中收集全部 KaTeX 规则，并将 @font-face 中的首选 woff2 字体内联为 Data URI
 */
async function collectInlineKatexCss(): Promise<string> {
  if (typeof document === 'undefined') return ''

  const fontFaceRules: string[] = []
  const katexLayoutRules: string[] = []
  const fontUrlToDataUri = new Map<string, Promise<string | null>>()

  for (const sheet of Array.from(document.styleSheets)) {
    let rules: CSSRuleList
    try {
      rules = sheet.cssRules
    } catch {
      continue
    }
    const baseHref = sheet.href || window.location.href

    for (const rule of Array.from(rules)) {
      const cssText = rule.cssText || ''
      if (rule.type === CSSRule.FONT_FACE_RULE && /KaTeX_/i.test(cssText)) {
        // 优先提取 woff2 地址，单格式内联大幅减小导出体积且现代浏览器全支持
        const woff2Match = cssText.match(/url\(["']?([^"')]+?\.woff2(?:\?[^"')]+)?)["']?\)/i)
        const fallbackMatch = cssText.match(/url\(["']?([^"')]+?\.(?:woff|ttf)(?:\?[^"')]+)?)["']?\)/i)
        const chosen = woff2Match?.[1] || fallbackMatch?.[1]
        if (chosen && !chosen.startsWith('data:')) {
          const absUrl = new URL(chosen, baseHref).href
          if (!fontUrlToDataUri.has(absUrl)) {
            fontUrlToDataUri.set(absUrl, fetchFontAsDataUri(absUrl))
          }
          // 用特殊标记记录每个 @font-face 对应的字体绝对 URL
          fontFaceRules.push(
            cssText.replace(/src\s*:[^;]+;/i, `src: url("__KDB_FONT__${absUrl}__") format("${woff2Match ? 'woff2' : 'woff'}");`),
          )
        } else {
          fontFaceRules.push(cssText)
        }
      } else if (/\.katex\b|\.smm-katex-node\b/.test(cssText)) {
        katexLayoutRules.push(cssText)
      }
    }
  }

  // 并行加载并转码字体
  const resolvedEntries = await Promise.all(
    Array.from(fontUrlToDataUri.entries()).map(async ([url, p]) => [url, await p] as const),
  )
  const resolvedMap = new Map<string, string | null>(resolvedEntries)

  const inlinedFonts = fontFaceRules
    .map(rule =>
      rule.replace(/__KDB_FONT__(.+?)__/g, (_m, absUrl: string) => {
        return resolvedMap.get(absUrl) || absUrl
      }),
    )
    .join('\n')

  return `${inlinedFonts}\n${katexLayoutRules.join('\n')}`
}

/**
 * 获取供导出 SVG 内联使用的完整 KaTeX CSS（含缓存）
 */
export async function getExportKatexCss(): Promise<string> {
  if (cachedExportKatexCss !== null) return cachedExportKatexCss
  if (!pendingBuildPromise) {
    pendingBuildPromise = collectInlineKatexCss()
      .then(css => {
        cachedExportKatexCss = css
        return css
      })
      .catch(() => '')
      .finally(() => {
        pendingBuildPromise = null
      })
  }
  return pendingBuildPromise
}

/**
 * 向即将导出的 SVG 节点注入完整 KaTeX CSS（含 Base64 字体）
 */
export function injectKatexCssIntoExportSvg(svg: any, katexCss: string): any {
  if (!svg || !katexCss) return svg
  try {
    const svgNode: SVGElement | undefined = svg.node
    if (!svgNode) return svg
    // 仅在存在公式节点时注入，减少纯文本导图的导出体量
    if (!svgNode.querySelector('.katex, .smm-katex-node')) return svg

    const styleEl = document.createElementNS('http://www.w3.org/2000/svg', 'style')
    styleEl.setAttribute('type', 'text/css')
    styleEl.textContent = katexCss
    svgNode.insertBefore(styleEl, svgNode.firstChild)
  } catch (e) {
    console.warn('导出思维导图注入 KaTeX 样式失败，将按默认样式导出:', e)
  }
  return svg
}
