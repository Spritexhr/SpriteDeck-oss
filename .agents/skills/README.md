# AI Skill 示例集（轻灵题库 SpriteDeck MCP）

本目录提供一套通用、学科无关、**不含任何私有 Token、真实真题或商业教辅信息**的 AI Skill 示例，供 Cursor、Claude Code、Antigravity 等支持 MCP 的客户端复用。

## Skill 清单

| Skill 目录 | 适用场景 | 依赖的核心 MCP 工具 |
| :--- | :--- | :--- |
| [`exam-paper-intake/`](exam-paper-intake/SKILL.md) | 通用试卷数字化、自适应切图（附 `scripts/crop_tight.py`）、批量入库与质检闭环 | `django_create_upload_session`、`django_inspect_upload_session`、`django_intake_exam_paper`、`django_check_quality`、`django_mutate` |
| [`mistake-recorder/`](mistake-recorder/SKILL.md) | 错题拍照保留全幅（附 `scripts/process_image.py` 旋转校正）、LaTeX OCR、错因复盘与入库 | `django_create_upload_session`、`django_intake_mistake`、`django_check_quality`、`django_get_detail`、`django_mutate` |
| [`mindmap-synthesizer/`](mindmap-synthesizer/SKILL.md) | 基于已有题库与错题按“四维认知模型”构建公式原生渲染的思维导图 | `django_query`、`django_mindmap_manage`、`django_mindmap_get`、`django_check_quality` |
| [`exam-docx-export/`](exam-docx-export/SKILL.md) | AI 侧拉取题库并执行公式/下划线/括号净化，生成兼容 Pandoc 转 Word 的复习讲义 | `django_query`、`django_get_detail`、`django_check_quality`、`django_mutate` |

## 接入与安全准则

1. **禁止在 Skill 中硬编码密钥**：MCP 认证一律通过客户端连接头 `Authorization: Bearer ${env:MCP_AUTH_TOKEN}` 或 OAuth 2.1（PKCE）完成，切勿将任何 Token 或密码写入 Skill、Prompt 或工具参数。
2. **优先使用零 Token 传图通道**：多图或 `.zip` 切图包优先走 `django_create_upload_session` 或 `POST /uploads` 获取 `upload://<ticket>/<file_id>` 短引用；单张小图可兜底使用 Base64 Data URI。
3. **以 `seed_demo` 为示例基线**：本目录所有示例命令与查询均以原创示例科目 `工程数学基础（示例）` 为演示对象；接入你自己的学科时，替换 `subject`、`paper_category` 与 `paper_sequence` 即可。
4. **先质检再交付**：录入题目、错题或思维导图后，务必调用 `django_check_quality` 检查 LaTeX 定界符与裸公式，有问题用 `django_mutate` 原地原子修复。
