---
name: exam-paper-intake
description: 通用试卷数字化与 MCP 批量入库示例技能（学科无关）。支持多模态 LaTeX OCR 提取、题型识别、大题小问拆解、自适应紧凑切图 (Tight BBox)、按试卷类别与卷次精确归档，并通过 轻灵题库 SpriteDeck MCP 完成质检与原地自愈。
---

# 通用试卷数字化与批量入库技能（示例）

当用户提供自有或合法授权的试卷扫描件/图片，并希望将其结构化录入 轻灵题库 SpriteDeck 题库（`ExamQuestion`）时，可参考本通用流程。

> **核心原则**：
> 1. **学科无关，认卷不混淆**：始终使用 `(subject, paper_category, paper_sequence)` 或 `paper_id` 精确定位一张试卷，不要仅凭 `subject + year` 区分真题与模拟卷。
> 2. **规范 LaTeX 排版**：行内公式使用 `$...$`（首尾无多余空格），独立公式使用 `$$...$$`；填空下划线必须放在公式外部（如 `$f(x) =$ ________`）。
> 3. **先通过 MCP 探测真实结构**：不确定字段名时先调用 `django_describe_model(model_name="ExamQuestion")`，避免臆测字段。
> 4. **零 Token 图片上传**：多图与 `.zip` 切图包优先走短期上传会话或 `POST /uploads`，不要向远程 MCP 传本机绝对磁盘路径。
> 5. **闭环质检与原地自愈**：入库完成后必须调用 `django_check_quality` 核验公式完整性，发现缺陷用 `django_mutate` 原地修复。

---

## 执行流程

### 1. 图片上传与引用获取（三选一）

1. **短期票据网页 / ZIP 上传（推荐）**：调用 `django_create_upload_session` 生成 30 分钟上传链接，用户拖入切图后调用 `django_inspect_upload_session(ticket_id)` 获取 `upload://<ticket>/<file_id>`。
2. **HTTP Multipart 直传（适合 CLI / IDE）**：
   ```bash
   curl -X POST \
     -H "Authorization: Bearer ${MCP_AUTH_TOKEN}" \
     -F "files=@q01.png" \
     "http://127.0.0.1:48084/uploads"
   ```
3. **Base64 Data URI（单张小图兜底）**：使用 `data:image/png;base64,...`。

如需在本地将整页扫描图裁切为单题切片，可使用同目录通用工具 [`scripts/crop_tight.py`](scripts/crop_tight.py)（基于 `0~1000` 归一化坐标自动收紧暗像素边界）：

```bash
python .agents/skills/exam-paper-intake/scripts/crop_tight.py \
  --input page_01.png \
  --output q01.png \
  --box 120 60 360 940
```

### 2. 结构化题目提取（示例 Schema）

> 以下为完全原创的示例数据结构（对应 `工程数学基础（示例）`），实际录入时请替换为你的目标科目与题目：

```json
{
  "subject": "工程数学基础（示例）",
  "paper_category": "原创教学示例卷",
  "paper_sequence": "示例卷一",
  "questions": [
    {
      "question_number": "1",
      "question_type": "CHOICE",
      "score": 5.0,
      "difficulty": 2,
      "chapter": "第一章 微积分与极限分析",
      "knowledge_point": "等价无穷小与泰勒展开求极限",
      "content": "当 $x \\to 0$ 时，若函数 $f(x) = \\mathrm{e}^{2x} - 1 - 2x - ax^2$ 是比 $x^2$ 高阶的无穷小，则常数 $a$ 的值为（　　）。",
      "options": {
        "A": "$1$",
        "B": "$2$",
        "C": "$\\frac{1}{2}$",
        "D": "$4$"
      },
      "sub_questions": [],
      "truncation_type": "NONE",
      "raw_image": "upload://<ticket>/<file_id>",
      "answer": "B",
      "analysis": "利用麦克劳林展开 $\\mathrm{e}^{2x} = 1 + 2x + 2x^2 + o(x^2)$，令二次项系数 $2 - a = 0$ 得 $a = 2$。",
      "trap_analysis": "注意内层系数 $2$ 平方后除以 $2!$ 得 $2$。"
    }
  ]
}
```

### 3. 调用 MCP 批量入库

调用 `django_intake_exam_paper` 写入上述结构化数据（确保凭证放在连接头 `Authorization: Bearer ${env:MCP_AUTH_TOKEN}` 中，不要写入参数）。

### 4. 极低 Token 校验与自愈修复

```python
# 1. 字段投影核验入库结果
django_query(
    model_name="ExamQuestion",
    filters={
        "subject__name": "工程数学基础（示例）",
        "paper_category": "原创教学示例卷",
        "paper_sequence": "示例卷一",
    },
    fields=["id", "question_number", "question_type", "score", "chapter_name", "raw_image"],
    limit=20,
)

# 2. 对目标题目执行 LaTeX 排版质检
django_check_quality(model_name="ExamQuestion", id=<QUESTION_ID>)

# 3. 如发现格式问题，原地原子化修复
django_mutate(
    action="update",
    model_name="ExamQuestion",
    id=<QUESTION_ID>,
    data={"content": "<修复后的规范 LaTeX 题干>"},
)
```

### 5. 输出入库汇报

汇报包含：科目与试卷信息、入库题数与题型分布、关联章节与考点、图片绑定状态、以及 Django Admin 直达路径 `/admin/questions/examquestion/`。
