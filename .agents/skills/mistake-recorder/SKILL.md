---
name: mistake-recorder
description: 通用错题智能整理与 MCP 入库示例技能。保留完整拍照幅面与手写笔记（支持方向旋转摆正）、LaTeX 公式 OCR 提取、考点归类、错因根因分析与避坑指南生成，并通过 轻灵题库 SpriteDeck MCP 入库与闭环质检。
---

# 错题智能整理与入库技能（示例）

当用户发送错题截图、拍照或文字并希望归档到 轻灵题库 SpriteDeck 错题库（`MistakeRecord`）时，请按以下通用流程执行。

> **核心原则**：
> 1. **优先确认关键复盘维度**：若用户只发题干未说明卡点，先简短追问错因类型（概念模糊 / 计算失误 / 掉入陷阱 / 缺乏突破口 / 审题疏忽）、所属科目与自定义错题本名称。
> 2. **默认仅入错题库**：仅当用户明确要求同时沉淀为题库题目时，才开启 `dual_write_exam=True`。
> 3. **保留完整拍照幅面（不强制裁切）**：保留手写演算与批注信息；仅在照片倾斜/倒置时使用 `rotate` 参数（90 / 180 / 270）或本地 [`scripts/process_image.py`](scripts/process_image.py) 摆正方向。
> 4. **仅通过 MCP 通道写入**：认证凭证一律置于连接头 `Authorization: Bearer ${env:MCP_AUTH_TOKEN}` 或 OAuth 2.1 会话中，切勿将 Token 写入工具参数。

---

## 执行流程

### 步骤 1：关键信息对齐

- **错误根因分类 (`error_reason_type`)**：`CONCEPT`（概念模糊）、`CALCULATION`（计算失误）、`TRAP`（命题陷阱）、`METHOD`（缺乏突破口）、`READING`（审题疏忽）、`TIME`（时间不足）、`OTHER`（其他）。
- **所属科目与错题来源**：支持任意自定义私有错题本名称（例如 `原创示例错题本`、`课程课后习题集`、`阶段测试错题本`）。

### 步骤 2：多模态 OCR 与 LaTeX 规范化

- 行内公式用 `$...$`（首尾无多余空格），独立居中公式用 `$$...$$`；
- 填空下划线放到公式外部（如 `$f(x) =$ ________`）；
- 选择题括号统一使用全角 `（　　）`；
- 如有大题小问，结构化为 `sub_questions` 列表。

### 步骤 3：图片上传通道（按优先级）

1. **首选（零 Token）**：调用 `django_create_upload_session` 获取短期上传链接，或使用 `Authorization: Bearer` 向 `POST /uploads` 直传，获得 `upload://<ticket>/<file_id>`；
2. **兜底（单张小图）**：转为 `data:image/jpeg;base64,...` Data URI；
3. **可选本地预处理**：如需提前旋转方向，可运行：
   ```bash
   python .agents/skills/mistake-recorder/scripts/process_image.py \
     --input photo.jpg --output photo_rotated.jpg --rotation 90
   ```

### 步骤 4：调用 MCP 入库

```python
django_intake_mistake(
    payload={
        "subject_name": "工程数学基础（示例）",
        "source": "原创示例错题本",
        "chapter_name": "第一章 微积分与极限分析",
        "knowledge_points": ["等价无穷小与泰勒展开求极限"],
        "question_type": "CHOICE",
        "score": 5.0,
        "difficulty": 2,
        "content": "当 $x \\to 0$ 时，若 $f(x) = \\mathrm{e}^{2x} - 1 - 2x - ax^2$ 是比 $x^2$ 高阶的无穷小，则 $a$ 的值为（　　）。",
        "answer": "B ($a = 2$)",
        "analysis": "展开 $\\mathrm{e}^{2x} = 1 + 2x + 2x^2 + o(x^2)$，匹配二次项系数得 $a = 2$。",
        "trap_analysis": "复合展开时容易忘记把内层系数 $2$ 一并平方。",
        "error_reason_type": "TRAP",
        "my_mistake_detail": "误将二阶项写成 $x^2$。",
        "takeaway_notes": "先写标准展开模板，再整体代入 $u = 2x$。",
        "mastery_level": 0,
        "is_starred": True,
        "with_exam": False,
    },
    image_path="upload://<ticket>/<file_id>",
    rotate=None,
    dual_write_exam=False,
)
```

### 步骤 5：质检与图片核验闭环

1. **排版质检**：调用 `django_check_quality(model_name="MistakeRecord", id=<MISTAKE_ID>)`；
2. **图片核验**：调用 `django_get_detail(model_name="MistakeRecord", id=<MISTAKE_ID>, fields=["id", "custom_image"])`，确认 `custom_image` 非空（如含图录入）；
3. **原地修复**：若发现排版或漏图问题，直接调用 `django_mutate(action="update", model_name="MistakeRecord", id=<MISTAKE_ID>, data={...})` 原地自愈，无需重录。

### 步骤 6：输出复盘卡片

包含：错题 ID、所属科目与错题本、规范渲染的题干与解析、错误根因与避坑要诀、初始掌握度星级，以及后台直达路径 `/admin/mistakes/mistakerecord/<id>/change/`。
