# -*- coding: utf-8 -*-
"""
考研英语一（2000–2025年）真题数字化与结构化批量入库服务
支持：
- 无外部依赖解析 YAML front matter 与题块 Markdown 语法
- 学科、两级树状章节与 9 大题型规范对齐
- 折叠式双模题干排版引擎 (HTML5 details/summary 原生折叠)
- 作文原题插图 (PNG/SVG/双图) 自动迁移至媒体库
- 自动消除货币 $ 导致的 LaTeX/MathJax 干扰与 clean() 校验冲突
- 自动同步历年考点考频，归档标准 JSON 数据集
"""

import os
import re
import json
import shutil
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple

from django.conf import settings
from django.db import transaction
from exams.models import Subject, Chapter, KnowledgePoint, ExamQuestion
from apps.curriculum.models import SubjectQuestionType


def escape_currency_dollars(text: str) -> str:
    """
    将英语文本中的货币美元符号（如 $20, $35,000）转义为 \\$，
    避免前端 MathJax / KaTeX 误判定为 LaTeX 数学公式定界符，
    同时确保通过 ExamQuestion.clean() 的单美元符号闭合校验。
    """
    if not text:
        return ""
    # 对未转义的 $ 进行转义
    return re.sub(r"(?<!\\)\$", r"\\$", text)


def setup_english_curriculum_system() -> Tuple[Subject, Dict[str, Chapter], Dict[str, SubjectQuestionType]]:
    """
    初始化并规范对齐考研英语一课程大纲与题型体系：
    1. 确保 Subject('考研英语1', code='english1') 存在
    2. 规范对齐两级章节树：
       - 一级：第一部分 英语知识运用 (完形填空) (order 10)
       - 一级：第二部分 阅读理解 (order 20)
         - 二级：Part A 传统阅读 (order 10)
         - 二级：Part B 新题型 (order 20)
         - 二级：Part C 英译汉 (order 30)
       - 一级：第三部分 写作 (order 30)
         - 二级：Part A 应用文写作 (小作文) (order 10)
         - 二级：Part B 短文写作 (大作文) (order 20)
    3. 注册并激活 9 大专属题型 (SubjectQuestionType)
    4. 预设核心考点库 (KnowledgePoint)
    """
    # 1. 查找或创建学科
    subject = Subject.objects.filter(code="english1").first()
    if not subject:
        subject = Subject.objects.filter(name="考研英语1").first()
    if not subject:
        subject, _ = Subject.objects.get_or_create(
            name="考研英语1",
            defaults={"code": "english1", "description": "全国硕士研究生招生考试 英语（一）真题与精讲", "order": 20},
        )
    else:
        if subject.code != "english1":
            subject.code = "english1"
            subject.save(update_fields=["code"])

    # 2. 章节体系对齐
    # 检查是否有历史孤立旧章节（如 id=33 name='阅读' 且无关联题目）
    old_reading = Chapter.objects.filter(subject=subject, name="阅读", parent__isnull=True).first()
    if old_reading:
        if old_reading.questions.count() == 0:
            old_reading.name = "第二部分 阅读理解"
            old_reading.order = 20
            old_reading.save()
            ch_reading = old_reading
        else:
            ch_reading, _ = Chapter.objects.get_or_create(
                subject=subject, parent=None, name="第二部分 阅读理解", defaults={"order": 20}
            )
    else:
        ch_reading, _ = Chapter.objects.get_or_create(
            subject=subject, parent=None, name="第二部分 阅读理解", defaults={"order": 20}
        )

    ch_cloze, _ = Chapter.objects.get_or_create(
        subject=subject, parent=None, name="第一部分 英语知识运用 (完形填空)", defaults={"order": 10}
    )
    ch_writing, _ = Chapter.objects.get_or_create(
        subject=subject, parent=None, name="第三部分 写作", defaults={"order": 30}
    )

    # 二级子章节
    ch_reading_a, _ = Chapter.objects.get_or_create(
        subject=subject, parent=ch_reading, name="Part A 传统阅读", defaults={"order": 10}
    )
    ch_part_b, _ = Chapter.objects.get_or_create(
        subject=subject, parent=ch_reading, name="Part B 新题型", defaults={"order": 20}
    )
    ch_translation, _ = Chapter.objects.get_or_create(
        subject=subject, parent=ch_reading, name="Part C 英译汉", defaults={"order": 30}
    )

    ch_writing_a, _ = Chapter.objects.get_or_create(
        subject=subject, parent=ch_writing, name="Part A 应用文写作 (小作文)", defaults={"order": 10}
    )
    ch_writing_b, _ = Chapter.objects.get_or_create(
        subject=subject, parent=ch_writing, name="Part B 短文写作 (大作文)", defaults={"order": 20}
    )

    chapter_map = {
        "cloze": ch_cloze,
        "reading_a": ch_reading_a,
        "part_b": ch_part_b,
        "translation": ch_translation,
        "writing_a": ch_writing_a,
        "writing_b": ch_writing_b,
        "writing": ch_writing_b,  # 2000-2004 单篇 20 分大作文归入 Part B
    }

    # 3. 规范注册/更新 9 大专属题型配置
    # 清理废弃且无题目的历史宽泛题型 (READING / WRITING)
    for obsolete_code in ["READING", "WRITING"]:
        sqt_obs = SubjectQuestionType.objects.filter(subject=subject, code=obsolete_code).first()
        if sqt_obs and not ExamQuestion.objects.filter(subject=subject, question_type=obsolete_code).exists():
            sqt_obs.delete()

    type_configs = [
        ("CLOZE", "完形填空 (英语知识运用)", 10.0, 10),
        ("READING_A", "阅读理解 Part A (传统阅读)", 10.0, 20),
        ("SEVEN_CHOOSE_FIVE", "新题型: 七选五 (Part B)", 10.0, 30),
        ("ORDERING", "新题型: 排序题 (Part B)", 10.0, 40),
        ("HEADINGS", "新题型: 小标题匹配 (Part B)", 10.0, 50),
        ("MATCHING", "新题型: 信息匹配 (Part B)", 10.0, 60),
        ("TRANSLATION", "英译汉 (Part C)", 10.0, 70),
        ("WRITING_A", "应用文写作 (小作文 Part A)", 10.0, 80),
        ("WRITING_B", "短文写作 (大作文 Part B)", 20.0, 90),
    ]

    qtype_map = {}
    for code, name, score_def, order in type_configs:
        sqt, _ = SubjectQuestionType.objects.update_or_create(
            subject=subject,
            code=code,
            defaults={
                "name": name,
                "score_default": score_def,
                "order": order,
                "is_active": True,
            },
        )
        qtype_map[code] = sqt

    # 4. 预设核心考点
    default_kps = {
        ch_cloze: [
            ("词汇辨析与固定搭配", 4),
            ("上下文逻辑衔接与篇章结构", 4),
        ],
        ch_reading_a: [
            ("事实细节推断与精确定位", 5),
            ("词句含义理解与语义代换", 4),
            ("作者态度与主旨要义归纳", 5),
        ],
        ch_part_b: [
            ("新题型: 排序题逻辑链梳理", 4),
            ("新题型: 七选五篇章主线与空缺定位", 4),
            ("新题型: 小标题匹配与段落核心提炼", 4),
            ("新题型: 观点与陈述信息匹配", 4),
        ],
        ch_translation: [
            ("长难句语法结构剖析与准确翻译", 4),
            ("代词指代消解与核心术语转换", 4),
        ],
        ch_writing_a: [
            ("应用文体格式与交际功能表达", 4),
            ("告示与书信核心要点阐述", 4),
        ],
        ch_writing_b: [
            ("图画图表寓意提炼与现象透视", 5),
            ("论说文三段式展开与论据论证", 5),
        ],
    }

    for ch, kps in default_kps.items():
        for kp_name, importance in kps:
            KnowledgePoint.objects.get_or_create(
                chapter=ch,
                name=kp_name,
                defaults={"importance": importance, "frequency": 0},
            )

    return subject, chapter_map, qtype_map


def parse_q_block(block_text: str) -> Tuple[Dict[str, str], str]:
    """解析单个题目块中的 key: value 元数据以及空行后的正文题干"""
    lines = block_text.split("\n")
    meta: Dict[str, str] = {}
    idx = 0
    while idx < len(lines):
        line = lines[idx].strip()
        if not line:
            idx += 1
            break
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
            idx += 1
        else:
            break
    stem = "\n".join(lines[idx:]).strip()
    return meta, stem


def parse_english_markdown(file_path: str) -> Dict[str, Any]:
    """
    无外部依赖解析单年考研英语一 Markdown 试卷
    返回包含年份、大题分类、各题元数据及题干内容的标准化字典
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Markdown 试卷文件不存在: {file_path}")

    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    # 1. 解析 YAML front matter
    fm_match = re.match(r"^---\s*\n(.*?)\n---\s*\n", content, re.DOTALL)
    fm_data: Dict[str, str] = {}
    if fm_match:
        fm_text = fm_match.group(1)
        body = content[fm_match.end():]
        for line in fm_text.split("\n"):
            line = line.strip()
            if line and not line.startswith("#") and not line.startswith("-") and ":" in line:
                k, v = line.split(":", 1)
                fm_data[k.strip()] = v.strip()
    else:
        body = content

    year = int(fm_data.get("year", 0))
    part_b_subtype = fm_data.get("part_b_subtype", "")

    # 2. 切离末尾的 ## INDEX 索引表（若存在）
    index_dict = {}
    idx_match = re.search(r"\n##\s+INDEX\s*\n(.*)$", body, re.DOTALL)
    if idx_match:
        index_body = idx_match.group(1)
        body = body[:idx_match.start()]
        for line in index_body.strip().split("\n"):
            parts = line.strip().split("\t")
            if parts and parts[0].startswith("Q"):
                q_num = parts[0][1:]
                index_dict[q_num] = {
                    "type": parts[1] if len(parts) > 1 else "",
                    "section_id": parts[2] if len(parts) > 2 else "",
                    "extra": parts[3:] if len(parts) > 3 else [],
                }

    # 3. 按 ## SECTION <section_id> 切分大题
    sec_chunks = re.split(r"\n##\s+SECTION\s+(\w+)\s*\n", "\n" + body)
    sections_data = []
    for i in range(1, len(sec_chunks), 2):
        sec_id = sec_chunks[i].strip()
        sec_text = sec_chunks[i + 1]
        sections_data.append((sec_id, sec_text))

    raw_questions: List[Dict[str, Any]] = []

    for sec_id, sec_text in sections_data:
        # 提取 section 元数据
        sec_lines = sec_text.strip().split("\n")
        sec_meta: Dict[str, str] = {}
        idx = 0
        while idx < len(sec_lines) and ":" in sec_lines[idx] and not sec_lines[idx].startswith("#"):
            k, v = sec_lines[idx].split(":", 1)
            sec_meta[k.strip()] = v.strip()
            idx += 1

        sec_subtype = sec_meta.get("subtype", part_b_subtype)

        # -----------------------------------------------------------
        # A. 英语知识运用 (cloze) - 合并为单一大题
        # -----------------------------------------------------------
        if sec_id == "cloze":
            dir_match = re.search(r"###\s+DIRECTIONS\s*\n(.*?)(?=\n###|\Z)", sec_text, re.DOTALL)
            directions = dir_match.group(1).strip() if dir_match else ""

            p_match = re.search(r"###\s+PASSAGE\s*\n(.*?)(?=\n###\s+Q|\Z)", sec_text, re.DOTALL)
            passage = p_match.group(1).strip() if p_match else ""

            q_matches = list(re.finditer(r"###\s+Q\s+(\d+)\s*\n(.*?)(?=\n###\s+Q|\Z)", sec_text, re.DOTALL))
            sub_items = []
            for qm in q_matches:
                q_num = qm.group(1)
                q_body = qm.group(2).strip()
                meta, stem = parse_q_block(q_body)
                sub_items.append({
                    "num": q_num,
                    "stem": stem,
                    "options": {
                        "A": meta.get("A", "").strip(),
                        "B": meta.get("B", "").strip(),
                        "C": meta.get("C", "").strip(),
                        "D": meta.get("D", "").strip(),
                    },
                })

            q_count = len(sub_items)
            q_num_label = f"1-{q_count}" if q_count > 1 else "1"
            raw_questions.append({
                "year": year,
                "section_id": "cloze",
                "question_number": q_num_label,
                "type": "CLOZE",
                "directions": directions,
                "passage": passage,
                "sub_items": sub_items,
            })

        # -----------------------------------------------------------
        # B. 传统阅读 (reading_a) - 按篇合并为 4 道大题 (每篇 1 题)
        # -----------------------------------------------------------
        elif sec_id == "reading_a":
            dir_match = re.search(r"###\s+DIRECTIONS\s*\n(.*?)(?=\n###\s+TEXT|\Z)", sec_text, re.DOTALL)
            directions = dir_match.group(1).strip() if dir_match else ""

            text_blocks = re.split(r"\n###\s+TEXT\s+(\d+)\s*\n", "\n" + sec_text)
            for j in range(1, len(text_blocks), 2):
                t_num = text_blocks[j].strip()
                t_body = text_blocks[j + 1]
                p_match = re.search(r"####\s+PASSAGE\s*\n(.*?)(?=\n####\s+Q|\Z)", t_body, re.DOTALL)
                passage = p_match.group(1).strip() if p_match else ""
                q_matches = list(re.finditer(r"####\s+Q\s+(\d+)\s*\n(.*?)(?=\n####\s+Q|\Z)", t_body, re.DOTALL))
                sub_items = []
                for qm in q_matches:
                    q_num = qm.group(1)
                    q_body = qm.group(2).strip()
                    meta, stem = parse_q_block(q_body)
                    sub_items.append({
                        "num": q_num,
                        "stem": stem,
                        "options": {
                            "A": meta.get("A", "").strip(),
                            "B": meta.get("B", "").strip(),
                            "C": meta.get("C", "").strip(),
                            "D": meta.get("D", "").strip(),
                        },
                    })

                start_q = sub_items[0]["num"] if sub_items else ""
                end_q = sub_items[-1]["num"] if sub_items else ""
                q_num_range = f"{start_q}-{end_q}" if (start_q and end_q and start_q != end_q) else (start_q or f"Text {t_num}")

                raw_questions.append({
                    "year": year,
                    "section_id": "reading_a",
                    "text_no": t_num,
                    "question_number": q_num_range,
                    "type": "READING_A",
                    "directions": directions,
                    "passage": passage,
                    "sub_items": sub_items,
                })

        # -----------------------------------------------------------
        # C. 新题型 (part_b) - 合并为 1 道大题
        # -----------------------------------------------------------
        elif sec_id == "part_b":
            dir_match = re.search(r"###\s+DIRECTIONS\s*\n(.*?)(?=\n###|\Z)", sec_text, re.DOTALL)
            directions = dir_match.group(1).strip() if dir_match else ""

            # 选项 A-G
            options = {}
            for om in re.finditer(r"###\s+OPTION\s+([A-G])\s*\n(.*?)(?=\n###|\Z)", sec_text, re.DOTALL):
                options[om.group(1)] = om.group(2).strip()

            # 排序骨架 SKELETON
            skel_match = re.search(r"###\s+SKELETON\s*\n(.*?)(?=\n###|\Z)", sec_text, re.DOTALL)
            skeleton = skel_match.group(1).strip() if skel_match else ""

            # 待匹配项 ITEM
            items = {}
            for im in re.finditer(r"###\s+ITEM\s+(\d+)\s*\n(.*?)(?=\n###|\Z)", sec_text, re.DOTALL):
                it_num = im.group(1)
                it_body = im.group(2).strip()
                it_meta, it_text = parse_q_block(it_body)
                items[it_num] = {"meta": it_meta, "text": it_text}

            # 文章 PASSAGE
            p_match = re.search(r"###\s+PASSAGE\s*\n(.*?)(?=\n###|\Z)", sec_text, re.DOTALL)
            passage = p_match.group(1).strip() if p_match else ""

            # Q blocks (小题)
            q_matches = list(re.finditer(r"###\s+Q\s+(\d+)\s*\n(.*?)(?=\n###|\Z)", sec_text, re.DOTALL))
            sub_items = []
            for qm in q_matches:
                q_num = qm.group(1)
                q_body = qm.group(2).strip()
                meta, stem = parse_q_block(q_body)
                sub_items.append({
                    "num": q_num,
                    "meta": meta,
                    "stem": stem,
                })

            start_q = sub_items[0]["num"] if sub_items else "41"
            end_q = sub_items[-1]["num"] if sub_items else "45"
            q_num_range = f"{start_q}-{end_q}" if start_q != end_q else start_q

            q_type = sec_subtype.upper() if sec_subtype else "PART_B"
            raw_questions.append({
                "year": year,
                "section_id": "part_b",
                "question_number": q_num_range,
                "type": q_type,
                "subtype": sec_subtype,
                "directions": directions,
                "passage": passage,
                "options": options,
                "skeleton": skeleton,
                "items": items,
                "sub_items": sub_items,
            })

        # -----------------------------------------------------------
        # D. 英译汉 (translation) - 合并为 1 道大题
        # -----------------------------------------------------------
        elif sec_id == "translation":
            dir_match = re.search(r"###\s+DIRECTIONS\s*\n(.*?)(?=\n###|\Z)", sec_text, re.DOTALL)
            directions = dir_match.group(1).strip() if dir_match else ""

            p_match = re.search(r"###\s+PASSAGE\s*\n(.*?)(?=\n###\s+Q|\Z)", sec_text, re.DOTALL)
            passage = p_match.group(1).strip() if p_match else ""

            q_matches = list(re.finditer(r"###\s+Q\s+(\d+)\s*\n(.*?)(?=\n###\s+Q|\Z)", sec_text, re.DOTALL))
            sub_items = []
            for qm in q_matches:
                q_num = qm.group(1)
                q_body = qm.group(2).strip()
                meta, stem = parse_q_block(q_body)
                sub_items.append({
                    "num": q_num,
                    "meta": meta,
                    "stem": stem,
                })

            start_q = sub_items[0]["num"] if sub_items else "46"
            end_q = sub_items[-1]["num"] if sub_items else "50"
            q_num_range = f"{start_q}-{end_q}" if start_q != end_q else start_q

            raw_questions.append({
                "year": year,
                "section_id": "translation",
                "question_number": q_num_range,
                "type": "TRANSLATION",
                "directions": directions,
                "passage": passage,
                "sub_items": sub_items,
            })

        # -----------------------------------------------------------
        # E. 写作 (writing / writing_a / writing_b)
        # -----------------------------------------------------------
        elif sec_id in ("writing", "writing_a", "writing_b"):
            q_matches = list(re.finditer(r"###\s+Q\s+(\d+)\s*\n(.*?)(?=\n###\s+Q|\Z)", sec_text, re.DOTALL))
            for qm in q_matches:
                q_num = qm.group(1)
                # 修复 2018 年源文件题号排版 typo (小作文写成 Q41，大作文写成 Q42)
                if year == 2018:
                    if sec_id == "writing_a" and q_num == "41":
                        q_num = "51"
                    elif sec_id == "writing_b" and q_num == "42":
                        q_num = "52"
                q_body = qm.group(2).strip()
                meta, stem = parse_q_block(q_body)
                q_type = "WRITING_A" if sec_id == "writing_a" else "WRITING_B"
                raw_questions.append({
                    "year": year,
                    "section_id": sec_id,
                    "question_number": q_num,
                    "type": q_type,
                    "meta": meta,
                    "stem": stem,
                })

    return {
        "year": year,
        "part_b_subtype": part_b_subtype,
        "source_file": fm_data.get("source_file", ""),
        "question_count": len(raw_questions),
        "questions": raw_questions,
        "index": index_dict,
    }


def format_english_stem(
    q: Dict[str, Any],
    copied_figures_info: Optional[List[Dict[str, str]]] = None,
) -> Tuple[str, Dict[str, str], float, List[Dict[str, Any]]]:
    """
    自适应折叠双模题干排版引擎：
    - 完形填空：极简整道大题模式，包含指导语、完整短文（空位加粗高亮）以及紧凑 4 列表格展示所有空位选项；
    - 传统阅读：折叠提供阅读文章，突出展示题干问题；
    - 新题型：根据七选五/排序/小标题/匹配不同子题型定制最佳排版；
    - 英译汉：折叠全文背景（当前划线句在文中加粗高亮），突出展示待翻译句子；
    - 写作：展示写作要求，并按 Markdown 格式嵌入已迁移的真题配图。

    返回: (content, options_dict, score, sub_questions)
    """
    sec_id = q.get("section_id", "")
    q_num = str(q.get("question_number", ""))
    meta = q.get("meta", {})
    stem = escape_currency_dollars(q.get("stem", "").strip())
    year = q.get("year", 0)

    # ---------------------------------------------------------------
    # 1. 完形填空 (CLOZE) - 极简合并大题
    # ---------------------------------------------------------------
    if sec_id == "cloze":
        passage = escape_currency_dollars(q.get("passage", ""))
        directions = escape_currency_dollars(q.get("directions", ""))
        sub_items = q.get("sub_items", [])
        q_num_range = q.get("question_number", "1-20")

        if not directions:
            directions = (
                "Read the following text. Choose the best word(s) for each numbered blank "
                "and mark A, B, C or D on the ANSWER SHEET. (10 points)"
            )

        # 全文占位符美化：替换 {{1}} 为醒目的 **[ 1 ]**
        clean_passage = re.sub(r"\{\{(\d+)\}\}", r"**[ \1 ]**", passage)

        # 构造选项 Markdown 表格 (极致紧凑、简化清晰)
        table_rows = [
            "| 题号 | [A] | [B] | [C] | [D] |",
            "| :---: | :--- | :--- | :--- | :--- |",
        ]
        sub_questions: List[Dict[str, Any]] = []
        for item in sub_items:
            num = str(item.get("num", ""))
            opts = item.get("options", {})
            opt_a = escape_currency_dollars(opts.get("A", ""))
            opt_b = escape_currency_dollars(opts.get("B", ""))
            opt_c = escape_currency_dollars(opts.get("C", ""))
            opt_d = escape_currency_dollars(opts.get("D", ""))
            table_rows.append(f"| **{num}** | {opt_a} | {opt_b} | {opt_c} | {opt_d} |")

            sub_questions.append({
                "num": num,
                "content": f"第 {num} 空",
                "options": {
                    "A": opt_a,
                    "B": opt_b,
                    "C": opt_c,
                    "D": opt_d,
                },
            })

        options_table_md = "\n".join(table_rows)

        # 极简排版：指导语 -> 完整短文 -> 分割线 -> 选项列表
        content = (
            f"**Directions:**\n{directions}\n\n"
            f"{clean_passage}\n\n"
            f"---\n\n"
            f"### 选项列表 (Questions {q_num_range})\n\n"
            f"{options_table_md}"
        )

        options_dict: Dict[str, str] = {}
        score = 10.0
        return content, options_dict, score, sub_questions

    # ---------------------------------------------------------------
    # 2. 传统阅读 (READING_A) - 单篇整大题极简排版
    # ---------------------------------------------------------------
    if sec_id == "reading_a":
        t_num = q.get("text_no", "1")
        passage = escape_currency_dollars(q.get("passage", ""))
        sub_items = q.get("sub_items", [])
        q_num_range = q.get("question_number", f"Text {t_num}")

        # 构造各小题及选项 Markdown
        q_blocks = []
        sub_questions: List[Dict[str, Any]] = []
        for item in sub_items:
            q_idx = str(item.get("num", ""))
            stem_text = escape_currency_dollars(item.get("stem", ""))
            opts = item.get("options", {})
            opt_a = escape_currency_dollars(opts.get("A", ""))
            opt_b = escape_currency_dollars(opts.get("B", ""))
            opt_c = escape_currency_dollars(opts.get("C", ""))
            opt_d = escape_currency_dollars(opts.get("D", ""))

            q_blocks.append(
                f"**{q_idx}. {stem_text}**\n\n"
                f"- **[A]** {opt_a}\n"
                f"- **[B]** {opt_b}\n"
                f"- **[C]** {opt_c}\n"
                f"- **[D]** {opt_d}"
            )
            sub_questions.append({
                "num": q_idx,
                "content": stem_text,
                "options": {
                    "A": opt_a,
                    "B": opt_b,
                    "C": opt_c,
                    "D": opt_d,
                },
            })

        questions_md = "\n\n".join(q_blocks)

        content = (
            f"### Text {t_num}\n\n"
            f"{passage}\n\n"
            f"---\n\n"
            f"### 题目与选项 (Questions {q_num_range})\n\n"
            f"{questions_md}"
        )
        return content, {}, 10.0, sub_questions

    # ---------------------------------------------------------------
    # 3. 新题型 (PART_B) - 整大题极简排版
    # ---------------------------------------------------------------
    if sec_id == "part_b":
        subtype = q.get("subtype", "").lower()
        options_raw = q.get("options", {})
        options = {k: escape_currency_dollars(v) for k, v in options_raw.items()}
        passage = escape_currency_dollars(q.get("passage", ""))
        items = q.get("items", {})
        skeleton = q.get("skeleton", "")
        sub_items = q.get("sub_items", [])
        q_num_range = q.get("question_number", "41-45")

        # 构造备选项列表 Markdown (Options A–G)
        options_list_md = []
        for opt_key in sorted(options.keys()):
            options_list_md.append(f"**[{opt_key}]** {options[opt_key]}")
        options_block = "### 备选段落/陈述列表 (Options A–G)\n\n" + "\n\n".join(options_list_md)

        sub_questions = [
            {"num": str(it.get("num", "")), "content": escape_currency_dollars(it.get("stem", ""))}
            for it in sub_items
        ]

        # a) 排序题
        if subtype == "ordering":
            content = (
                f"**Directions:**\n"
                f"The following paragraphs are given in a wrong order. For Questions {q_num_range}, "
                f"you are required to reorganize these paragraphs into a coherent text. (10 points)\n\n"
                f"**排序基准顺序 (Skeleton):**\n> `{skeleton}`\n\n"
                f"---\n\n"
                f"{options_block}"
            )
            return content, {}, 10.0, sub_questions

        # b) 七选五
        if subtype == "seven_choose_five":
            clean_passage = re.sub(r"\{\{(\d+)\}\}", r"**[ \1 ]**", passage)
            content = (
                f"**Directions:**\n"
                f"In the following text, some paragraphs have been removed. For Questions {q_num_range}, "
                f"choose the most suitable paragraph from the list A–G for each numbered blank. "
                f"There are two extra paragraphs which you do not need to use. (10 points)\n\n"
                f"{clean_passage}\n\n"
                f"---\n\n"
                f"{options_block}"
            )
            return content, {}, 10.0, sub_questions

        # c) 小标题匹配
        if subtype == "headings":
            if items:
                item_blocks = []
                for it_k in sorted(items.keys(), key=lambda x: int(x) if x.isdigit() else x):
                    it_name = items[it_k].get("meta", {}).get("name", "")
                    it_txt = escape_currency_dollars(items[it_k].get("text", ""))
                    item_blocks.append(f"**[{it_k}] {it_name}:**\n> {it_txt}")
                items_md = "\n\n".join(item_blocks)
                content = (
                    f"**Directions:**\n"
                    f"For Questions {q_num_range}, match each paragraph or statement with the most appropriate heading from the list A–G. (10 points)\n\n"
                    f"### 待匹配段落内容\n\n{items_md}\n\n"
                    f"---\n\n"
                    f"{options_block}"
                )
            else:
                clean_passage = re.sub(r"\{\{(\d+)\}\}", r"**[ 待选小标题 \1 ]**", passage)
                content = (
                    f"**Directions:**\n"
                    f"For Questions {q_num_range}, choose the most suitable heading from the list A–G for each numbered paragraph. (10 points)\n\n"
                    f"{clean_passage}\n\n"
                    f"---\n\n"
                    f"{options_block}"
                )
            return content, {}, 10.0, sub_questions

        # d) 信息匹配
        if subtype == "matching":
            item_blocks = []
            for it_k in sorted(items.keys(), key=lambda x: int(x) if x.isdigit() else x):
                it_name = items[it_k].get("meta", {}).get("name", "")
                it_txt = escape_currency_dollars(items[it_k].get("text", ""))
                item_blocks.append(f"**[{it_k}] {it_name}:**\n> {it_txt}")
            items_md = "\n\n".join(item_blocks)
            content = (
                f"**Directions:**\n"
                f"For Questions {q_num_range}, match each person's statement with the corresponding statement from the list A–G. (10 points)\n\n"
                f"### 评论人及言论\n\n{items_md}\n\n"
                f"---\n\n"
                f"{options_block}"
            )
            return content, {}, 10.0, sub_questions

        # 默认兜底
        content = f"{passage}\n\n---\n\n{options_block}"
        return content, {}, 10.0, sub_questions

    # ---------------------------------------------------------------
    # 4. 英译汉 (TRANSLATION) - 整大题极简排版
    # ---------------------------------------------------------------
    if sec_id == "translation":
        passage = escape_currency_dollars(q.get("passage", ""))
        sub_items = q.get("sub_items", [])
        q_num_range = q.get("question_number", "46-50")
        total_score = 15.0 if year in (2000, 2001) else 10.0

        # 在文章中加粗高亮划线句子：{{46}}...{{/46}} -> **[46] ...**
        clean_passage = re.sub(r"\{\{(\d+)\}\}(.*?)\{\{/\d+\}\}", r"**[\1] \2**", passage)

        # 构造待翻译句子清单
        trans_blocks = []
        sub_questions = []
        for it in sub_items:
            it_num = str(it.get("num", ""))
            it_stem = escape_currency_dollars(it.get("stem", ""))
            trans_blocks.append(f"**[{it_num}]** {it_stem}")
            sub_questions.append({
                "num": f"[{it_num}]",
                "content": it_stem,
            })

        trans_list_md = "\n\n".join(trans_blocks)

        content = (
            f"**Directions:**\n"
            f"Read the following text carefully and then translate the underlined segments into Chinese. ({int(total_score)} points)\n\n"
            f"{clean_passage}\n\n"
            f"---\n\n"
            f"### 待翻译划线句子 (Questions {q_num_range})\n\n"
            f"{trans_list_md}"
        )
        return content, {}, total_score, sub_questions

    # ---------------------------------------------------------------
    # 5. 写作 (WRITING_A / WRITING_B / WRITING)
    # ---------------------------------------------------------------
    if sec_id in ("writing", "writing_a", "writing_b"):
        if sec_id == "writing_a":
            score = 10.0
            content = f"**【应用文写作要求 (Part A)】**：\n\n{stem}"
            return content, {}, score, []
        else:
            score = 20.0
            img_markdown = ""
            if copied_figures_info:
                media_url = getattr(settings, "MEDIA_URL", "/media/").rstrip("/") + "/"
                img_md_parts = []
                for fig_info in copied_figures_info:
                    rel_p = fig_info["rel_path"]
                    full_p = f"{media_url}{rel_p}"
                    cap = fig_info["caption"]
                    if cap:
                        img_md_parts.append(f"![{cap}]({full_p})\n\n*{cap}*")
                    else:
                        img_md_parts.append(f"![写作配图]({full_p})")
                img_markdown = "\n\n".join(img_md_parts) + "\n\n"

            content = f"**【短文写作要求 (Part B)】**：\n\n{img_markdown}{stem}"
            return content, {}, score, []

    # 未知题型保底
    return stem, {}, 2.0, []


def copy_writing_figures(
    figure_line: str,
    caption_line: str,
    year: int,
    figures_dir: str,
) -> Tuple[Optional[str], List[Dict[str, str]]]:
    """
    将作文原题插图迁移至生产媒体库：
    源路径: {figures_dir}/{filename}
    目标路径: {MEDIA_ROOT}/questions/images/writing/{year}/{filename}
    支持多个图片用 ' | ' 隔开（如 2006 年双图）
    返回: (primary_image_rel_path, list_of_figures_info)
    """
    if not figure_line:
        return None, []

    fig_parts = [p.strip() for p in figure_line.split("|") if p.strip()]
    cap_parts = [p.strip() for p in caption_line.split("|")] if caption_line else []

    target_media_dir = os.path.join(settings.MEDIA_ROOT, "questions", "images", "writing", str(year))
    os.makedirs(target_media_dir, exist_ok=True)

    copied_info = []
    primary_image_rel = None

    for idx, raw_fig_path in enumerate(fig_parts):
        # 兼容相对路径格式，如 "figures/2010.png"
        filename = os.path.basename(raw_fig_path)
        src_path = os.path.join(figures_dir, filename)
        if not os.path.isfile(src_path):
            # 尝试直接使用 raw_fig_path
            src_path = raw_fig_path if os.path.isabs(raw_fig_path) else os.path.join(figures_dir, raw_fig_path)

        if not os.path.isfile(src_path):
            from exams.services.exam_intake_service import ExamWriteError
            raise ExamWriteError(f"{year} 年写作配图不存在: {raw_fig_path}")

        dst_path = os.path.join(target_media_dir, filename)
        shutil.copy2(src_path, dst_path)

        rel_path = f"questions/images/writing/{year}/{filename}"
        caption = cap_parts[idx] if idx < len(cap_parts) else ""

        if primary_image_rel is None:
            primary_image_rel = rel_path

        copied_info.append({
            "rel_path": rel_path,
            "filename": filename,
            "caption": caption,
        })

    return primary_image_rel, copied_info


def intake_english_paper(
    year: int,
    md_file: Optional[str] = None,
    figures_dir: Optional[str] = None,
    clear_old: bool = False,
    sync_paper: bool = False,
) -> Dict[str, Any]:
    """
    执行单年考研英语一真题的批量数字化录入
    """
    # 1. 自动定位数据文件路径
    base_dir = str(settings.BASE_DIR)
    raw_data_dir = os.path.join(base_dir, "data_extract", "raw_data", "考研英语试题MD")

    if not md_file:
        md_file = os.path.join(raw_data_dir, f"{year}.md")
    if not figures_dir:
        figures_dir = os.path.join(raw_data_dir, "figures")

    if not os.path.isfile(md_file):
        raise FileNotFoundError(f"找不到年份 {year} 的 Markdown 真题文件: {md_file}")

    # 2. 准备学科、章节体系与专属题型
    subject, chapter_map, qtype_map = setup_english_curriculum_system()

    # 3. 解析试卷 Markdown
    paper_data = parse_english_markdown(md_file)
    raw_questions = paper_data.get("questions", [])

    from exams.services.exam_intake_service import CLEAR_OLD_MESSAGE, ExamWriteError, upsert_exam_questions

    if clear_old:
        raise ExamWriteError(CLEAR_OLD_MESSAGE)

    source_title = f"{year}年全国硕士研究生入学统一考试英语（一）真题"

    # 预加载该年份所有作文图片的迁移
    # 查找是否有作文配图字段
    cached_figures_info: Dict[str, Any] = {}
    for q_item in raw_questions:
        fig_val = q_item.get("meta", {}).get("figure")
        if fig_val:
            cap_val = q_item.get("meta", {}).get("figure_caption", "")
            prim_img, info_list = copy_writing_figures(fig_val, cap_val, year, figures_dir)
            cached_figures_info[q_item["question_number"]] = {
                "primary": prim_img,
                "info": info_list,
            }

    payload = []
    for q_data in raw_questions:
        q_num = str(q_data["question_number"])
        sec_id = q_data["section_id"]
        raw_type = q_data["type"]

        chapter = chapter_map.get(sec_id) or chapter_map.get("reading_a")

        img_rel = None
        fig_info_list = None
        if q_num in cached_figures_info:
            img_rel = cached_figures_info[q_num]["primary"]
            fig_info_list = cached_figures_info[q_num]["info"]

        content_text, options_dict, score, sub_qs = format_english_stem(q_data, copied_figures_info=fig_info_list)

        norm_type = raw_type
        if norm_type not in qtype_map:
            if sec_id == "cloze":
                norm_type = "CLOZE"
            elif sec_id == "reading_a":
                norm_type = "READING_A"
            elif sec_id == "translation":
                norm_type = "TRANSLATION"
            elif sec_id == "writing_a":
                norm_type = "WRITING_A"
            elif sec_id in ("writing", "writing_b"):
                norm_type = "WRITING_B"
            else:
                norm_type = "READING_A"

        matched_kps = []
        if chapter:
            matched_kps = list(chapter.knowledge_points.all())

        payload.append({
            "year": year,
            "question_number": q_num,
            "question_type": norm_type,
            "content": content_text,
            "options": options_dict,
            "sub_questions": sub_qs,
            "chapter": chapter.name if chapter else "",
            "knowledge_points": [kp.name for kp in matched_kps[:2]],
            "score": score,
            "source": source_title,
            "source_file": paper_data.get("source_file") or f"{year}.md",
            "diagram_image_path": img_rel or "",
            "difficulty": 3,
            "truncation_type": "NONE",
        })

    if not payload:
        return {
            "success": True,
            "year": year,
            "deleted_count": 0,
            "retired_count": 0,
            "created_count": 0,
            "updated_count": 0,
            "total_questions_in_db": ExamQuestion.objects.filter(subject=subject, is_active=True).count(),
            "created_ids": [],
        }

    res = upsert_exam_questions(
        payload,
        target_year=year,
        subject=subject,
        sync_paper=sync_paper,
    )
    created_questions = list(ExamQuestion.objects.filter(id__in=res["created_ids"]).order_by("id"))

    # 4. 归档标准 JSON 数据集至 data_extract/extracted_data/english1/
    try:
        archive_dir = os.path.join(base_dir, "data_extract", "extracted_data", "english1")
        os.makedirs(archive_dir, exist_ok=True)
        archive_path = os.path.join(archive_dir, f"{year}_english1_questions.json")

        json_data = []
        for q in created_questions:
            json_data.append({
                "id": q.id,
                "year": q.year,
                "question_number": q.question_number,
                "question_type": q.question_type,
                "chapter": q.chapter_name,
                "score": float(q.score),
                "content": q.content,
                "options": q.options,
                "sub_questions": q.sub_questions,
                "image": str(q.image) if q.image else None,
                "difficulty": q.difficulty,
                "knowledge_points": [kp.name for kp in q.knowledge_points.all()],
            })

        with open(archive_path, "w", encoding="utf-8") as f:
            json.dump(json_data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Warning: 归档 JSON 数据集失败 ({year}): {e}")

    # 5. 反向推算并同步考点频次
    try:
        from apps.curriculum.services.frequency_service import sync_all_knowledge_point_frequencies
        sync_all_knowledge_point_frequencies(subject=subject)
    except Exception as e:
        print(f"Warning: 同步考点频次异常: {e}")

    return {
        "success": True,
        "year": year,
        "deleted_count": 0,
        "retired_count": res.get("retired_count", 0),
        "created_count": res.get("created_count", 0),
        "updated_count": res.get("updated_count", 0),
        "total_questions_in_db": ExamQuestion.objects.filter(subject=subject, is_active=True).count(),
        "created_ids": res.get("created_ids", []),
    }


def intake_all_english_papers(
    raw_dir: Optional[str] = None,
    figures_dir: Optional[str] = None,
    clear_old: bool = False,
    sync_paper: bool = False,
) -> Dict[str, Any]:
    """
    一键批量录入 2000–2025 全量 26 年考研英语一真题试卷
    """
    base_dir = str(settings.BASE_DIR)
    if not raw_dir:
        raw_dir = os.path.join(base_dir, "data_extract", "raw_data", "考研英语试题MD")
    if not figures_dir:
        figures_dir = os.path.join(raw_dir, "figures")

    results = []
    total_created = 0
    total_deleted = 0

    for year in range(2000, 2026):
        md_file = os.path.join(raw_dir, f"{year}.md")
        if not os.path.isfile(md_file):
            continue

        res = intake_english_paper(
            year=year,
            md_file=md_file,
            figures_dir=figures_dir,
            clear_old=clear_old,
            sync_paper=sync_paper,
        )
        results.append(res)
        total_created += res["created_count"]
        total_deleted += res.get("retired_count", 0)

    subject = Subject.objects.filter(code="english1").first()
    final_count = ExamQuestion.objects.filter(subject=subject, is_active=True).count() if subject else total_created

    return {
        "success": True,
        "years_count": len(results),
        "total_deleted": 0,
        "total_retired": total_deleted,
        "total_created": total_created,
        "total_questions_in_db": final_count,
        "yearly_details": results,
    }


def merge_cloze_questions_for_all_years(
    raw_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """
    一键将 2000–2025 全量考研英语一真题的完形填空小题合并为单道大题：
    - 读取各年份真题 Markdown 中的 SECTION cloze；
    - 解析 DIRECTIONS、PASSAGE 及所有小题选项；
    - 原子事务：删除该年份所有的旧 CLOZE 题目，创建 1 道合并后的新 CLOZE 大题 (题号 1-20 或 1-10，分值 10.0 分)；
    - 题干包含完整短文及紧凑 Markdown 选项表格，sub_questions 包含小题完整结构；
    - 关联完形填空章节与考点；
    - 同步更新 data_extract/extracted_data/english1/{year}_english1_questions.json 归档数据集；
    - 触发考点频次重新统计。
    """
    base_dir = str(settings.BASE_DIR)
    if not raw_dir:
        raw_dir = os.path.join(base_dir, "data_extract", "raw_data", "考研英语试题MD")

    subject, chapter_map, qtype_map = setup_english_curriculum_system()
    cloze_chapter = chapter_map.get("cloze")

    # 匹配完形填空考点
    matched_kps = []
    if cloze_chapter:
        matched_kps = list(cloze_chapter.knowledge_points.all())

    years_processed = []
    total_old_deleted = 0
    total_new_created = 0

    for year in range(2000, 2026):
        md_file = os.path.join(raw_dir, f"{year}.md")
        if not os.path.isfile(md_file):
            continue

        paper_data = parse_english_markdown(md_file)
        cloze_q = None
        for q in paper_data.get("questions", []):
            if q.get("section_id") == "cloze":
                cloze_q = q
                break

        if not cloze_q:
            continue

        content_text, options_dict, score, sub_qs = format_english_stem(cloze_q)
        q_num = str(cloze_q.get("question_number", "1-20"))
        source_title = f"{year}年全国硕士研究生入学统一考试英语（一）真题"

        from exams.models import MistakeRecord
        from exams.services.exam_intake_service import upsert_exam_questions

        with transaction.atomic():
            res = upsert_exam_questions(
                [{
                    "year": year,
                    "question_number": q_num,
                    "question_type": "CLOZE",
                    "content": content_text,
                    "options": options_dict,
                    "sub_questions": sub_qs,
                    "chapter": cloze_chapter.name if cloze_chapter else "",
                    "knowledge_points": [kp.name for kp in matched_kps[:2]],
                    "score": score,
                    "source": source_title,
                    "source_file": paper_data.get("source_file") or f"{year}.md",
                    "difficulty": 3,
                    "truncation_type": "NONE",
                }],
                target_year=year,
                subject=subject,
            )
            new_q = ExamQuestion.objects.get(pk=res["created_ids"][0])
            others = ExamQuestion.objects.filter(
                subject=subject,
                year=year,
                question_type="CLOZE",
                is_active=True,
            ).exclude(pk=new_q.pk)
            retired = 0
            for row in others:
                MistakeRecord.objects.filter(question=row).update(question=new_q)
                row.is_active = False
                row.save(update_fields=["is_active", "updated_at"])
                retired += 1
            total_old_deleted += retired

            total_new_created += 1
            years_processed.append({
                "year": year,
                "deleted_old_cloze": 0,
                "retired_old_cloze": retired,
                "new_cloze_id": new_q.id,
                "sub_questions_count": len(sub_qs),
            })

            # 同步更新对应年份的 JSON 归档文件
            try:
                archive_dir = os.path.join(base_dir, "data_extract", "extracted_data", "english1")
                archive_path = os.path.join(archive_dir, f"{year}_english1_questions.json")
                if os.path.isfile(archive_path):
                    with open(archive_path, "r", encoding="utf-8") as af:
                        cur_json = json.load(af)
                    non_cloze = [item for item in cur_json if item.get("question_type") != "CLOZE"]
                    cloze_json_item = {
                        "id": new_q.id,
                        "year": new_q.year,
                        "question_number": new_q.question_number,
                        "question_type": new_q.question_type,
                        "chapter": new_q.chapter_name,
                        "score": float(new_q.score),
                        "content": new_q.content,
                        "options": new_q.options,
                        "sub_questions": new_q.sub_questions,
                        "image": None,
                        "difficulty": new_q.difficulty,
                        "knowledge_points": [kp.name for kp in new_q.knowledge_points.all()],
                    }
                    new_full_json = [cloze_json_item] + non_cloze
                    with open(archive_path, "w", encoding="utf-8") as af:
                        json.dump(new_full_json, af, ensure_ascii=False, indent=2)
            except Exception as e:
                print(f"Warning: 更新归档 JSON 失败 ({year}): {e}")

    # 同步考点频次
    try:
        from apps.curriculum.services.frequency_service import sync_all_knowledge_point_frequencies
        sync_all_knowledge_point_frequencies(subject=subject)
    except Exception as e:
        print(f"Warning: 同步考点频次异常: {e}")

    final_cloze_count = ExamQuestion.objects.filter(subject=subject, question_type="CLOZE", is_active=True).count()
    total_english_count = ExamQuestion.objects.filter(subject=subject, is_active=True).count()

    return {
        "success": True,
        "years_count": len(years_processed),
        "deleted_old_cloze": total_old_deleted,
        "created_new_cloze": total_new_created,
        "current_cloze_count": final_cloze_count,
        "total_english_questions": total_english_count,
        "details": years_processed,
    }
