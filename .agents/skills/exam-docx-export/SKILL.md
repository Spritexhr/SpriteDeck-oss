---
name: exam-docx-export
description: 通用题库 AI 侧高质量排版与 Markdown / Word (.docx) 复习讲义生成指南。通过 MCP 查询题库内容后，在客户端侧完成公式净化、下划线填空隔离、括号规范化与自适应留白，输出零告警的打印级讲义。
---

# 题库 Markdown / Word 复习讲义 AI 排版技能（示例）

> **开源版架构说明**：本开源版已移除服务端自带的 `pandoc` 导出模块以保持轻量化。需要打印版练习卷或解析讲义时，推荐由 AI 客户端通过 `django_query` / `django_get_detail` 读取题目数据，按以下规则直接输出排版洁净的 Markdown（或由用户本地 Pandoc 转换为 Word `.docx` / PDF）。

---

## 核心解决的排版痛点

1. **填空下划线嵌套陷阱**：连续下划线残留在 `$...$` 内部时，Pandoc 的 `texmath` 引擎会将其判定为未闭合多重下标导致公式降级。需先用占位符 `PANDOCBLANKTOKEN` 替换，将下划线剥离到 `$...$` 外部（如 `$f(x) =$ ________。`）。
2. **选择题括号规范化**：将 `（\quad）` / `()` 等统一规范为全角 `（　　）`，并剥离到公式外部。
3. **公式边界空格与标点**：去除 `$ x $` 首尾多余空格，并将末尾句点/逗号移到公式外部。
4. **自适应留白**：练习卷模式下，客观题预留 4 行答题空白，主观计算/证明大题预留 18 行空白，便于双面打印。

---

## 执行协议（通过 MCP 拉取并排版）

```python
# 1. 查询目标科目与章节题目数量
django_query(
    model_name="ExamQuestion",
    filters={"subject__name": "工程数学基础（示例）", "chapter__name__contains": "微积分"},
    aggregates={"total": "count:id"},
    limit=1,
)

# 2. 分页投影拉取题目（limit 最大 20）
django_query(
    model_name="ExamQuestion",
    filters={"subject__name": "工程数学基础（示例）", "chapter__name__contains": "微积分"},
    fields=["id", "question_number", "question_type", "content", "options", "answer", "analysis"],
    limit=20,
)

# 3. 完整字段按 ID 拉取
django_get_detail(model_name="ExamQuestion", id=<QUESTION_ID>)

# 4. 如有排版疑虑先做质检，有问题用 django_mutate 原地修复
django_check_quality(model_name="ExamQuestion", id=<QUESTION_ID>)
```

---

## 推荐公式净化函数（Python）

```python
import re


def clean_stem_for_pandoc(text: str) -> str:
    if not text:
        return ""
    t = text.strip()
    BLANK_TOKEN = "PANDOCBLANKTOKEN"

    t = re.sub(r"_{3,}", BLANK_TOKEN, t)
    t = re.sub(r"\\underline\{(?:[^{}]|\{[^{}]*\})*\}", BLANK_TOKEN, t)

    t = re.sub(r"[（\(]\s*\\q?quad\s*[）\)]", "（　　）", t)
    t = re.sub(r"[（\(]\s{2,}[）\)]", "（　　）", t)
    t = re.sub(r"[（\(]\s*[）\)]", "（　　）", t)

    def process_math(m):
        c = m.group(1).strip()
        if c == BLANK_TOKEN:
            return BLANK_TOKEN
        if BLANK_TOKEN in c:
            c = re.sub(r"[\.。,，]\s*$", "", c).strip()
            if c.endswith(BLANK_TOKEN):
                prefix = c[:-len(BLANK_TOKEN)].rstrip()
                return f"${prefix}$ {BLANK_TOKEN}"
            c = c.replace(BLANK_TOKEN, r"\text{________}")
            return f"${c}$"

        choice_paren = "（　　）"
        if c.endswith(choice_paren):
            prefix = c[:-len(choice_paren)].rstrip()
            return f"${prefix}$（　　）"

        punc = ""
        if c.endswith(".") and not c.endswith("..."):
            c = c[:-1].strip()
            punc = "。"
        elif c.endswith("。"):
            c = c[:-1].strip()
            punc = "。"
        elif c.endswith("，") or c.endswith(","):
            c = c[:-1].strip()
            punc = "，"

        return f"${c}${punc}"

    t = re.sub(r"\$([^\$\n]+?)\$", process_math, t)
    t = re.sub(rf"\$([^$\n]+?)\$\s*=\s*{BLANK_TOKEN}", rf"$\1 =$ {BLANK_TOKEN}", t)
    t = t.replace(BLANK_TOKEN, "________")
    t = re.sub(r"________\s*[\.。,，]?\s*$", "________。", t)
    t = re.sub(r"([。！？\?])+", r"\1", t)
    if not t.endswith(("。", "！", "？", "）", "）.", "）。", "：")):
        t = t[:-1] + "。" if t.endswith(".") else t + "。"
    return t
```

---

## 导出前静态断言

1. 公式内部无连续下划线：`re.findall(r"\$([^\$\n]+?)\$", markdown)` 的每一项均不含 `________`；
2. 公式首尾无多余空格；
3. `$` 定界符成对闭合：`markdown.count("$") % 2 == 0`（排除转义 `\$`）。

## 可选本地转换（Pandoc）

```bash
pandoc handout.md -o handout.docx
```
