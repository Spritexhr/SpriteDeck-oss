# -*- coding: utf-8 -*-
"""
思维导图 (MindMap) 核心业务服务层
提供思维导图的大纲生成、列表检索、结构水合与紧凑化投影、节点错题关联与持久化增删改服务。
供 Django API 视图层与 MCP (Model Context Protocol) 控制中心共同调用。
"""

import json
import logging
import re
import uuid
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple, Union

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.curriculum.models import Chapter, KnowledgePoint, MindMap, Subject
from apps.mistakes.models import MistakeRecord

logger = logging.getLogger(__name__)


def safe_math_preview(text: str, max_chars: int = 240) -> str:
    """安全的 LaTeX 题干预览截断，避免切断 $...$ 或 \\begin{...} 定界符引发公式渲染失败"""
    if not text:
        return ""
    clean_text = " ".join(text.strip().split())
    if len(clean_text) <= max_chars:
        return clean_text

    cut_pos = max_chars
    dollars_before = [m.start() for m in re.finditer(r'(?<!\\)\$', clean_text[:cut_pos])]
    if len(dollars_before) % 2 != 0:
        next_dollar = clean_text.find('$', cut_pos)
        if next_dollar != -1 and (next_dollar - cut_pos) <= 80:
            cut_pos = next_dollar + 1
        else:
            cut_pos = dollars_before[-1]

    sub_text = clean_text[:cut_pos]
    begins = re.findall(r'\\begin\{([a-zA-Z0-9*]+)\}', sub_text)
    ends = re.findall(r'\\end\{([a-zA-Z0-9*]+)\}', sub_text)
    if len(begins) > len(ends):
        last_begin = sub_text.rfind(r'\begin{')
        if last_begin > 0:
            dollar_before = sub_text[:last_begin].rfind('$')
            if dollar_before != -1:
                cut_pos = dollar_before
            else:
                cut_pos = last_begin

    result = clean_text[:cut_pos].rstrip()
    if len(clean_text) > cut_pos:
        result += "..."
    return result


def get_mistake_summary(m: MistakeRecord) -> Dict[str, Any]:
    """提取错题在导图节点上的轻量级摘要数据"""
    if m.question:
        content = m.question.content
    elif m.custom_content:
        content = m.custom_content
    else:
        content = f"图片错题 #{m.id}"

    preview = safe_math_preview(content, max_chars=240)
    from apps.questions.paper_assignment import question_paper_fields

    # 错题若挂着真题，摘要标明这一张卷，不用年份把真题和模拟卷混成一张。
    paper_fields = question_paper_fields(m.question)

    return {
        "id": m.id,
        "preview": preview,
        "paper_category": paper_fields["paper_category"],
        "paper_sequence": paper_fields["paper_sequence"],
        "mastery_level": m.mastery_level,
        "is_starred": m.is_starred,
        "is_resolved": m.is_resolved,
        "error_reason_type": m.error_reason_type,
        "error_reason_type_display": m.get_error_reason_type_display(),
        "has_image": bool(m.custom_image),
    }


def build_subject_default_tree(target_subject: Subject, user: Optional[Any] = None) -> Dict[str, Any]:
    """根据学科、章节与考点动态构建默认全景大纲导图树 (支持按用户强隔离错题节点)"""
    mistakes_qs = (
        MistakeRecord.objects.filter(
            Q(subject=target_subject) | Q(question__subject=target_subject)
        )
        .select_related("question", "question__paper__category")
        .prefetch_related("knowledge_points")
        .distinct()
    )
    if user and not getattr(user, "is_superuser", False):
        mistakes_qs = mistakes_qs.filter(user=user)
    elif not user:
        mistakes_qs = mistakes_qs.none()

    kp_to_mistakes = defaultdict(list)
    ch_to_mistakes = defaultdict(list)

    all_subject_mistakes = list(mistakes_qs)
    all_subject_mistake_ids = set()

    for m in all_subject_mistakes:
        all_subject_mistake_ids.add(m.id)
        for kp in m.knowledge_points.all():
            kp_to_mistakes[kp.id].append(m)
        if m.question and m.question.chapter_id:
            ch_to_mistakes[m.question.chapter_id].append(m)

    top_chapters = (
        target_subject.chapters.filter(parent__isnull=True)
        .order_by("order", "id")
        .prefetch_related(
            "sub_chapters__knowledge_points",
            "knowledge_points",
        )
    )

    chapters_data = []
    sub_total_mistakes = set()
    sub_unresolved_mistakes = set()

    for ch in top_chapters:
        ch_mistake_ids = set()
        ch_unresolved_ids = set()

        sub_chapters_data = []
        for sch in ch.sub_chapters.all().order_by("order", "id"):
            sch_mistake_ids = set()
            sch_unresolved_ids = set()

            kps_data = []
            for kp in sch.knowledge_points.all().order_by("-importance", "-frequency"):
                kp_mistakes = kp_to_mistakes.get(kp.id, [])
                kp_mistake_ids = {m.id for m in kp_mistakes}
                kp_unresolved_ids = {m.id for m in kp_mistakes if not m.is_resolved}

                sch_mistake_ids.update(kp_mistake_ids)
                sch_unresolved_ids.update(kp_unresolved_ids)

                tags = []
                if len(kp_unresolved_ids) > 0:
                    tags.append(f"🔴 {len(kp_unresolved_ids)} 待攻克")
                elif len(kp_mistake_ids) > 0:
                    tags.append(f"🟢 {len(kp_mistake_ids)} 已攻克")
                if kp.importance:
                    tags.append(f"⭐ {kp.importance}")
                if kp.frequency:
                    tags.append(f"{kp.frequency}次真题")

                kps_data.append({
                    "data": {
                        "text": kp.name,
                        "uid": f"kp-{kp.id}",
                        "db_id": kp.id,
                        "node_type": "knowledge_point",
                        "importance": kp.importance,
                        "frequency": kp.frequency,
                        "mistake_count": len(kp_mistake_ids),
                        "unresolved_count": len(kp_unresolved_ids),
                        "mistake_ids": list(kp_mistake_ids),
                        "tag": tags if tags else None,
                        "expand": False,
                    },
                    "children": [],
                })

            for m in ch_to_mistakes.get(sch.id, []):
                sch_mistake_ids.add(m.id)
                if not m.is_resolved:
                    sch_unresolved_ids.add(m.id)

            ch_mistake_ids.update(sch_mistake_ids)
            ch_unresolved_ids.update(sch_unresolved_ids)

            sch_tags = []
            if len(sch_unresolved_ids) > 0:
                sch_tags.append(f"🔴 {len(sch_unresolved_ids)} 待攻克")
            elif len(sch_mistake_ids) > 0:
                sch_tags.append(f"🟢 {len(sch_mistake_ids)} 错题")

            sub_chapters_data.append({
                "data": {
                    "text": sch.name,
                    "uid": f"sch-{sch.id}",
                    "db_id": sch.id,
                    "node_type": "sub_chapter",
                    "mistake_count": len(sch_mistake_ids),
                    "unresolved_count": len(sch_unresolved_ids),
                    "mistake_ids": list(sch_mistake_ids),
                    "tag": sch_tags if sch_tags else None,
                    "expand": False,
                },
                "children": kps_data,
            })

        direct_kps_data = []
        for kp in ch.knowledge_points.all().order_by("-importance", "-frequency"):
            kp_mistakes = kp_to_mistakes.get(kp.id, [])
            kp_mistake_ids = {m.id for m in kp_mistakes}
            kp_unresolved_ids = {m.id for m in kp_mistakes if not m.is_resolved}

            ch_mistake_ids.update(kp_mistake_ids)
            ch_unresolved_ids.update(kp_unresolved_ids)

            tags = []
            if len(kp_unresolved_ids) > 0:
                tags.append(f"🔴 {len(kp_unresolved_ids)} 待攻克")
            elif len(kp_mistake_ids) > 0:
                tags.append(f"🟢 {len(kp_mistake_ids)} 已攻克")
            if kp.importance:
                tags.append(f"⭐ {kp.importance}")

            direct_kps_data.append({
                "data": {
                    "text": kp.name,
                    "uid": f"kp-{kp.id}",
                    "db_id": kp.id,
                    "node_type": "knowledge_point",
                    "importance": kp.importance,
                    "frequency": kp.frequency,
                    "mistake_count": len(kp_mistake_ids),
                    "unresolved_count": len(kp_unresolved_ids),
                    "mistake_ids": list(kp_mistake_ids),
                    "tag": tags if tags else None,
                    "expand": False,
                },
                "children": [],
            })

        for m in ch_to_mistakes.get(ch.id, []):
            ch_mistake_ids.add(m.id)
            if not m.is_resolved:
                ch_unresolved_ids.add(m.id)

        sub_total_mistakes.update(ch_mistake_ids)
        sub_unresolved_mistakes.update(ch_unresolved_ids)

        ch_tags = []
        if len(ch_unresolved_ids) > 0:
            ch_tags.append(f"🔴 {len(ch_unresolved_ids)} 待攻克")
        elif len(ch_mistake_ids) > 0:
            ch_tags.append(f"🟢 {len(ch_mistake_ids)} 错题")

        chapters_data.append({
            "data": {
                "text": ch.name,
                "uid": f"ch-{ch.id}",
                "db_id": ch.id,
                "node_type": "chapter",
                "mistake_count": len(ch_mistake_ids),
                "unresolved_count": len(ch_unresolved_ids),
                "mistake_ids": list(ch_mistake_ids),
                "tag": ch_tags if ch_tags else None,
                "expand": True,
            },
            "children": sub_chapters_data + direct_kps_data,
        })

    root_tags = [f"总错题 {len(sub_total_mistakes)}"]
    if len(sub_unresolved_mistakes) > 0:
        root_tags.append(f"🔴 {len(sub_unresolved_mistakes)} 待攻克")

    return {
        "data": {
            "text": f"{target_subject.name} 知识全景脉络",
            "uid": f"sub-{target_subject.id}",
            "db_id": target_subject.id,
            "node_type": "subject",
            "mistake_count": len(sub_total_mistakes),
            "unresolved_count": len(sub_unresolved_mistakes),
            "mistake_ids": list(sub_total_mistakes),
            "tag": root_tags,
            "expand": True,
        },
        "children": chapters_data,
    }


def hydrate_custom_tree(node: Dict[str, Any], mistakes_map: Dict[int, MistakeRecord]) -> None:
    """遍历自定义导图树，实时用水合最新的错题数据（更新各板块节点的待攻克数与标签）"""
    if not node or not isinstance(node, dict):
        return

    data = node.get("data", {})
    mistake_ids = data.get("mistake_ids", [])

    # 统计当前节点挂载的错题
    active_mistakes = [mistakes_map[mid] for mid in mistake_ids if mid in mistakes_map]
    unresolved = [m for m in active_mistakes if not m.is_resolved]

    # 递归子节点并向上汇总
    child_mistake_ids = set(mistake_ids)
    child_unresolved_count = len(unresolved)

    for child in node.get("children", []):
        hydrate_custom_tree(child, mistakes_map)
        c_data = child.get("data", {})
        child_mistake_ids.update(c_data.get("mistake_ids", []))
        child_unresolved_count += c_data.get("unresolved_count", 0)

    data["mistake_count"] = len(child_mistake_ids)
    data["unresolved_count"] = child_unresolved_count

    # 刷新节点标签
    existing_tags = [
        t for t in (data.get("tag") or [])
        if not t.startswith("🔴") and not t.startswith("🟢")
    ]
    new_tags = list(existing_tags)
    if child_unresolved_count > 0:
        new_tags.insert(0, f"🔴 {child_unresolved_count} 待攻克")
    elif len(child_mistake_ids) > 0:
        new_tags.insert(0, f"🟢 {len(child_mistake_ids)} 错题")

    data["tag"] = new_tags if new_tags else None


def compact_tree_node(node: Dict[str, Any], max_depth: int = 5, current_depth: int = 0) -> Optional[Dict[str, Any]]:
    """
    将前端复杂树节点转换为极低 Token 的紧凑大纲结构。
    仅保留文本、节点类型、UID、错题总数与待攻克数、精简标签及精简子节点。
    """
    if not node or not isinstance(node, dict):
        return None

    data = node.get("data", {})
    text = data.get("text", "")
    node_type = data.get("node_type", "node")
    uid = data.get("uid", "")
    mistake_count = data.get("mistake_count", 0)
    unresolved_count = data.get("unresolved_count", 0)
    tags = data.get("tag") or []

    res: Dict[str, Any] = {
        "text": text,
        "type": node_type,
        "uid": uid,
    }

    if data.get("db_id"):
        res["db_id"] = data["db_id"]

    if mistake_count or unresolved_count:
        res["mistakes"] = {
            "total": mistake_count,
            "unresolved": unresolved_count,
        }

    if tags:
        res["tag"] = tags

    raw_children = node.get("children", [])
    if raw_children and current_depth < max_depth:
        compact_children = []
        for child in raw_children:
            c = compact_tree_node(child, max_depth, current_depth + 1)
            if c:
                compact_children.append(c)
        if compact_children:
            res["children"] = compact_children
    elif raw_children:
        res["children_count"] = len(raw_children)

    return res


def find_node_by_id_or_text(root: Dict[str, Any], target_key: str) -> Optional[Dict[str, Any]]:
    """在导图树中递归查找指定 uid, db_id 或 text 匹配的子树节点"""
    if not root or not isinstance(root, dict):
        return None

    data = root.get("data", {})
    uid = data.get("uid", "")
    db_id = str(data.get("db_id", ""))
    text = data.get("text", "")

    if target_key in (uid, db_id) or target_key.lower() == text.lower():
        return root

    for child in root.get("children", []):
        found = find_node_by_id_or_text(child, target_key)
        if found:
            return found

    return None


# ==============================================================================
# 核心公共服务函数
# ==============================================================================

def get_mindmap_list(user: Optional[Any] = None) -> Dict[str, Any]:
    """获取系统学科导图与用户自定义导图列表汇总（支持多租户错题聚合与导图隔离）"""
    # 1. 系统学科导图
    subjects = Subject.objects.all().order_by("order", "id")
    system_maps = []
    for s in subjects:
        m_base = MistakeRecord.objects.filter(Q(subject=s) | Q(question__subject=s)).distinct()
        if user and not getattr(user, "is_superuser", False):
            m_base = m_base.filter(user=user)
        elif not user:
            m_base = m_base.none()

        m_count = m_base.count()
        unresolved_count = m_base.filter(is_resolved=False).count()

        system_maps.append({
            "id": f"system-{s.id}",
            "is_system": True,
            "title": f"{s.name} 全景大纲导图",
            "subject_id": s.id,
            "subject_name": s.name,
            "description": f"系统基于《{s.name}》完整大纲与高频考点生成的全景导图",
            "total_mistakes": m_count,
            "unresolved_mistakes": unresolved_count,
            "updated_at": s.updated_at.strftime("%Y-%m-%d %H:%M") if s.updated_at else None,
        })

    # 2. 用户自定义创建的导图
    if user and not getattr(user, "is_superuser", False):
        custom_maps = MindMap.objects.select_related("subject").filter(
            Q(user=user) | Q(user__isnull=True)
        ).order_by("-updated_at")
    else:
        custom_maps = MindMap.objects.select_related("subject").all().order_by("-updated_at")

    user_maps = []
    for m in custom_maps:
        user_maps.append({
            "id": str(m.id),
            "is_system": False,
            "title": m.title,
            "subject_id": m.subject_id,
            "subject_name": m.subject.name if m.subject else "跨学科/综合",
            "description": m.description or "",
            "is_default": m.is_default,
            "created_at": m.created_at.strftime("%Y-%m-%d %H:%M"),
            "updated_at": m.updated_at.strftime("%Y-%m-%d %H:%M"),
        })

    return {
        "total_system_maps": len(system_maps),
        "total_user_maps": len(user_maps),
        "system_maps": system_maps,
        "user_maps": user_maps,
    }


def get_mindmap_detail(
    map_id: Optional[str] = None,
    subject: Optional[str] = None,
    compact: bool = True,
    node_id: Optional[str] = None,
    user: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    获取指定思维导图树状数据（支持系统大纲与用户自定义导图，支持 compact 极低 Token 紧凑投影与局部节点提取）
    """
    map_info: Dict[str, Any] = {}
    root_node: Optional[Dict[str, Any]] = None

    # 1. 若为用户自定义导图 (纯数字 ID)
    if map_id and not str(map_id).startswith("system-") and str(map_id).isdigit():
        try:
            m = MindMap.objects.select_related("subject").get(id=int(map_id))
            if user and not getattr(user, "is_superuser", False):
                if m.user is not None and getattr(m.user, "id", None) != getattr(user, "id", None):
                    return {"success": False, "error": f"【安全越权拦截】您无权查看属于其他用户的思维导图 (ID={map_id})"}

            map_info = {
                "id": str(m.id),
                "is_system": False,
                "title": m.title,
                "description": m.description or "",
                "subject_id": m.subject_id,
                "subject_name": m.subject.name if m.subject else "跨学科",
                "updated_at": m.updated_at.strftime("%Y-%m-%d %H:%M"),
            }
            tree_data = m.structure_data or {}
            if user and not getattr(user, "is_superuser", False):
                all_mistakes = {mistake.id: mistake for mistake in MistakeRecord.objects.filter(user=user)}
            elif not user:
                all_mistakes = {}
            else:
                all_mistakes = {mistake.id: mistake for mistake in MistakeRecord.objects.all()}

            hydrate_custom_tree(tree_data, all_mistakes)
            root_node = tree_data
        except MindMap.DoesNotExist:
            return {"success": False, "error": f"自定义思维导图 ID={map_id} 不存在"}

    # 2. 系统学科默认全景大纲导图
    else:
        subject_qs = Subject.objects.all().order_by("order", "id")
        target_subject = None

        if map_id and str(map_id).startswith("system-"):
            try:
                s_id = int(str(map_id).replace("system-", ""))
                target_subject = subject_qs.filter(id=s_id).first()
            except ValueError:
                pass

        if not target_subject and subject:
            if str(subject).isdigit():
                target_subject = subject_qs.filter(id=int(subject)).first()
            else:
                target_subject = subject_qs.filter(name__icontains=str(subject).strip()).first()

        if not target_subject:
            target_subject = (
                subject_qs.filter(questions__isnull=False).distinct().first()
                or subject_qs.first()
            )

        if not target_subject:
            return {"success": False, "error": "未找到任何学科数据"}

        map_info = {
            "id": f"system-{target_subject.id}",
            "is_system": True,
            "title": f"{target_subject.name} 全景大纲导图",
            "subject_id": target_subject.id,
            "subject_name": target_subject.name,
        }
        override = _system_override(target_subject, user)
        if override is not None and override.structure_data:
            tree_data = override.structure_data
            if user and not getattr(user, "is_superuser", False):
                all_mistakes = {mistake.id: mistake for mistake in MistakeRecord.objects.filter(user=user)}
            elif not user:
                all_mistakes = {}
            else:
                all_mistakes = {mistake.id: mistake for mistake in MistakeRecord.objects.all()}
            hydrate_custom_tree(tree_data, all_mistakes)
            root_node = tree_data
            map_info["title"] = override.title or map_info["title"]
        else:
            root_node = build_subject_default_tree(target_subject, user=user)

    # 3. 局部节点提取 (若指定 node_id)
    if node_id and root_node:
        targeted = find_node_by_id_or_text(root_node, node_id)
        if targeted:
            root_node = targeted
        else:
            return {
                "success": False,
                "error": f"未在导图中找到节点标识为 '{node_id}' 的分支",
                "map_info": map_info,
            }

    # 4. 紧凑模式转换
    if compact and root_node:
        formatted_root = compact_tree_node(root_node, max_depth=5)
    else:
        formatted_root = root_node

    return {
        "success": True,
        "map_info": map_info,
        "compact": compact,
        "root": formatted_root,
    }


def create_mindmap(
    title: str,
    subject_id: Optional[int] = None,
    subject_name: Optional[str] = None,
    description: str = "",
    init_mode: str = "blank",
    chapter_id: Optional[int] = None,
    structure_data: Optional[Union[Dict[str, Any], str]] = None,
    user: Optional[Any] = None,
) -> Dict[str, Any]:
    """新建思维导图（支持空白、从章节考点导入或自定义结构树）"""
    title = (title or "").strip()
    if not title:
        return {"success": False, "error": "思维导图名称不能为空"}

    subject = None
    if subject_id:
        try:
            subject = Subject.objects.get(id=int(subject_id))
        except (Subject.DoesNotExist, ValueError):
            pass
    elif subject_name:
        subject = Subject.objects.filter(name__icontains=subject_name.strip()).first()

    # 调用方直接给了结构时先校验。格式不对就报错，不用空白模板把原文盖掉。
    parsed_structure: Optional[Dict[str, Any]] = None
    if structure_data is not None:
        parsed_structure, structure_error = accept_mindmap_structure(structure_data)
        if structure_error:
            return {"success": False, "error": structure_error}

    if not parsed_structure:
        if init_mode == "from_chapter" and chapter_id:
            try:
                target_ch = Chapter.objects.prefetch_related(
                    "sub_chapters__knowledge_points", "knowledge_points"
                ).get(id=int(chapter_id))

                if not subject:
                    subject = target_ch.subject

                sub_chs_data = []
                for sch in target_ch.sub_chapters.all().order_by("order", "id"):
                    kps_data = []
                    for kp in sch.knowledge_points.all().order_by("-importance", "-frequency"):
                        kps_data.append({
                            "data": {
                                "text": kp.name,
                                "uid": f"custom-kp-{uuid.uuid4().hex[:8]}",
                                "db_id": kp.id,
                                "node_type": "knowledge_point",
                                "mistake_ids": [m.id for m in kp.mistakes.all()],
                                "tag": [f"⭐ {kp.importance}"] if kp.importance else None,
                                "expand": False,
                            },
                            "children": [],
                        })
                    sub_chs_data.append({
                        "data": {
                            "text": sch.name,
                            "uid": f"custom-sch-{uuid.uuid4().hex[:8]}",
                            "db_id": sch.id,
                            "node_type": "sub_chapter",
                            "mistake_ids": [],
                            "expand": True,
                        },
                        "children": kps_data,
                    })

                direct_kps_data = []
                for kp in target_ch.knowledge_points.all().order_by("-importance", "-frequency"):
                    direct_kps_data.append({
                        "data": {
                            "text": kp.name,
                            "uid": f"custom-kp-{uuid.uuid4().hex[:8]}",
                            "db_id": kp.id,
                            "node_type": "knowledge_point",
                            "mistake_ids": [m.id for m in kp.mistakes.all()],
                            "tag": [f"⭐ {kp.importance}"] if kp.importance else None,
                            "expand": False,
                        },
                        "children": [],
                    })

                parsed_structure = {
                    "data": {
                        "text": title,
                        "uid": f"root-{uuid.uuid4().hex[:8]}",
                        "node_type": "custom_root",
                        "expand": True,
                    },
                    "children": sub_chs_data + direct_kps_data,
                }
            except Chapter.DoesNotExist:
                return {"success": False, "error": f"章节 ID={chapter_id} 不存在"}
        else:
            # 默认空白三大攻坚板块
            parsed_structure = {
                "data": {
                    "text": title,
                    "uid": f"root-{uuid.uuid4().hex[:8]}",
                    "node_type": "custom_root",
                    "expand": True,
                },
                "children": [
                    {
                        "data": {
                            "text": "核心概念与基本定理",
                            "uid": f"node-{uuid.uuid4().hex[:8]}",
                            "node_type": "custom_block",
                            "mistake_ids": [],
                            "expand": True,
                        },
                        "children": [
                            {
                                "data": {
                                    "text": "基础定义与关键条件",
                                    "uid": f"node-{uuid.uuid4().hex[:8]}",
                                    "node_type": "custom_block",
                                    "mistake_ids": [],
                                    "expand": False,
                                },
                                "children": [],
                            }
                        ],
                    },
                    {
                        "data": {
                            "text": "高频大题必背破局通法",
                            "uid": f"node-{uuid.uuid4().hex[:8]}",
                            "node_type": "custom_block",
                            "mistake_ids": [],
                            "expand": True,
                        },
                        "children": [],
                    },
                    {
                        "data": {
                            "text": "命题陷阱与易错根因复盘",
                            "uid": f"node-{uuid.uuid4().hex[:8]}",
                            "node_type": "custom_block",
                            "mistake_ids": [],
                            "expand": True,
                        },
                        "children": [],
                    },
                ],
            }

    # 未显式指定或为超级管理员操作时，统一归属至默认所有者账号（可通过 DEFAULT_OWNER_USERNAME 配置）
    from apps.common.services.single_user_service import resolve_default_user
    target_user = resolve_default_user(user)

    mind_map = MindMap.objects.create(
        user=target_user,
        title=title,
        subject=subject,
        description=description,
        structure_data=parsed_structure,
    )

    return {
        "success": True,
        "id": str(mind_map.id),
        "title": mind_map.title,
        "subject_id": mind_map.subject_id,
        "subject_name": mind_map.subject.name if mind_map.subject else None,
        "created_at": mind_map.created_at.strftime("%Y-%m-%d %H:%M"),
    }


def accept_mindmap_structure(structure):
    """
    把 text/children 或 data.text 收成可保存的导图树。

    节点文字会写入 data.text。文字为空、节点不是对象、或 children 不是数组时返回错误，
    不把该节点丢掉，也不把文字存成空字符串。
    """
    parsed = structure
    if isinstance(structure, str):
        try:
            parsed = json.loads(structure)
        except Exception as exc:
            return None, f"structure_data JSON 解析失败: {exc}"
    if not isinstance(parsed, dict):
        return None, "structure_data 必须是对象，根节点要有 text 或 data.text，以及 children 数组。"

    def walk(node, path):
        if not isinstance(node, dict):
            return None, f"{path} 必须是对象，这一节不会被丢掉。"
        raw_data = node.get("data")
        if raw_data is None:
            raw_data = {}
        if not isinstance(raw_data, dict):
            return None, f"{path}.data 必须是对象。"
        text = node.get("text")
        if text is None:
            text = raw_data.get("text")
        text = "" if text is None else str(text).strip()
        if not text:
            return None, f"{path} 缺少节点文字。请在 text 或 data.text 写上这一节的标题，空文字不会入库。"
        children = node.get("children", [])
        if children is None:
            children = []
        if not isinstance(children, list):
            return None, f"{path}.children 必须是数组。"
        stored_children = []
        for index, child in enumerate(children):
            stored, error = walk(child, f"{path}.children[{index}]")
            if error:
                return None, error
            stored_children.append(stored)
        stored_data = dict(raw_data)
        stored_data["text"] = text
        for key in ("uid", "node_type", "tag", "db_id", "mistake_ids"):
            if key in node and key not in stored_data:
                stored_data[key] = node[key]
        return {"data": stored_data, "children": stored_children}, None

    return walk(parsed, "structure_data")


def _system_override(subject, user):
    """取这位调用者保存过的系统导图修订。没有则返回 None。"""
    if subject is None:
        return None
    owned = MindMap.objects.filter(subject=subject, is_default=True)
    if user is not None:
        match = owned.filter(user=user).first()
        if match is not None:
            return match
    if user is None or getattr(user, "is_superuser", False):
        return owned.filter(user__isnull=True).first()
    return None


def _save_system_mindmap(map_id, title, description, structure_data, user):
    """
    接受 django_mindmap_get 返回的 system-科目id。
    修订记在调用者自己的导图上，不改考纲生成逻辑，节点文字按 text 或 data.text 保存。
    """
    raw = str(map_id)
    try:
        subject_id = int(raw.split("-", 1)[1])
    except (IndexError, ValueError):
        return {"success": False, "error": f"系统导图编号 {map_id} 无法识别。请使用 django_mindmap_get 返回的 system-科目id。"}
    subject = Subject.objects.filter(pk=subject_id).first()
    if subject is None:
        return {"success": False, "error": f"系统导图 {map_id} 对应的科目不存在"}

    normalized = None
    if structure_data is not None:
        normalized, structure_error = accept_mindmap_structure(structure_data)
        if structure_error:
            return {"success": False, "error": structure_error}

    mind_map = _system_override(subject, user)
    if mind_map is None:
        mind_map = MindMap(
            user=user,
            subject=subject,
            title=f"{subject.name} 全景大纲导图",
            is_default=True,
            description="由系统导图保存的修订",
            structure_data={},
        )
    if title and str(title).strip():
        mind_map.title = str(title).strip()
    if description is not None:
        mind_map.description = str(description).strip()
    if normalized is not None:
        mind_map.structure_data = normalized
    mind_map.is_default = True
    mind_map.save()
    return {
        "success": True,
        "id": f"system-{subject.id}",
        "stored_id": str(mind_map.id),
        "title": mind_map.title,
        "updated_at": mind_map.updated_at.strftime("%Y-%m-%d %H:%M"),
    }


def save_mindmap(
    map_id: Union[int, str],
    title: Optional[str] = None,
    description: Optional[str] = None,
    structure_data: Optional[Union[Dict[str, Any], str]] = None,
    user: Optional[Any] = None,
) -> Dict[str, Any]:
    """保存或更新思维导图。system-科目id 会记成调用者自己的修订。"""
    if str(map_id).startswith("system-"):
        return _save_system_mindmap(map_id, title, description, structure_data, user)

    try:
        mind_map = MindMap.objects.get(id=int(map_id))
    except (MindMap.DoesNotExist, ValueError):
        return {"success": False, "error": f"思维导图 ID={map_id} 不存在"}

    # 归属与越权保护
    if user and not getattr(user, "is_superuser", False):
        if mind_map.user is None:
            return {"success": False, "error": "【越权拦截】系统公共考纲思维导图仅限管理员修改"}
        if mind_map.user.id != user.id:
            return {"success": False, "error": f"【越权拦截】无权修改归属于用户 '{mind_map.user.username}' 的思维导图"}

    if title and title.strip():
        mind_map.title = title.strip()
    if description is not None:
        mind_map.description = description.strip()

    if structure_data is not None:
        normalized, structure_error = accept_mindmap_structure(structure_data)
        if structure_error:
            return {"success": False, "error": structure_error}
        mind_map.structure_data = normalized

    mind_map.updated_at = timezone.now()
    mind_map.save()

    return {
        "success": True,
        "id": str(mind_map.id),
        "title": mind_map.title,
        "updated_at": mind_map.updated_at.strftime("%Y-%m-%d %H:%M"),
    }


def delete_mindmap(map_id: Union[int, str], user: Optional[Any] = None) -> Dict[str, Any]:
    """删除指定的自定义思维导图"""
    if str(map_id).startswith("system-"):
        return {"success": False, "error": "系统默认全景导图不可删除"}

    try:
        mind_map = MindMap.objects.get(id=int(map_id))
    except (MindMap.DoesNotExist, ValueError):
        return {"success": False, "error": f"思维导图 ID={map_id} 不存在"}

    # 归属与越权保护
    if user and not getattr(user, "is_superuser", False):
        if mind_map.user is None:
            return {"success": False, "error": "【越权拦截】系统公共考纲思维导图仅限管理员删除"}
        if mind_map.user.id != user.id:
            return {"success": False, "error": f"【越权拦截】无权删除归属于用户 '{mind_map.user.username}' 的思维导图"}

    from apps.common.services.recycle_service import recycle_delete

    title = mind_map.title
    batch = recycle_delete(mind_map, user=user, source="mindmap")
    return {
        "success": True,
        "message": f"思维导图「{title}」(ID: {map_id}) 已成功删除",
        "recycle_batch_id": batch.id,
    }


def link_mistake_to_kp(kp_id: int, mistake_id: int, action: str = "link") -> Dict[str, Any]:
    """动态为考点关联错题或解除关联"""
    try:
        kp = KnowledgePoint.objects.get(id=kp_id)
        mistake = MistakeRecord.objects.get(id=mistake_id)
    except KnowledgePoint.DoesNotExist:
        return {"success": False, "error": f"考点 ID={kp_id} 不存在"}
    except MistakeRecord.DoesNotExist:
        return {"success": False, "error": f"错题记录 ID={mistake_id} 不存在"}

    act = action.strip().lower()
    if act == "link":
        mistake.knowledge_points.add(kp)
        linked = True
    elif act == "unlink":
        mistake.knowledge_points.remove(kp)
        linked = False
    else:
        return {"success": False, "error": f"未知 action '{action}'，仅支持 link 或 unlink"}

    return {
        "success": True,
        "linked": linked,
        "kp_id": kp.id,
        "kp_name": kp.name,
        "mistake_id": mistake.id,
        "kp_total_mistakes": kp.mistakes.count(),
    }


_NODE_PREFIX = {
    "knowledge_point": "kp-",
    "sub_chapter": "sch-",
    "chapter": "ch-",
    "subject": "sub-",
}


def _node_lookup_keys(node_type: Optional[str], node_id: Optional[Union[int, str]]) -> list:
    """把 sch-484、kp-1789 或数字编号收成导图树上能对上的查找键。"""
    raw = "" if node_id is None else str(node_id).strip()
    keys = []
    if raw:
        keys.append(raw)
    kind = (node_type or "").strip()
    prefix = _NODE_PREFIX.get(kind)
    suffix = raw.split("-")[-1] if raw else ""
    if prefix and suffix.isdigit():
        uid = prefix + suffix
        if uid not in keys:
            keys.append(uid)
    elif prefix and raw.isdigit():
        uid = prefix + raw
        if uid not in keys:
            keys.append(uid)
    return keys


def _infer_node_type(node_type: Optional[str], node_id: Optional[Union[int, str]]) -> str:
    """uid 前缀优先。sch-484 即使另外传了 node_type，也不再对整段字符串做 int()。"""
    raw = "" if node_id is None else str(node_id).strip()
    for kind, prefix in _NODE_PREFIX.items():
        if raw.startswith(prefix) and raw[len(prefix):].isdigit():
            return kind
    kind = (node_type or "").strip()
    return kind or "custom_block"


def _numeric_node_id(node_id: Optional[Union[int, str]]) -> Optional[int]:
    raw = "" if node_id is None else str(node_id).strip()
    if not raw:
        return None
    if raw.isdigit():
        return int(raw)
    suffix = raw.split("-")[-1]
    if suffix.isdigit() and "-" in raw:
        return int(suffix)
    return None


def _mistakes_from_map_node(map_id, node_type, node_id, user) -> Optional[Dict[str, Any]]:
    """
    用和 django_mindmap_get 同一棵树取节点上的错题。
    这样 sch-484、kp-1789 的条数与导图节点显示的一致。找不到节点时返回错误，而不是 0。
    """
    if not map_id and not node_id:
        return None
    detail = get_mindmap_detail(map_id=map_id, compact=False, user=user)
    if not detail.get("success"):
        if map_id:
            return detail
        return None
    root = detail.get("root") or {}
    found = None
    for key in _node_lookup_keys(node_type, node_id):
        found = find_node_by_id_or_text(root, key)
        if found:
            break
    if not found:
        if map_id:
            return {"success": False, "error": f"未在导图 {map_id} 中找到节点 '{node_id}'"}
        return None
    data = found.get("data") or {}
    raw_ids = data.get("mistake_ids") or []
    ids = []
    for item in raw_ids:
        text = str(item).strip()
        if text.isdigit():
            ids.append(int(text))
    return {
        "ids": ids,
        "node_info": {
            "type": data.get("node_type") or _infer_node_type(node_type, node_id),
            "name": data.get("text") or "板块详情",
            "id": data.get("db_id"),
            "uid": data.get("uid"),
        },
    }


def get_node_mistakes(
    node_type: str = "custom_block",
    node_id: Optional[Union[int, str]] = None,
    mistake_ids: Optional[Union[List[int], str]] = None,
    node_name: str = "板块详情",
    user: Optional[Any] = None,
    map_id: Optional[Union[int, str]] = None,
) -> Dict[str, Any]:
    """获取指定导图节点关联的错题摘要列表 (支持按用户强隔离)"""
    try:
        return _get_node_mistakes(
            node_type=node_type,
            node_id=node_id,
            mistake_ids=mistake_ids,
            node_name=node_name,
            user=user,
            map_id=map_id,
        )
    except (TypeError, ValueError) as exc:
        return {"success": False, "error": f"节点参数无法识别: {exc}"}


def _get_node_mistakes(
    node_type: str = "custom_block",
    node_id: Optional[Union[int, str]] = None,
    mistake_ids: Optional[Union[List[int], str]] = None,
    node_name: str = "板块详情",
    user: Optional[Any] = None,
    map_id: Optional[Union[int, str]] = None,
) -> Dict[str, Any]:
    qs = MistakeRecord.objects.select_related(
        "subject", "question__subject", "question__chapter__parent", "question__paper__category"
    ).prefetch_related("knowledge_points")

    if user and not getattr(user, "is_superuser", False):
        qs = qs.filter(user=user)
    elif not user:
        qs = qs.none()

    resolved_type = _infer_node_type(node_type, node_id)
    node_info: Dict[str, Any] = {
        "type": resolved_type,
        "name": node_name,
    }

    # 系统导图或 sch-484 这类 uid：直接取 mindmap_get 那棵树上的错题编号，条数才能对上。
    use_tree = bool(map_id) or (
        _numeric_node_id(node_id) is not None and "-" in str(node_id or "")
    )
    if not mistake_ids and use_tree:
        located = _mistakes_from_map_node(map_id, resolved_type, node_id, user)
        if located and located.get("success") is False:
            return located
        if located and "ids" in located:
            node_info.update({key: value for key, value in located["node_info"].items() if value is not None})
            qs = qs.filter(id__in=located["ids"])
            qs = qs.order_by("is_resolved", "-is_starred", "mastery_level", "-created_at")
            mistakes_list = [get_mistake_summary(m) for m in qs]
            return {
                "success": True,
                "node_info": node_info,
                "total": len(mistakes_list),
                "unresolved_count": sum(1 for m in mistakes_list if not m["is_resolved"]),
                "mistakes": mistakes_list,
            }

    numeric_id = _numeric_node_id(node_id)

    # 1. 若直接传了 mistake_ids
    if mistake_ids:
        if isinstance(mistake_ids, str):
            ids = [int(i.strip()) for i in mistake_ids.split(",") if i.strip().isdigit()]
        else:
            ids = [int(i) for i in mistake_ids if str(i).isdigit()]
        qs = qs.filter(id__in=ids)

    elif resolved_type == "knowledge_point" and numeric_id is not None:
        try:
            kp = KnowledgePoint.objects.select_related("chapter__subject", "chapter__parent").get(id=numeric_id)
            node_info.update({
                "id": kp.id,
                "name": kp.name,
                "importance": kp.importance,
                "frequency": kp.frequency,
                "chapter_name": kp.chapter.name,
                "subject_name": kp.chapter.subject.name,
            })
            qs = qs.filter(knowledge_points=kp).distinct()
        except KnowledgePoint.DoesNotExist:
            return {"success": False, "error": f"考点 ID={node_id} 不存在"}

    elif resolved_type in ["chapter", "sub_chapter"] and numeric_id is not None:
        try:
            ch = Chapter.objects.select_related("subject", "parent").get(id=numeric_id)
            node_info.update({
                "id": ch.id,
                "name": ch.name,
                "subject_name": ch.subject.name,
                "parent_name": ch.parent.name if ch.parent else None,
            })
            child_ch_ids = list(Chapter.objects.filter(parent=ch).values_list("id", flat=True))
            all_ch_ids = [ch.id] + child_ch_ids
            kp_ids = list(KnowledgePoint.objects.filter(chapter_id__in=all_ch_ids).values_list("id", flat=True))

            # 与全景导图同一口径：考点上的错题，加上题目直接挂在这些章节上的错题。
            qs = qs.filter(
                Q(knowledge_points__in=kp_ids)
                | Q(question__chapter_id__in=all_ch_ids)
            ).distinct()
        except Chapter.DoesNotExist:
            return {"success": False, "error": f"章节 ID={node_id} 不存在"}

    elif resolved_type == "subject" and numeric_id is not None:
        try:
            sub = Subject.objects.get(id=numeric_id)
            node_info.update({"id": sub.id, "name": sub.name})
            qs = qs.filter(Q(subject=sub) | Q(question__subject=sub)).distinct()
        except Subject.DoesNotExist:
            return {"success": False, "error": f"学科 ID={node_id} 不存在"}
    else:
        # 未指定关联实体或自定义节点未绑定错题，返回空集，防止全量泄露
        qs = qs.none()

    qs = qs.order_by("is_resolved", "-is_starred", "mastery_level", "-created_at")
    mistakes_list = [get_mistake_summary(m) for m in qs]

    return {
        "success": True,
        "node_info": node_info,
        "total": len(mistakes_list),
        "unresolved_count": sum(1 for m in mistakes_list if not m["is_resolved"]),
        "mistakes": mistakes_list,
    }
