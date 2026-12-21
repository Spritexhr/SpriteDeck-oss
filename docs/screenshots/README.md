# 界面演示截图说明

本目录存放 `README.md` 展示使用的演示截图（`1440×900` @2× Retina，浅色主题）。

> [!IMPORTANT]
> 所有对外发布的截图**必须仅使用 `python manage.py seed_demo` 生成的原创示例数据**进行截取，严禁出现任何真实真题、出版教辅内容、个人账号邮箱、真实 Token 或私有域名。

## 已收录截图

| 文件名 | 对应界面 | 展示内容 |
| :--- | :--- | :--- |
| `mindmap.png` | 交互式思维导图 (`/mindmap`) | 四分支彩虹导图、居中块级 LaTeX 公式与错题节点联动徽标 |
| `mcp-workflow.png` | AI / MCP 协作工作流 | 实机调用 `/mcp`（`django_query` / `django_check_quality -> PASS` / `django_mindmap_get`）与导图联动预览 |
| `dashboard.png` | 仪表盘总览 (`/`) | 倒计时进度条、番茄钟、示例科目统计与待攻克错题卡片 |
| `mistakes.png` | 错题复盘工坊 (`/mistakes`) | 错因标签、掌握度星级与展开后的分步 LaTeX 解析和避坑心得 |
| `questions.png` | 题库浏览 (`/questions`) | 多维筛选栏与 5 道原创数学/工科示例题的离线 KaTeX 渲染 |

如需重新截取，请先运行 `python manage.py seed_demo --reset` 初始化干净示例库后再截图覆盖。
