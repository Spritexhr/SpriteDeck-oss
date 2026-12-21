import test from 'node:test'
import assert from 'node:assert/strict'
import {
  escapeHtml,
  formatFormulaText,
  hasBareFormulaSyntax,
  hydrateTreeForRender,
  normalizeBareFormulasToLatex,
  normalizeTreeFormulasToLatex,
  sanitizeTreeForSave,
  collectMindMapSections,
  buildSubjectChips,
  filterGallerySections,
  buildMapSelectGroups,
  extractSubjectsFromMapList,
  candidatePaperLabel,
  getMistakeContent,
  getMasteryBadgeClass,
} from '../src/utils/mindmapFormat.ts'
import {
  KATEX_MACROS,
  isBareLatexExpression,
  normalizeEscapedNewlines,
  renderKatex,
} from '../src/utils/latexEngine.ts'
import {
  MINDMAP_LAYOUT_OPTIONS,
  MINDMAP_THEMES,
  buildMindMapCanvasCss,
  extractTagText,
  getMindMapThemeMeta,
  styleTagForRender,
} from '../src/utils/mindmapThemes.ts'

test('escapeHtml 转义基础 HTML 危险字符', () => {
  assert.equal(
    escapeHtml(`<script>"a" & 'b'</script>`),
    '&lt;script&gt;&quot;a&quot; &amp; &#039;b&#039;&lt;/script&gt;',
  )
})

test('formatFormulaText 区分普通文本与各类 LaTeX 定界符且不产生 MathML 双影', () => {
  const plain = formatFormulaText('普通节点标题')
  assert.equal(plain.hasMath, false)
  assert.equal(plain.hasRichContent, false)
  assert.equal(plain.html, '普通节点标题')

  const inline = formatFormulaText('极限 $\\lim_{x \\to 0} x$')
  assert.equal(inline.hasMath, true)
  assert.equal(inline.hasRichContent, true)
  assert.match(inline.html, /smm-katex-node/)
  assert.match(inline.html, /katex-inline-wrap/)
  // 确保行内公式不使用破坏基线的 align-middle，且 output:'html' 不包含冗余 katex-mathml
  assert.doesNotMatch(inline.html, /align-middle/)
  assert.doesNotMatch(inline.html, /katex-mathml/)

  const display = formatFormulaText('公式\n$$E = mc^2$$')
  assert.equal(display.hasMath, true)
  assert.match(display.html, /katex-display-wrap/)

  const multilineParens = formatFormulaText('导数 \\(f\'(x)\\) 与 \\[\n\\int_0^1 x\\,\\d x\n\\]')
  assert.equal(multilineParens.hasMath, true)
  assert.match(multilineParens.html, /katex-inline-wrap/)
  assert.match(multilineParens.html, /katex-display-wrap/)
})

test('formatFormulaText 严格转义公式外 < > & 不等式并防止吞字', () => {
  // 关闭裸公式自动升级时，公式外 < > & 必须严格 HTML 转义
  const rawEscaped = formatFormulaText(
    '塔径选型：D < 0.8m 选填料塔 & D > 1.5m 选板式塔，操作气速 $u = 0.7 u_F$',
    { autoNormalizeBareMath: false },
  )
  assert.equal(rawEscaped.hasMath, true)
  assert.match(rawEscaped.html, /D &lt; 0\.8m/)
  assert.match(rawEscaped.html, /&amp;/)
  assert.match(rawEscaped.html, /D &gt; 1\.5m/)
  assert.doesNotMatch(rawEscaped.html, /< 0\.8m/)

  // 默认自动模式下，非数学中文比较链与 & 仍严格转义，而 D < 0.8m 自动安全升级为 KaTeX 且绝不产生裸 <
  const mixed = formatFormulaText('物性：金属 > 非金属固体 & 液体 < 气体，塔径 D < 0.8m，操作气速 $u = 0.7 u_F$')
  assert.equal(mixed.hasMath, true)
  assert.match(mixed.html, /金属 &gt; 非金属固体 &amp; 液体 &lt; 气体/)
  assert.doesNotMatch(mixed.html, /< 0\.8m/)
  assert.doesNotMatch(mixed.html, /katex-error/)
})

test('normalizeBareFormulasToLatex 与 formatFormulaText 精准转化传热导图全部真实裸公式并居中显示主方程', () => {
  // 1. 多层平壁热通量公式：主方程升格居中块级 $$...$$，收敛孤立分号，中文下标 Δt_{\text{总}} 规范化
  const flatWall =
    '多层平壁热通量公式：q = Δt_总 / Σ(b_i / λ_i) = Δt_i / (b_i / λ_i)；各层热流量 Q 与热通量 q 处处相等'
  const flatNorm = normalizeBareFormulasToLatex(flatWall)
  assert.equal(flatNorm.changed, true)
  assert.equal(flatNorm.blockCount, 1)
  assert.match(flatNorm.text, /\$\$q = \\frac\{\\Delta t_\{\\text\{总\}\}\}\{\\sum \(b_i \/ \\lambda_i\)\} = \\frac\{\\Delta t_i\}\{b_i \/ \\lambda_i\}\$\$/)
  assert.doesNotMatch(flatNorm.text, /\$\$\n；/)
  assert.match(flatNorm.text, /各层热流量 \$Q\$ 与热通量 \$q\$ 处处相等/)
  const flatRendered = formatFormulaText(flatWall)
  assert.match(flatRendered.html, /katex-display-wrap/)
  assert.doesNotMatch(flatRendered.html, /katex-error/)

  // 2. 平壁内温度分布规律：逗号从句内短方程保持行内 \dfrac，不撕裂句意
  const tempGrad =
    '平壁内温度分布规律：沿厚度呈直线下降；斜率绝对值 |dt/dx| = q/λ，与 λ 成反比（λ 越小，斜率越陡，温降 Δt_i 越大）'
  const gradNorm = normalizeBareFormulasToLatex(tempGrad)
  assert.equal(gradNorm.blockCount, 0)
  assert.match(gradNorm.text, /\$\\left\|\\dfrac\{\\mathrm\{d\}t\}\{\\mathrm\{d\}x\}\\right\| = \\dfrac\{q\}\{\\lambda\}\$/)
  assert.match(gradNorm.text, /温降 \$\\Delta t_i\$ 越大/)
  assert.doesNotMatch(formatFormulaText(tempGrad).html, /katex-error/)

  // 3. 圆筒壁线热通量公式 + 对数平均半径：双主方程均升格居中块级 $$...$$
  const cylinder =
    '圆筒壁线热通量公式：q_L = 2π (t_1 - t_2) / Σ[ (1/λ_i) ln(r_{i+1}/r_i) ]；对数平均半径 r_m = (r_2 - r_1) / ln(r_2/r_1)'
  const cylNorm = normalizeBareFormulasToLatex(cylinder)
  assert.equal(cylNorm.blockCount, 2)
  assert.match(cylNorm.text, /\$\$q_L = \\frac\{2\\pi \(t_1 - t_2\)\}\{\\sum \\left\[\\frac\{1\}\{\\lambda_i\} \\ln\\frac\{r_\{i\+1\}\}\{r_i\}\\right\]\}\$\$/)
  assert.match(cylNorm.text, /\$\$r_m = \\frac\{r_2 - r_1\}\{\\ln\(r_2\/r_1\)\}\$\$/)
  assert.doesNotMatch(formatFormulaText(cylinder).html, /katex-error/)

  // 4. 圆筒壁内热通量差异：轻关系式保持紧凑行内
  const diffFlux =
    '圆筒壁内热通量差异：Q 守恒，但内外表面积 A_1 < A_2，因此 q_1 r_1 = q_2 r_2（内壁热通量 q_1 显著大于外壁 q_2）；壁内温度沿径向呈对数曲线分布'
  const diffNorm = normalizeBareFormulasToLatex(diffFlux)
  assert.equal(diffNorm.blockCount, 0)
  assert.match(diffNorm.text, /\$A_1 < A_2\$/)
  assert.match(diffNorm.text, /\$q_1 r_1 = q_2 r_2\$/)
  assert.doesNotMatch(formatFormulaText(diffFlux).html, /katex-error/)

  // 5. 机理本质：比例分式主方程升格居中块级，中文下标 r_{\text{外}} / r_{\text{内}} 规范化
  const mechanism =
    '机理本质：圆筒壁导热热阻 R_L ∝ (1/λ) ln(r_外/r_内)。内层半径小，ln 比值更大，将优质保温材料（λ 小）包在内层，能产生最大的总导热热阻，散热损失 Q 最小'
  const mechNorm = normalizeBareFormulasToLatex(mechanism)
  assert.equal(mechNorm.blockCount, 1)
  assert.match(mechNorm.text, /\$\$R_L \\propto \\frac\{1\}\{\\lambda\} \\ln\\frac\{r_\{\\text\{外\}\}\}\{r_\{\\text\{内\}\}\}\$\$/)
  assert.doesNotMatch(mechNorm.text, /\$\$\n。/)
  assert.doesNotMatch(formatFormulaText(mechanism).html, /katex-error/)

  // 6. 判据公式：句首主方程 d_{\mathrm{cr}} 升格居中块级，括号补充内 r_{\mathrm{cr}} 保持行内 \dfrac
  const critical =
    '判据公式：临界外径 d_cr = 2λ / α_o（或临界半径 r_cr = λ / α_o，其中 λ 为保温层导热系数，α_o 为外表面对流传热系数）'
  const critNorm = normalizeBareFormulasToLatex(critical)
  assert.equal(critNorm.blockCount, 1)
  assert.match(critNorm.text, /\$\$d_\{\\mathrm\{cr\}\} = \\frac\{2\\lambda\}\{\\alpha_o\}\$\$/)
  assert.match(critNorm.text, /\$r_\{\\mathrm\{cr\}\} = \\dfrac\{\\lambda\}\{\\alpha_o\}\$/)
  assert.doesNotMatch(formatFormulaText(critical).html, /katex-error/)

  // 7. 导热系数物性规律：中文比较链零误杀，物理单位正体无双重 \mathrm
  const props =
    '导热系数λ物性规律：金属 > 非金属固体 > 液体 > 气体；气体 λ 随温度升高而增大；保温材料通常 λ < 0.12 W/(m·℃)'
  const propsNorm = normalizeBareFormulasToLatex(props)
  assert.equal(propsNorm.blockCount, 0)
  assert.match(propsNorm.text, /金属 > 非金属固体 > 液体 > 气体/)
  assert.match(propsNorm.text, /\$\\lambda < 0\.12\\,\\mathrm\{W\}\/\(\\mathrm\{m\}\\cdot \{\}\^\{\\circ\}\\mathrm\{C\}\)\$/)
  assert.doesNotMatch(propsNorm.text, /\\mathrm\{\\mathrm\{/)
  assert.doesNotMatch(formatFormulaText(props).html, /katex-error/)
})

test('normalizeBareFormulasToLatex 严格防误杀普通文本、日期、URL、编程标识符与已有定界符', () => {
  const untouchedCases = [
    '普通节点标题',
    '金属 > 非金属固体 > 液体 > 气体',
    '板式塔 vs 填料塔选型分水岭决策树',
    '2024/05/01 复盘：选择/填空、PNG/SVG、A/B 测试',
    '字段 custom_block 与 mistake_ids 保持原样',
    '参考链接 https://mcp.example.com/a_b/c?x=1',
    '选 A 不选 B，注意 D型 换热器与 2022填空No.12 (1分)',
    '已有标准公式 $d_{\\mathrm{cr}} = \\frac{2\\lambda}{\\alpha_o}$ 与 `r_i = 1` 不重复改写',
  ]
  for (const text of untouchedCases) {
    assert.equal(hasBareFormulaSyntax(text), false, `不应误改: ${text}`)
    assert.equal(normalizeBareFormulasToLatex(text).text, text)
  }
})

test('formatFormulaText 支持 mhchem 化学式、物理单位、考研宏表、裸环境与转义货币符号', () => {
  const chem = formatFormulaText('吸收反应：$\\ce{CO2 + H2O <=> H2CO3}$，压力 $\\pu{101.3 kPa}$')
  assert.equal(chem.hasMath, true)
  assert.match(chem.html, /katex-html/)
  assert.doesNotMatch(chem.html, /katex-error/)

  const macros = formatFormulaText('微分 $\\int_0^{\\e} \\frac{\\d x}{x} \\ge 1$，向量 $\\bm{v} \\in \\R^3$')
  assert.equal(macros.hasMath, true)
  assert.doesNotMatch(macros.html, /katex-error/)
  assert.equal(KATEX_MACROS['\\d'], '\\mathrm{d}')

  const bareCases = formatFormulaText('\\begin{cases} x + y = 1 \\\\ x - y = 0 \\end{cases}')
  assert.equal(bareCases.hasMath, true)
  assert.match(bareCases.html, /katex-display-wrap/)

  const escapedDollar = formatFormulaText('造价 \\$100，效率 $\\eta \\le 0.9$')
  assert.equal(escapedDollar.hasMath, true)
  assert.match(escapedDollar.html, /造价 \$100/)

  const boldOnly = formatFormulaText('**必考口诀**：板间距增大 $\\implies$ 弹性增大，`重点`')
  assert.equal(boldOnly.hasRichContent, true)
  assert.match(boldOnly.html, /<strong class="smm-inline-bold">必考口诀<\/strong>/)
  assert.match(boldOnly.html, /<code class="smm-inline-code">重点<\/code>/)

  assert.equal(isBareLatexExpression('\\frac{a}{\\varepsilon^3}'), true)
  assert.equal(isBareLatexExpression('普通文本'), false)
  assert.equal(normalizeEscapedNewlines('第一行\\n第二行与\\neq'), '第一行\n第二行与\\neq')

  const katexHtml = renderKatex('\\ce{2H2 + O2 -> 2H2O}', { display: false, output: 'html' })
  assert.match(katexHtml, /katex-html/)
  assert.doesNotMatch(katexHtml, /katex-error/)
})

test('hydrateTreeForRender 渲染层无副作用，normalizeTreeFormulasToLatex 一键升级源码并可保存往返', () => {
  const tree = {
    data: {
      text: '传热过程总览',
      uid: 'root',
      tag: ['总错题 5', '🔴 2 待攻克'],
    },
    children: [
      {
        data: {
          text: '定积分 $\\int_a^b f(x)\\d x$',
          mistake_ids: [1, 2],
          tag: ['🔥必考', '⭐ 5', '2022填空No.12 (1分)'],
        },
        children: [
          {
            data: { text: '判据公式：临界外径 d_cr = 2λ / α_o', resetRichText: true },
            children: [],
          },
        ],
      },
    ],
  }

  hydrateTreeForRender(tree)
  assert.equal(tree.data.richText, false)
  assert.equal(tree.data.raw_text, '传热过程总览')
  assert.equal(typeof tree.data.tag[0], 'object')
  assert.equal(tree.data.tag[0].text, '总错题 5')
  assert.equal(tree.data.tag[1].style.fill, '#E11D48')

  assert.equal(tree.children[0].data.richText, true)
  assert.equal(tree.children[0].data.raw_text, '定积分 $\\int_a^b f(x)\\d x$')
  assert.match(tree.children[0].data.text, /smm-katex-node/)
  assert.equal(tree.children[0].data.tag[0].style.fill, '#D97706')
  assert.equal(tree.children[0].data.tag[1].style.fill, '#B45309')
  assert.equal(tree.children[0].data.tag[2].style.fill, '#475569')

  // 裸公式节点在初次水合时即刻呈现 KaTeX 居中块级公式，但 raw_text 保持原样无副作用
  const bareChild = tree.children[0].children[0]
  assert.equal(bareChild.data.richText, true)
  assert.match(bareChild.data.text, /katex-display-wrap/)
  assert.equal(bareChild.data.raw_text, '判据公式：临界外径 d_cr = 2λ / α_o')

  // 显式调用整树一键规范化后，仅裸公式节点升级为标准 $$...$$ 源码
  const updatedCount = normalizeTreeFormulasToLatex(tree)
  assert.equal(updatedCount, 1)
  assert.match(bareChild.data.raw_text, /\$\$d_\{\\mathrm\{cr\}\} = \\frac\{2\\lambda\}\{\\alpha_o\}\$\$/)

  sanitizeTreeForSave(tree)
  assert.equal(tree.data.text, '传热过程总览')
  assert.deepEqual(tree.data.tag, ['总错题 5', '🔴 2 待攻克'])
  assert.equal('raw_text' in tree.data, false)
  assert.equal('richText' in tree.data, false)
  assert.equal(tree.children[0].data.text, '定积分 $\\int_a^b f(x)\\d x$')
  assert.deepEqual(tree.children[0].data.tag, ['🔥必考', '⭐ 5', '2022填空No.12 (1分)'])
  assert.deepEqual(tree.children[0].data.mistake_ids, [1, 2])
  assert.match(bareChild.data.text, /\$\$d_\{\\mathrm\{cr\}\} = \\frac\{2\\lambda\}\{\\alpha_o\}\$\$/)
  assert.equal('resetRichText' in bareChild.data, false)
})

test('mindmapThemes 4 套主题配置、语义标签映射与深色主题配色规范', () => {
  assert.equal(MINDMAP_THEMES.length, 4)
  assert.equal(MINDMAP_LAYOUT_OPTIONS.length, 4)

  const defaultTheme = getMindMapThemeMeta('non-existent')
  assert.equal(defaultTheme.id, 'appleRainbow')
  assert.equal(defaultTheme.config.lineStyle, 'curve')

  const minimal = getMindMapThemeMeta('academicMinimal')
  assert.equal(minimal.config.nodeUseLineStyle, true)

  const dark = getMindMapThemeMeta('obsidianFocus')
  assert.equal(dark.isDark, true)
  const darkCss = buildMindMapCanvasCss('obsidianFocus')
  const lightCss = buildMindMapCanvasCss('appleRainbow')
  assert.match(darkCss, /vertical-align:\s*baseline/)
  assert.match(darkCss, /katex-display-wrap[\s\S]*border-radius:\s*8px/)
  assert.match(lightCss, /drop-shadow/)
  assert.match(lightCss, /min-height:\s*0\.055em/)

  assert.equal(extractTagText(styleTagForRender('🟢 3 已攻克')), '🟢 3 已攻克')
  assert.equal(styleTagForRender('🟢 3 已攻克').style?.fill, '#059669')
  assert.equal(styleTagForRender('💡秒杀口诀').style?.fill, '#0284C7')
})

test('collectMindMapSections 与导图库筛选/分组辅助函数行为一致', () => {
  const list = {
    system_maps: [
      { id: 'system-1', title: '数学二全景', subject_id: 1, subject_name: '考研数学2', is_system: true },
      { id: 'system-2', title: '化工原理全景', subject_id: 2, subject_name: '化工原理', is_system: true },
    ],
    user_maps: [
      { id: '10', title: '中值定理专题', description: '罗尔与拉格朗日', subject_id: 1, subject_name: '考研数学2' },
      { id: '11', title: '冲刺通用模板', subject_id: null },
    ],
  }
  const sections = collectMindMapSections(list)

  assert.equal(sections.length, 3)
  assert.equal(sections[0].subjectName, '考研数学2')
  assert.equal(sections[0].systemMap?.id, 'system-1')
  assert.equal(sections[0].userMaps.length, 1)
  assert.equal(sections[1].subjectName, '化工原理')
  assert.equal(sections[1].userMaps.length, 0)
  assert.equal(sections[2].key, 'none')
  assert.equal(sections[2].subjectName, '跨学科 / 综合')
  assert.equal(sections[2].userMaps[0].id, '11')

  const chips = buildSubjectChips(sections, list)
  assert.deepEqual(chips.map(c => `${c.id}:${c.count}`), ['all:4', '1:2', '2:1', 'none:1'])

  const byKeyword = filterGallerySections(sections, 'all', '拉格朗日')
  assert.equal(byKeyword.length, 1)
  assert.equal(byKeyword[0].systemMap, null)
  assert.equal(byKeyword[0].userMaps[0].id, '10')

  const crossOnly = filterGallerySections(sections, 'none', '')
  assert.equal(crossOnly.length, 1)
  assert.equal(crossOnly[0].key, 'none')

  const groups = buildMapSelectGroups(sections)
  assert.equal(groups.length, 4)
  assert.equal(groups[0].label, '考研数学2 · 考纲全景')

  const subjects = extractSubjectsFromMapList(list)
  assert.deepEqual(subjects, [
    { id: 1, name: '考研数学2' },
    { id: 2, name: '化工原理' },
  ])
})

test('candidatePaperLabel、getMistakeContent 与 getMasteryBadgeClass 返回预期格式', () => {
  assert.equal(candidatePaperLabel({}), '')
  assert.equal(
    candidatePaperLabel({ paper_category: '全国统考真题', paper_sequence: '2023' }),
    '全国统考真题 2023年',
  )
  assert.equal(getMistakeContent({ question: { content: '真题题干' }, custom_content: '自录' }), '真题题干')
  assert.equal(getMistakeContent({ custom_content: '手写错题' }), '手写错题')
  assert.match(getMistakeContent({}), /拍照错题/)

  assert.match(getMasteryBadgeClass(0), /rose/)
  assert.match(getMasteryBadgeClass(1), /amber/)
  assert.match(getMasteryBadgeClass(2), /blue/)
  assert.match(getMasteryBadgeClass(3), /emerald/)
  assert.match(getMasteryBadgeClass(99), /apple-gray/)
})
