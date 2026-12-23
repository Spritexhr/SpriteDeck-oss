---
name: mindmap-synthesizer
description: 通用学科考点与错题联动思维导图构建示例技能。基于 轻灵题库 SpriteDeck MCP 从数据库读取章节、考点、题目与错题，采用四维结构化模型生成公式原生渲染的思维导图并执行全树 LaTeX 质检。
---

# 通用考点与错题联动思维导图构建技能（示例）

当用户希望基于数据库中的已有章节、考点、题目与错题记录，生成适合复习攻坚的交互式思维导图（`MindMap`）时，可参考本通用技能。

> **核心原则**：
> 1. **数据溯源**：先用 MCP 查询目标科目的真实章节、考点 ID 与错题 ID，避免凭空编造数据库 ID。
> 2. **四维结构**：建议按「壹·核心定义与基础指标 → 贰·核心机理与性质定理 → 叁·变形规律与参数分析 → 肆·易错陷阱与错题复盘」四层组织节点。
> 3. **严禁裸写公式**：节点文本中的所有变量、上下标与方程必须使用标准 `$...$` 或独立居中 `$$...$$`，避免裸写 `t_1`、`x^2`、`d_cr` 等形式。
> 4. **MCP 唯一通道**：统一通过 `django_query`、`django_mindmap_manage`、`django_mindmap_get` 与 `django_check_quality` 完成操作。

---

## 执行流水线

### 1. 查询目标科目、章节与考点

```python
# 查询科目
django_query(
    model_name="Subject",
    filters={"name__icontains": "工程数学基础"},
    fields=["id", "name", "code"],
    limit=5,
)

# 查询章节
django_query(
    model_name="Chapter",
    filters={"subject_id": <SUBJECT_ID>},
    fields=["id", "name", "order", "parent_id"],
    order_by=["order"],
    limit=20,
)

# 查询核心考点
django_query(
    model_name="KnowledgePoint",
    filters={"chapter__subject_id": <SUBJECT_ID>},
    fields=["id", "name", "chapter_id", "importance", "frequency"],
    order_by=["-frequency", "-importance"],
    limit=20,
)
```

### 2. 查询待挂接的错题 ID

```python
django_query(
    model_name="MistakeRecord",
    filters={"subject_id": <SUBJECT_ID>, "is_resolved": False},
    fields=["id", "error_reason_type", "mastery_level", "is_starred"],
    limit=20,
)
```

### 3. 装配 `structure_data` 树结构

每个节点遵循以下规范：

```json
{
  "data": {
    "text": "泰勒展开与高阶无穷小：\n$$\\mathrm{e}^{u} = 1 + u + \\frac{u^2}{2!} + o(u^2)$$",
    "uid": "node-kp-taylor",
    "node_type": "knowledge_point",
    "db_id": 1,
    "expand": true,
    "mistake_ids": [1],
    "tag": ["示例考点", "⭐5"]
  },
  "children": []
}
```

### 4. 创建或更新思维导图

```python
django_mindmap_manage(
    action="create",
    title="工程数学基础（示例）：专题复习导图",
    subject="工程数学基础（示例）",
    init_mode="blank",
    structure_data=<TREE_JSON>,
)
```

### 5. 紧凑验证与全树 LaTeX 质检

```python
# 1. 验证层级结构
django_mindmap_get(map_id=<MAP_ID>, compact=True)

# 2. 全树扫描未闭合定界符与裸写公式
django_check_quality(model_name="MindMap", id=<MAP_ID>)
```

若检出 `WARN` 节点，按返回的 `uid` 将裸公式改为标准 `$...$` / `$$...$$`，再调用 `django_mindmap_manage(action="update", map_id=<MAP_ID>, structure_data=...)` 原地修复直至 `PASS`。
