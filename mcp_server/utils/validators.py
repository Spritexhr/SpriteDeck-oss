# -*- coding: utf-8 -*-
"""
公式语法与排版质量检测验证器
"""
import re
from typing import Any, Dict, List

# 匹配已有合法 LaTeX 定界符与行内代码，供剥离后扫描残余裸公式使用
_EXISTING_MATH_OR_CODE_RE = re.compile(
    r"(?<!\\)\$\$[\s\S]+?(?<!\\)\$\$"
    r"|\\\[[\s\S]+?\\\]"
    r"|\\\([\s\S]+?\\\)"
    r"|(?<!\\)\$(?:\\\$|[^\$\n]|\n(?!\n))+?(?<!\\)\$"
    r"|`[^`\n]+?`"
    r"|https?://[^\s)）\]】]+"
)

# 裸写上下标特征（如 q_L、Δt_总、r_{i+1}、d_cr、Re^0.8），排除 3+ 位小写编程 snake_case
_BARE_SUB_SUP_RE = re.compile(
    r"(?<![A-Za-z0-9_])"
    r"(?:[A-Za-zα-ωΑ-ΩΔλταεηθμνπρσφω]{1,2}|Re|Nu|Pr|Gr|Sc|Sh|Pe|St|Bi|Fo|Eu|Fr|Le)"
    r"(?:_(?:\{[^{}]+\}|[A-Za-z0-9\u4e00-\u9fa5]{1,4})|\^(?:\{[^{}]+\}|-?[0-9]+(?:\.[0-9]+)?))"
)

# 裸写求和/比例/微分/复杂斜杠方程特征
_BARE_EQUATION_RE = re.compile(
    r"(?:Σ\s*[\(\[]|∝|(?<![A-Za-z])d[A-Za-z]\s*/\s*d[A-Za-z](?![A-Za-z])"
    r"|[A-Za-zα-ωΑ-ΩΔλταε][A-Za-z0-9_{}\u4e00-\u9fa5]*\s*=\s*[^\n，。；;]{2,}/[^\n，。；;]+)"
)


def inspect_latex_quality(text: str) -> List[str]:
    """检查 LaTeX 公式格式与排版规范，输出问题列表"""
    issues = []
    if not text:
        return issues

    clean_text = text.replace(r"\$", "")
    dollar_count = clean_text.count("$")
    if dollar_count % 2 != 0:
        issues.append(f"LaTeX 行内/块级公式符号 '$' 未闭合 (总计出现 {dollar_count} 个)")

    math_chunks = re.findall(r"(?<!\$)\$(?!\$)([^\$\n]+?)(?<!\$)\$(?!\$)", text)
    for idx, c in enumerate(math_chunks):
        if "__" in c:
            issues.append(f"第 {idx+1} 个公式内部检测到连续下划线 (可能导致Pandoc解析异常): '${c[:30]}...'")
        if c.startswith(" ") or c.endswith(" "):
            issues.append(f"第 {idx+1} 个公式首尾存在多余空格: '${c}'")
        if c.endswith("（　　）") or c.endswith("()") or c.endswith("（）"):
            issues.append(f"选择题括号混入第 {idx+1} 个公式内部末尾: '${c}'")

    if "\x0c" in text:
        issues.append("检测到换页符 '\\x0c'，可能由未双反斜杠转义的 '\\f' 或 '\\theta' 引起")

    return issues


def detect_bare_formula_issues(text: str) -> List[str]:
    """检测思维导图节点文本中未加 $...$ / $$...$$ 定界符的裸工程公式"""
    if not text or not isinstance(text, str):
        return []

    stripped = _EXISTING_MATH_OR_CODE_RE.sub(" ", text)
    issues: List[str] = []

    sub_matches = [m.group(0) for m in _BARE_SUB_SUP_RE.finditer(stripped)]
    if sub_matches:
        samples = "、".join(dict.fromkeys(sub_matches[:4]))
        issues.append(f"检测到未加 $...$ 的裸写上下标公式片段（例如: {samples}），请改用规范 LaTeX")

    eq_matches = [m.group(0).strip() for m in _BARE_EQUATION_RE.finditer(stripped)]
    if eq_matches:
        sample = eq_matches[0][:40]
        issues.append(f"检测到未加 $...$/$$...$$ 的裸写方程/算子（例如: '{sample}'），复杂主方程建议改为居中块级 $$...$$")

    return issues


def inspect_mindmap_latex_quality(structure_data: Any) -> List[Dict[str, Any]]:
    """递归扫描思维导图整棵树，检出 LaTeX 语法错误与未包裹定界符的裸公式节点"""
    findings: List[Dict[str, Any]] = []

    def walk(node: Any, path: str) -> None:
        if not isinstance(node, dict):
            return
        data = node.get("data") if isinstance(node.get("data"), dict) else {}
        text = data.get("text")
        if text is None:
            text = node.get("text")
        if isinstance(text, str) and text.strip():
            node_issues = inspect_latex_quality(text) + detect_bare_formula_issues(text)
            if node_issues:
                findings.append(
                    {
                        "uid": data.get("uid") or node.get("uid") or path,
                        "preview": text.strip()[:60],
                        "issues": node_issues,
                    }
                )
        children = node.get("children")
        if isinstance(children, list):
            for idx, child in enumerate(children):
                walk(child, f"{path}.children[{idx}]")

    walk(structure_data, "root")
    return findings

