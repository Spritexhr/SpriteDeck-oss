# 前端设计系统与 AI 样式一致性规范 (Design System v3)

> 本文档是 `knowledge_db`（轻灵题库 SpriteDeck）前端（Vue 3 + TypeScript + Tailwind CSS）的**单一视觉真相源（SSOT）**，全面升级至 **Claude Warm Paper Editorial（暖纸编辑部风格 v3）**。所有新页面与重构严格遵循以下语义 Token、双模色板、排版层级、无顶栏壳层与 AI 只读题库边界。

---

## 1. 设计语言与核心原则

- **暖纸与克制**：亮色采用暖象牙纸面 `#FAF9F5` + 暖石侧栏 `#F4F3EE`，暗色采用暖炭灰 `#262624` + `#1F1E1D`，消除冷白硬框与纯黑眩光。
- **亮暗双模对等（`darkMode: 'class'` + `color-scheme`）**：通过 `useTheme()` 与 `<meta name="color-scheme">` 同步原生控件、滚动条与 Tailwind 暗色 Token，默认跟随系统偏好。
- **炭黑主按钮 + 陶土强调分工**：
  - 每个主视口唯一实心主操作按钮采用**暖炭黑**（亮色 `#141413` 白字 / 暗色 `#EEECE2` 深炭字，对比度 `> 14:1`）；
  - **陶土橙**（亮色 `#BD5836` / 暗色 `#DE7C5A`）专用于品牌滑卡 S 徽标（Monogram S-Deck）、焦点环、`accent-color`、热插拔开关、进度条、选中态边框、避坑引文左竖线与今日指示点。
- **编辑部三字体层级**：本地打包 `Newsreader Variable`（衬线标题/字标/空态标题）+ `Inter Variable`（人文无衬线导航、控件与正文）+ `JetBrains Mono`（题号、年份、版本、计时器等宽数字 `tabular-nums`）。
- **无顶栏呼吸壳**：取消 `48px` 全宽硬边框顶栏，搜索 `⌘K` 移至侧栏顶部，账户/亮暗切换/`Admin ↗`/退出登录锚定侧栏底部，主画布右上角仅保留透明无边框的卡槽聚焦与目标日倒计时。
- **AI 原生只读题库边界**：前端面向刷题、即时自测、收错题、复盘笔记与卡带插拔；不再提供手工新建学科/试卷/录题/编辑题/删除题入口，原始数据维护统一走 AI MCP 通道或 Django Admin（`Admin ↗`）。
- **键盘可达与无打断反馈**：所有交互项使用语义化原生元素与可见 `:focus-visible` 焦点环；正文与弱字满足 WCAG AA `>= 4.5:1`；严禁调用原生 `alert()`、`confirm()`、`prompt()`。

---

## 2. 语义色彩 Token（单一真相源）

所有色值定义在 [`tailwind.config.js`](./tailwind.config.js) 与 [`src/assets/main.css`](./src/assets/main.css)：

### 2.1 表面与边框层级
| 角色 | 亮色 Token / 色值 | 暗色 Token / 色值 | 用途 |
| :--- | :--- | :--- | :--- |
| L0 画布底色 | `bg-surface-canvas` (`#FAF9F5`) | `dark:bg-dark-surface-canvas` (`#262624`) | 全局工作台背景 |
| 侧栏表面 | `bg-surface-sidebar` (`#F4F3EE`) | `dark:bg-dark-surface-sidebar` (`#1F1E1D`) | 左侧 `236px` 导航栏 |
| L1 纸面卡片 | `bg-surface-card` (`#FFFFFF`) | `dark:bg-dark-surface-card` (`#30302E`) | 卡片、抽屉、弹窗、输入框 |
| L2 暖燕麦填充 | `bg-surface-inset` (`#EFECE4`) | `dark:bg-dark-surface-inset` (`#393936`) | 激活导航项、分段轨道、弱胶囊底 |
| 常规细边框 | `border-border-subtle` (`#E6E4DC`) | `dark:border-dark-border-subtle` (`#3A3A36`) | 卡片边框与布局细线 |
| 强调边框 | `border-border-strong` (`#CFCBC0`) | `dark:border-dark-border-strong` (`#4D4C47`) | 输入框、次级按钮、悬停边框 |

### 2.2 文字层级
| 角色 | 亮色 Token / 色值 | 暗色 Token / 色值 | 用途 |
| :--- | :--- | :--- | :--- |
| 主文字 | `text-ink-primary` (`#141413`) | `dark:text-dark-ink-primary` (`#EEECE2`) | 标题、正文、关键数值、选中态文字 |
| 次级文字 | `text-ink-secondary` (`#5E5D59`) | `dark:text-dark-ink-secondary` (`#B4B2A9`) | 元数据、副标题、导航默认文字 |
| 弱化文字 | `text-ink-muted` (`#73726C`) | `dark:text-dark-ink-muted` (`#94928A`) | 占位符、键盘提示、弱标签 |

### 2.3 强调色与状态色
| 角色 | 亮色 Token | 暗色 Token | 用途 |
| :--- | :--- | :--- | :--- |
| 品牌陶土强调 | `accent` (`#BD5836`) / `accent-hover` (`#A94C2C`) / `accent-subtle` | `accent-dark` (`#DE7C5A`) / `accent-dark-hover` (`#E89071`) / `accent-dark-subtle` | 品牌滑卡 S 徽标（Monogram S-Deck）、焦点环、开关、进度条、选中态、避坑左竖线 |
| 暖炭主按钮 | `bg-ink-primary text-surface-canvas` | `dark:bg-dark-ink-primary dark:text-dark-surface-sidebar` | 每个视口唯一实心主操作按钮 |
| 正向/正确 | `status-mounted-text/bg/border`（暖松柏 `#2E6B47`） | `dark-status-mounted-text/bg/border`（`#7AC798`） | 已挂载、已攻克、判题正确 |
| 提醒/星标 | `status-draft-text/bg/border`（暖赭石 `#9A5B13`） | `dark-status-draft-text/bg/border`（`#E8B268`） | 待更新、草稿、重点星标 |
| 中性/未挂载 | `status-unmounted-text/bg/border` | `dark-status-unmounted-text/bg/border` | 只读来源、已拔出、默认标签 |
| 危险/错误 | `danger-text` (`#B43B2E`) / `danger-bg` (`#FDF0EE`) | `dark-danger-text` (`#EF857A`) / `dark-danger-bg` | 判题错误、删除/退出等危险动作 |

> 历史兼容：`apple-*` Token 已在 `tailwind.config.js` 中重映射为暖陶土与暖石色阶；新代码与重构页面一律使用上述 v3 语义 Token，严禁混用 Tailwind 默认冷灰阶（`slate-*` / `gray-*` / `zinc-*` / `neutral-*`）。

---

## 3. 排版、圆角与公式规则

- **字体栈**：
  - 展示衬线 `font-serif` / `font-display`：`Newsreader Variable` + `Noto Serif SC` / `Source Han Serif SC` / `Songti SC` / `Georgia`（应用于 `H1`、`H2`、品牌字标 `SpriteDeck`、弹窗与空态标题）。
  - 界面与阅读正文 `font-sans`：`Inter Variable` + `PingFang SC` / `Hiragino Sans GB` / `Microsoft YaHei`（预留 `--font-reading` 变量）。
  - 等宽数字 `font-mono tabular-nums`：`JetBrains Mono` / `SF Mono` / `Fira Code`（题号、年份、版本、倒计时）。
- **字号底线**：页面 `H1` 为 `26px` 衬线 `font-medium`；卡片标题 `14px`–`15px`；正文 `14px`–`15px`（行高 `1.6`–`1.75`）；按钮、标签与元数据最小 **`12px` (`text-xs`)**。
- **圆角与阴影**：控件 `rounded-lg` (`8px`)，卡片与弹窗 `rounded-xl` (`12px`)；L0/L1/L2 仅以底色差与 `1px` 细边分层，零阴影；仅浮层使用 `shadow-overlay-light` / `dark:shadow-overlay-dark`。
- **公式与表格**：由 [`FormulaRenderer.vue`](./src/components/common/FormulaRenderer.vue) 统一维护亮暗双模排版；Markdown 表格采用纯横向暖细线，行内代码使用暖米底 + 暖陶红字。

---

## 4. 自动化门禁与验证命令

由 [`scripts/check-style-guard.mjs`](./scripts/check-style-guard.mjs)（`npm run check:style`）自动校验：
1. **Error**：禁止 `src/views/**` 与 `src/components/**` 调用原生 `alert/confirm/prompt`。
2. **Error**：禁止混用 `slate-*`、`gray-*`、`zinc-*`、`neutral-*` 默认灰阶类名。
3. **Warning**：单个视图文件（`src/views/*.vue`）超过 **600 行**时提醒拆分。

```bash
cd frontend
npm test
npm run check:style
npm run build
```
