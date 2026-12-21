# 前端设计系统与 AI 样式一致性规范 (Design System)

> 本文档是 `knowledge_db` 前端（Vue 3 + TypeScript + Tailwind CSS）的**单一视觉真相源（SSOT）**。所有人工或 AI 编写的新页面、新功能与重构，都必须严格遵循以下 Token、层级与原语规范，禁止在视图层临时发明样式。

---

## 1. 设计语言与视觉原则

本项目采用 **Apple Translucent & Glassmorphism** 视觉语言：
- **克制的层次**：通过微弱半透明材质、1px 高光线与漫反射阴影区分层级，而非厚重实线边框或高饱和色块。
- **高对比度与清晰排版**：使用系统字体栈与 `apple-gray-*` 专用中性色阶，正文基准 15px / `font-weight: 450`，严禁使用默认灰阶（`slate-*` / `gray-*` / `zinc-*` / `neutral-*`）。
- **物理按压与阻尼微动效**：所有可点击控件统一使用 `.spring-press` / `.apple-btn*`，卡片悬停使用 `.spring-hover`，并尊重 `prefers-reduced-motion`。
- **无打断式反馈**：严禁调用浏览器原生 `alert()`、`confirm()`、`prompt()`，一律使用全局 `useFeedback()`。

---

## 2. 语义色彩 Token（单一真相源）

所有色值定义在 [`tailwind.config.js`](./tailwind.config.js) 与 [`src/assets/main.css`](./src/assets/main.css)：

| 角色 | 允许使用的 Tailwind 类 | 禁止替代写法 |
|---|---|---|
| 主强调色（行动/激活/链接） | `apple-blue` / `apple-blue-hover` / `apple-blue-subtle` | 禁止手写 `#0071e3` 或混用 `sky-*` |
| 主文字 / 标题 | `text-apple-gray-900`、`text-apple-gray-800` | 禁止 `text-slate-900`、`text-gray-900` |
| 次级文字 / 正文说明 | `text-apple-gray-600`、`text-apple-gray-500` | 禁止 `text-slate-600`、`text-gray-500` |
| 弱化辅助文字 / 占位符 | `text-apple-gray-400` | 禁止 `text-slate-400`、`text-gray-400` |
| 浅色容器底色 / 悬停反馈 | `bg-apple-gray-50`、`bg-apple-gray-100`、`bg-black/[0.025]`、`hover:bg-black/[0.04]` | 禁止 `bg-slate-50`、`bg-gray-50` |
| 分割线与细边框 | `border-black/[0.06]`、`border-black/[0.08]`、`border-apple-gray-200` | 禁止 `border-slate-200`、`border-gray-200` |
| 语义状态色 | `apple-green`（成功/掌握）、`apple-orange`（预警/重点）、`apple-red`（错题/危险）、`apple-purple`/`apple-indigo`（导图/解析） | 状态浅底使用 `bg-emerald-50` / `bg-amber-50` / `bg-red-50` / `bg-indigo-50` 等语义柔色 |

---

## 3. 表面层级规范（L0 – L3）

| 层级 | 用途 | 标准实现 |
|---|---|---|
| **L0 画布底色** | 全局工作台背景 | `bg-[#F5F5F7]`（已在 `App.vue` 定义） |
| **L1 一级主卡片** | 列表项、详情区、统计区、筛选容器 | `<GlassCard>`（自动具备 `.glass-card`、圆角 `rounded-2xl` 与顶边高光线） |
| **L2 卡片内子面板** | 卡片内部嵌套的公式框、反思区、折叠预览区 | `bg-black/[0.025] border border-black/[0.05] rounded-xl` 或 `bg-white/75 border border-black/[0.06] rounded-xl` |
| **L3 浮层与模态窗** | 弹窗、灯箱、确认框、Toast | `<AppModal>`、`<ImageLightbox>`、`AppFeedbackHost`（复用 `.glass-modal` 与 `backdrop-blur-md`） |

---

## 4. 受控 UI 原语库（Primitives-First）

编写新页面或拆分视图时，**优先从以下标准原语组合**，不要重复手写按钮、弹窗、遮罩、灯箱、空态或分页栏：

### 4.1 按钮 `<AppButton>`（`@/components/common/AppButton.vue`）
```vue
<AppButton variant="primary" size="md" :loading="saving" @click="handleSave">
  保存更改
</AppButton>
<AppButton variant="secondary" size="sm" @click="reset">重置</AppButton>
<AppButton variant="danger" size="sm" @click="handleDelete">删除</AppButton>
<AppButton variant="ghost" size="xs">取消</AppButton>
<AppButton variant="pill" size="xs">快速预览</AppButton>
```
- `variant`: `'primary' | 'secondary' | 'ghost' | 'danger' | 'pill'`
- `size`: `'xs' | 'sm' | 'md'`

### 4.2 卡片 `<GlassCard>` & 标签 `<BadgeTag>`
- 页面模块一律包在 `<GlassCard padding="sm | md | lg" :hoverable="true|false">` 中。
- 徽章统一使用 `<BadgeTag variant="blue | green | orange | red | purple | indigo | gray" size="xs | sm | md">`。

### 4.3 模态框 `<AppModal>`（`@/components/common/AppModal.vue`）
```vue
<AppModal v-model="open" title="新建思维导图" subtitle="基于章节快速生成或空白创建" max-width="lg">
  <!-- 表单内容 -->
  <template #footer>
    <AppButton variant="secondary" size="sm" @click="open = false">取消</AppButton>
    <AppButton variant="primary" size="sm" :loading="submitting" @click="submit">确认创建</AppButton>
  </template>
</AppModal>
```
- 自动处理 `<Teleport to="body">`、`ESC` 关闭、遮罩点击关闭与苹果弹簧动画。

### 4.4 大图灯箱 `<ImageLightbox>` + `useImageLightbox()`
```ts
const lightbox = useImageLightbox()
// 打开灯箱：
lightbox.open(imageUrl, '错题原图')
```
```vue
<ImageLightbox :lightbox="lightbox" />
```
- 内置缩放、滚轮缩放、单击 1:1 / 1.75x 切换、90° 顺时针旋转、复位、原图新标签页打开及 `ESC`/`+`/`-` 快捷键。

### 4.5 页头 `<PageHeader>`、空态 `<EmptyState>`、分页 `<PaginationBar>`
- 页面顶部统一使用 `<PageHeader title="..." subtitle="...">` 与 `#actions` 插槽。
- 空数据状态统一使用 `<EmptyState icon="📝" title="..." description="...">`。
- 列表底部分页统一使用 `<PaginationBar :page="page" :total-pages="totalPages" :total="total" @change="goPage" />`。

### 4.6 全局反馈 `useFeedback()`（Toast & 确认框）
```ts
import { useFeedback } from '@/composables/useFeedback'

const { toast, confirmDialog } = useFeedback()

// 轻量提示
toast.success('已保存至云端')
toast.error('保存失败，请重试')
toast.warning('请先填写标题')
toast.info('已同步最新数据')

// 异步确认弹窗（替代 window.confirm）
const confirmed = await confirmDialog({
  title: '确认删除该思维导图？',
  message: '删除后该专题导图将移入回收站，可在回收站中找回。',
  confirmText: '确认删除',
  cancelText: '取消',
  danger: true,
})
if (!confirmed) return
```

### 4.7 表单与分段控件（CSS 原子类）
统一使用 [`src/assets/main.css`](./src/assets/main.css) 预置类，保证 36px 像素级高度对齐：
- 输入框：`.apple-input`（搜索框追加 `.apple-input-search`）
- 下拉框：`.apple-select`
- 分段器：`.apple-segmented-container` > `.apple-segmented-btn` / `.apple-segmented-btn-active` + `.apple-segmented-badge`

---

## 5. 严格禁用清单与自动化门禁

以下反模式将由 [`scripts/check-style-guard.mjs`](./scripts/check-style-guard.mjs)（`npm run check:style`）及 GitHub Actions CI 自动拦截：

1. **Error（阻断 CI）**：在 `src/views/**` 与 `src/components/**` 中调用浏览器原生 `alert(`、`confirm(`、`prompt(`（含 `window.*`）。
2. **Error（阻断 CI）**：在 `src/views/**` 与 `src/components/**` 中使用非设计系统灰阶类名（`slate-*`、`gray-*`、`zinc-*`、`neutral-*` 的 `text/bg/border/ring`）。
3. **Warning（超阈值告警）**：单个视图文件（`src/views/*.vue`）超过 **600 行**时输出拆分提醒，推动按子组件 + `composables/` 保持模块精简。

本地验证命令：
```bash
cd frontend
npm test
npm run check:style
npm run build
```
