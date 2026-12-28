# 界面演示截图说明

本目录存放 `README.md` 展示使用的演示截图（`1440×900`，暖纸编辑部 v3 浅色主题）。

> [!IMPORTANT]
> 所有对外发布的截图**必须仅使用 `python manage.py seed_demo` 生成的原创示例数据**进行截取，严禁出现任何真实真题、出版教辅内容、个人账号邮箱、真实 Token 或私有域名。

## 已收录截图

| 文件名 | 对应界面 | 展示内容 |
| :--- | :--- | :--- |
| `dashboard.png` | 学习总览 (`/`) | 倒计时进度条、本周节奏、已插卡带、今日专注与带公式待复盘错题列表 |
| `cartridges.png` | 卡带中心 (`/cartridges`) | 单用户精简版卡带工坊、原创示范卡带（`v1.0.0`）与右侧详情抽屉（支持 `.spritedeck` 导入/导出） |
| `mindmap.png` | 交互式思维导图 (`/mindmap`) | 四分支暖调导图、居中块级 LaTeX 公式与错题节点联动徽标 |
| `sparks.png` | 学科笔记 (`/sparks`) | 单栏文章阅读器、Markdown / LaTeX 排版与考点/错题/题目多维绑定展示 |
| `mistakes.png` | 错题本 (`/mistakes`) | 错因标签、掌握度星级与展开后的分步 LaTeX 参考答案、解析和避坑警示 |
| `questions.png` | 题库试卷 (`/questions`) | 原创示例卷与单选/填空/矩阵/证明题型的离线 KaTeX 渲染和交互选项 |
| `mcp-workflow.png` | AI / MCP 协作工作流 | 实机协议流程展示（`django_query` / `django_check_quality -> PASS` / `django_cartridge_manage -> export_archive`）与导图联动预览 |

如需重新截取，请先在独立干净的数据库上运行 `python manage.py seed_demo` 后再截图覆盖。
