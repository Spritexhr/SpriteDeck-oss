# -*- coding: utf-8 -*-
"""
思维导图 (MindMap) Web API 领域服务层

复用 mindmap_service 中的通用安全截断与错题摘要函数，
同时严格保持 Web HTTP 端的多用户隔离语义（所有已登录用户均按 user=user 隔离，
匿名用户错题返回空集），避免影响 MCP 控制通道的独立行为。
"""
import uuid
from collections import defaultdict
from typing import Any, Optional

from django.db.models import Q

from apps.cartridges.models import CartridgeReleaseMindMap
from apps.cartridges.services.scope_service import (
    build_source_meta_cartridge,
    build_source_meta_personal,
    get_personal_uid_set,
    get_visible_releases,
    parse_scope,
)
from apps.curriculum.models import Chapter, KnowledgePoint, MindMap, Subject
from apps.curriculum.schemas_mindmap import (
    MindMapCandidateQuery,
    MindMapCreatePayload,
    MindMapNodeMistakesQuery,
    MindMapTreeQuery,
)
from apps.curriculum.services.mindmap_service import get_mistake_summary
from apps.mistakes.models import MistakeRecord
from apps.mistakes.schemas import serialize_mistake


def _parse_id_csv(raw_csv: str) -> list[int]:
    """解析逗号分隔的正整数 ID 字符串"""
    if not raw_csv:
        return []
    return [int(item.strip()) for item in raw_csv.split(",") if item.strip().isdigit()]


def build_web_subject_default_tree(target_subject: Subject, user=None) -> dict[str, Any]:
    """根据学科、章节与考点动态构建 Web 端默认全景大纲导图树（错题严格按当前用户隔离）"""
    if user and user.is_authenticated:
        mistakes_qs = (
            MistakeRecord.objects.filter(user=user)
            .filter(Q(subject=target_subject) | Q(question__subject=target_subject))
            .select_related("question", "question__paper__category")
            .prefetch_related("knowledge_points")
            .distinct()
        )
    else:
        mistakes_qs = MistakeRecord.objects.none()

    kp_to_mistakes: dict[int, list[MistakeRecord]] = defaultdict(list)
    ch_to_mistakes: dict[int, list[MistakeRecord]] = defaultdict(list)

    for m in mistakes_qs:
        for kp in m.knowledge_points.all():
            kp_to_mistakes[kp.id].append(m)
        if m.question and m.question.chapter_id:
            ch_to_mistakes[m.question.chapter_id].append(m)

    top_chapters = (
        target_subject.chapters.filter(parent__isnull=True)
        .order_by("order", "id")
        .prefetch_related("sub_chapters__knowledge_points", "knowledge_points")
    )

    chapters_data = []
    sub_total_mistakes: set[int] = set()
    sub_unresolved_mistakes: set[int] = set()

    for ch in top_chapters:
        ch_mistake_ids: set[int] = set()
        ch_unresolved_ids: set[int] = set()

        sub_chapters_data = []
        for sch in ch.sub_chapters.all().order_by("order", "id"):
            sch_mistake_ids: set[int] = set()
            sch_unresolved_ids: set[int] = set()

            kps_data = []
            for kp in sch.knowledge_points.all().order_by("-importance", "-frequency"):
                kp_mistakes = kp_to_mistakes.get(kp.id, [])
                kp_mistake_ids = {m.id for m in kp_mistakes}
                kp_unresolved_ids = {m.id for m in kp_mistakes if not m.is_resolved}

                sch_mistake_ids.update(kp_mistake_ids)
                sch_unresolved_ids.update(kp_unresolved_ids)

                tags = []
                if kp_unresolved_ids:
                    tags.append(f"🔴 {len(kp_unresolved_ids)} 待攻克")
                elif kp_mistake_ids:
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
                        "tag": tags or None,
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
            if sch_unresolved_ids:
                sch_tags.append(f"🔴 {len(sch_unresolved_ids)} 待攻克")
            elif sch_mistake_ids:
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
                    "tag": sch_tags or None,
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
            if kp_unresolved_ids:
                tags.append(f"🔴 {len(kp_unresolved_ids)} 待攻克")
            elif kp_mistake_ids:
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
                    "tag": tags or None,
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
        if ch_unresolved_ids:
            ch_tags.append(f"🔴 {len(ch_unresolved_ids)} 待攻克")
        elif ch_mistake_ids:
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
                "tag": ch_tags or None,
                "expand": True,
            },
            "children": sub_chapters_data + direct_kps_data,
        })

    root_tags = [f"总错题 {len(sub_total_mistakes)}"]
    if sub_unresolved_mistakes:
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


def hydrate_web_custom_tree(node: Optional[dict[str, Any]], mistakes_map: dict[int, MistakeRecord]) -> None:
    """遍历自定义导图树，实时水合当前用户最新错题统计（待攻克数与标签）"""
    if not node:
        return

    data = node.get("data", {})
    mistake_ids = data.get("mistake_ids", [])

    active_mistakes = [mistakes_map[mid] for mid in mistake_ids if mid in mistakes_map]
    unresolved = [m for m in active_mistakes if not m.is_resolved]

    child_mistake_ids = set(mistake_ids)
    child_unresolved_count = len(unresolved)

    for child in node.get("children", []):
        hydrate_web_custom_tree(child, mistakes_map)
        c_data = child.get("data", {})
        child_mistake_ids.update(c_data.get("mistake_ids", []))
        child_unresolved_count += c_data.get("unresolved_count", 0)

    data["mistake_count"] = len(child_mistake_ids)
    data["unresolved_count"] = child_unresolved_count

    existing_tags = [
        t for t in (data.get("tag") or [])
        if not str(t).startswith("🔴") and not str(t).startswith("🟢")
    ]
    new_tags = list(existing_tags)
    if child_unresolved_count > 0:
        new_tags.insert(0, f"🔴 {child_unresolved_count} 待攻克")
    elif child_mistake_ids:
        new_tags.insert(0, f"🟢 {len(child_mistake_ids)} 错题")

    data["tag"] = new_tags or None


def build_blank_template_tree(title: str) -> dict[str, Any]:
    """生成空白自定义思维导图的标准三板块初始框架"""
    return {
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


def build_chapter_template_tree(title: str, target_ch: Chapter, user) -> dict[str, Any]:
    """按指定章节的节/考点层级初始化自定义导图结构，并批量关联当前用户的错题 ID"""
    sub_chapters = list(target_ch.sub_chapters.all().order_by("order", "id"))
    direct_kps = list(target_ch.knowledge_points.all().order_by("-importance", "-frequency"))

    all_kp_ids: list[int] = [kp.id for kp in direct_kps]
    for sch in sub_chapters:
        all_kp_ids.extend(kp.id for kp in sch.knowledge_points.all())

    kp_mistake_map: dict[int, list[int]] = defaultdict(list)
    if all_kp_ids:
        through = MistakeRecord.knowledge_points.through
        for kp_id, m_id in through.objects.filter(
            knowledgepoint_id__in=all_kp_ids,
            mistakerecord__user=user,
        ).values_list("knowledgepoint_id", "mistakerecord_id"):
            kp_mistake_map[kp_id].append(m_id)

    def _kp_node(kp: KnowledgePoint) -> dict[str, Any]:
        return {
            "data": {
                "text": kp.name,
                "uid": f"custom-kp-{uuid.uuid4().hex[:8]}",
                "db_id": kp.id,
                "node_type": "knowledge_point",
                "mistake_ids": kp_mistake_map.get(kp.id, []),
                "tag": [f"⭐ {kp.importance}"] if kp.importance else None,
                "expand": False,
            },
            "children": [],
        }

    sub_chs_data = [
        {
            "data": {
                "text": sch.name,
                "uid": f"custom-sch-{uuid.uuid4().hex[:8]}",
                "db_id": sch.id,
                "node_type": "sub_chapter",
                "mistake_ids": [],
                "expand": True,
            },
            "children": [
                _kp_node(kp)
                for kp in sch.knowledge_points.all().order_by("-importance", "-frequency")
            ],
        }
        for sch in sub_chapters
    ]
    direct_kps_data = [_kp_node(kp) for kp in direct_kps]

    return {
        "data": {
            "text": title,
            "uid": f"root-{uuid.uuid4().hex[:8]}",
            "node_type": "custom_root",
            "expand": True,
        },
        "children": sub_chs_data + direct_kps_data,
    }


def list_user_visible_mindmaps(user, request=None) -> dict[str, Any]:
    """获取当前用户可见的个人大纲导图、自定义导图与已插卡带只读导图列表"""
    if not user or not user.is_authenticated:
        return {
            "system_maps": [],
            "user_maps": [],
            "cartridge_maps": [],
            "total_user_maps": 0,
            "total_cartridge_maps": 0,
        }

    scope_mode, cartridge_id = parse_scope(request) if request is not None else ("all", None)
    releases = get_visible_releases(user, scope_mode=scope_mode, cartridge_id=cartridge_id)
    personal_meta = build_source_meta_personal(user)

    system_maps = []
    user_maps = []
    if scope_mode != "cartridge":
        subjects = list(Subject.objects.filter(owner=user).order_by("order", "id"))

        mistakes_by_subject: dict[int, set[int]] = defaultdict(set)
        for m_id, sub_id, q_sub_id in MistakeRecord.objects.filter(user=user).values_list(
            "id", "subject_id", "question__subject_id"
        ):
            if sub_id is not None:
                mistakes_by_subject[sub_id].add(m_id)
            if q_sub_id is not None:
                mistakes_by_subject[q_sub_id].add(m_id)

        system_maps = [
            {
                "id": f"system-{s.id}",
                "is_system": True,
                "read_only": True,
                "title": f"{s.name} 全景大纲导图",
                "subject_id": s.id,
                "subject_name": s.name,
                "description": f"基于你的《{s.name}》私有大纲与高频考点自动生成的全景脑图",
                "mistake_count": len(mistakes_by_subject.get(s.id, set())),
                "updated_at": s.updated_at.strftime("%Y-%m-%d %H:%M") if s.updated_at else None,
                "source_meta": personal_meta,
            }
            for s in subjects
        ]

        custom_maps = (
            MindMap.objects.select_related("subject")
            .filter(user=user)
            .order_by("-updated_at")
        )
        user_maps = [
            {
                "id": str(m.id),
                "is_system": False,
                "read_only": False,
                "title": m.title,
                "subject_id": m.subject_id,
                "subject_name": m.subject.name if m.subject else "跨学科/综合",
                "description": m.description or "",
                "is_default": m.is_default,
                "is_mine": True,
                "created_at": m.created_at.strftime("%Y-%m-%d %H:%M"),
                "updated_at": m.updated_at.strftime("%Y-%m-%d %H:%M"),
                "source_meta": personal_meta,
            }
            for m in custom_maps
        ]

    cartridge_maps = []
    if releases:
        release_ids = [r.id for r in releases]
        cm_qs = (
            CartridgeReleaseMindMap.objects.filter(release_id__in=release_ids)
            .select_related("release__cartridge__owner")
            .order_by("-release__created_at", "-id")
        )
        if scope_mode != "cartridge":
            personal_mm_uids = get_personal_uid_set(user, MindMap, owner_field="user")
            if personal_mm_uids:
                cm_qs = cm_qs.exclude(source_uid__in=personal_mm_uids)

        for cm in cm_qs:
            rel = cm.release
            cartridge_maps.append({
                "id": f"crm-{cm.id}",
                "uid": str(cm.source_uid),
                "is_system": False,
                "is_cartridge": True,
                "read_only": True,
                "is_mine": False,
                "title": cm.title,
                "subject_id": None,
                "subject_name": rel.cartridge.subject_name,
                "description": cm.description or "",
                "updated_at": rel.created_at.strftime("%Y-%m-%d %H:%M"),
                "source_meta": build_source_meta_cartridge(rel),
            })

    return {
        "system_maps": system_maps,
        "user_maps": user_maps,
        "cartridge_maps": cartridge_maps,
        "total_user_maps": len(user_maps),
        "total_cartridge_maps": len(cartridge_maps),
    }


def create_user_mindmap(user, payload: MindMapCreatePayload) -> MindMap:
    """创建用户自定义思维导图，支持空白模板与本人章节考点初始化"""
    subject = None
    if payload.subject_id:
        subject = Subject.objects.filter(id=payload.subject_id, owner=user).first()
        if not subject:
            raise LookupError("选中的学科不存在或无权使用")

    if payload.init_mode == "from_chapter" and payload.chapter_id:
        try:
            target_ch = Chapter.objects.select_related("subject").prefetch_related(
                "sub_chapters__knowledge_points", "knowledge_points"
            ).get(id=payload.chapter_id, subject__owner=user)
        except Chapter.DoesNotExist:
            raise LookupError("选中的初始化章节不存在或无权使用")

        if not subject:
            subject = target_ch.subject
        structure_data = build_chapter_template_tree(payload.title, target_ch, user)
    else:
        structure_data = build_blank_template_tree(payload.title)

    return MindMap.objects.create(
        user=user,
        title=payload.title,
        subject=subject,
        description=payload.description,
        structure_data=structure_data,
    )


def get_web_mindmap_tree(user, query: MindMapTreeQuery) -> dict[str, Any]:
    """获取指定思维导图详情树（支持个人大纲、个人自定义导图与已插卡带只读导图）"""
    if not user or not user.is_authenticated:
        raise LookupError("请先登录以查看思维导图")

    map_id = query.map_id
    subject_param = query.subject_id or query.subject
    subject_qs = Subject.objects.filter(owner=user).order_by("order", "id")

    # 0. 请求已插卡带只读快照导图 (crm-<id>)
    if map_id and map_id.startswith("crm-"):
        raw_cm_id = map_id[4:]
        if not raw_cm_id.isdigit():
            raise LookupError("指定的卡带思维导图 ID 无效")
        releases = get_visible_releases(user, scope_mode="all")
        release_ids = [r.id for r in releases]
        if not release_ids:
            raise LookupError("指定的卡带思维导图不存在或未挂载")
        try:
            cm = CartridgeReleaseMindMap.objects.select_related(
                "release__cartridge__owner"
            ).get(id=int(raw_cm_id), release_id__in=release_ids)
        except CartridgeReleaseMindMap.DoesNotExist:
            raise LookupError("指定的卡带思维导图不存在或未挂载")

        rel = cm.release
        return {
            "map_info": {
                "id": f"crm-{cm.id}",
                "uid": str(cm.source_uid),
                "is_system": False,
                "is_cartridge": True,
                "read_only": True,
                "is_mine": False,
                "title": cm.title,
                "description": cm.description or "",
                "subject_id": None,
                "subject_name": rel.cartridge.subject_name,
                "updated_at": rel.created_at.strftime("%Y-%m-%d %H:%M"),
                "source_meta": build_source_meta_cartridge(rel),
            },
            "subjects": [{"id": s.id, "name": s.name, "code": s.code} for s in subject_qs],
            "root": cm.structure_data or {},
        }

    # 1. 请求用户自定义导图（严格隔离 user=user）
    if map_id and not map_id.startswith("system-") and map_id.isdigit():
        try:
            mind_map = MindMap.objects.select_related("subject").get(
                id=int(map_id), user=user
            )
        except MindMap.DoesNotExist:
            raise LookupError("指定的自定义思维导图不存在或无权查看")

        tree_data = mind_map.structure_data or {}
        user_mistakes = {m.id: m for m in MistakeRecord.objects.filter(user=user)}
        hydrate_web_custom_tree(tree_data, user_mistakes)

        return {
            "map_info": {
                "id": str(mind_map.id),
                "is_system": False,
                "read_only": False,
                "title": mind_map.title,
                "description": mind_map.description,
                "subject_id": mind_map.subject_id,
                "subject_name": mind_map.subject.name if mind_map.subject else "跨学科",
                "is_mine": True,
                "updated_at": mind_map.updated_at.strftime("%Y-%m-%d %H:%M"),
                "source_meta": build_source_meta_personal(user),
            },
            "subjects": [{"id": s.id, "name": s.name, "code": s.code} for s in subject_qs],
            "root": tree_data,
        }

    # 2. 请求个人私有学科默认全景大纲导图
    target_subject = None

    if map_id and map_id.startswith("system-"):
        raw_sid = map_id.replace("system-", "", 1)
        if raw_sid.isdigit():
            target_subject = subject_qs.filter(id=int(raw_sid)).first()
            if not target_subject:
                raise LookupError("指定的学科导图不存在或无权查看")

    if not target_subject and subject_param:
        if subject_param.isdigit():
            target_subject = subject_qs.filter(id=int(subject_param)).first()
        else:
            target_subject = subject_qs.filter(name__icontains=subject_param).first()

    if not target_subject:
        target_subject = (
            subject_qs.filter(questions__owner=user).distinct().first() or subject_qs.first()
        )

    if not target_subject:
        raise LookupError("你还没有创建任何私有学科，请先创建学科或插入卡带")

    root_node = build_web_subject_default_tree(target_subject, user=user)
    subjects_list = [{"id": s.id, "name": s.name, "code": s.code} for s in subject_qs]

    return {
        "map_info": {
            "id": f"system-{target_subject.id}",
            "is_system": True,
            "read_only": True,
            "title": f"{target_subject.name} 全景大纲导图",
            "subject_id": target_subject.id,
            "subject_name": target_subject.name,
            "source_meta": build_source_meta_personal(user),
        },
        "subjects": subjects_list,
        "root": root_node,
    }


def resolve_node_mistakes(user, query: MindMapNodeMistakesQuery) -> dict[str, Any]:
    """查询思维导图指定板块节点下的错题详情列表与节点元信息"""
    node_info: dict[str, Any] = {
        "type": query.node_type,
        "name": query.node_name,
    }

    if not user or not user.is_authenticated:
        return {
            "node_info": node_info,
            "total": 0,
            "unresolved_count": 0,
            "zero_star_count": 0,
            "mistakes": [],
        }

    qs = MistakeRecord.objects.filter(user=user).select_related(
        "subject", "source", "question__subject", "question__chapter__parent", "question__paper__category"
    ).prefetch_related("knowledge_points")

    if query.mistake_ids:
        m_ids = _parse_id_csv(query.mistake_ids)
        qs = qs.filter(id__in=m_ids)
    elif query.node_type == "knowledge_point" and query.node_id:
        try:
            kp = KnowledgePoint.objects.select_related("chapter__subject", "chapter__parent").get(
                id=query.node_id, chapter__subject__owner=user
            )
        except KnowledgePoint.DoesNotExist:
            raise LookupError("考点不存在")
        node_info.update({
            "id": kp.id,
            "name": kp.name,
            "importance": kp.importance,
            "frequency": kp.frequency,
            "core_formulas": kp.core_formulas,
            "summary_notes": kp.summary_notes,
            "examiner_style": kp.examiner_style,
            "chapter_name": kp.chapter.name,
            "subject_name": kp.chapter.subject.name,
        })
        qs = qs.filter(Q(knowledge_points=kp) | Q(question__knowledge_points=kp)).distinct()
    elif query.node_type in ("chapter", "sub_chapter") and query.node_id:
        try:
            ch = Chapter.objects.select_related("subject", "parent").get(
                id=query.node_id, subject__owner=user
            )
        except Chapter.DoesNotExist:
            raise LookupError("章节不存在")
        node_info.update({
            "id": ch.id,
            "name": ch.name,
            "subject_name": ch.subject.name,
            "parent_name": ch.parent.name if ch.parent else None,
        })
        child_ch_ids = list(Chapter.objects.filter(parent=ch).values_list("id", flat=True))
        all_ch_ids = [ch.id] + child_ch_ids
        kp_ids = list(
            KnowledgePoint.objects.filter(chapter_id__in=all_ch_ids).values_list("id", flat=True)
        )
        qs = qs.filter(
            Q(knowledge_points__in=kp_ids)
            | Q(question__chapter_id__in=all_ch_ids)
            | Q(question__knowledge_points__in=kp_ids)
        ).distinct()
    elif query.node_type == "subject" and query.node_id:
        try:
            sub = Subject.objects.get(id=query.node_id, owner=user)
        except Subject.DoesNotExist:
            raise LookupError("学科不存在")
        node_info.update({"id": sub.id, "name": sub.name})
        qs = qs.filter(Q(subject=sub) | Q(question__subject=sub)).distinct()
    else:
        # 未指定关联实体或自定义节点未绑定错题，返回空集防止全量泄露
        qs = qs.none()

    qs = qs.order_by("is_resolved", "-is_starred", "mastery_level", "-created_at")
    serialized = [serialize_mistake(m) for m in qs]

    return {
        "node_info": node_info,
        "total": len(serialized),
        "unresolved_count": sum(1 for item in serialized if not item["is_resolved"]),
        "zero_star_count": sum(1 for item in serialized if item["mastery_level"] == 0),
        "mistakes": serialized,
    }


def list_candidate_mistakes(user, query: MindMapCandidateQuery) -> dict[str, Any]:
    """检索可供导图考点/自定义板块挂接的当前用户候选错题列表"""
    if not user or not user.is_authenticated:
        return {"total": 0, "results": []}

    current_ids = set(_parse_id_csv(query.current_mistake_ids))
    current_kp = None
    if query.kp_id:
        current_kp = KnowledgePoint.objects.select_related("chapter__subject").filter(
            id=query.kp_id, chapter__subject__owner=user
        ).first()

    qs = MistakeRecord.objects.filter(user=user).select_related(
        "subject", "question__subject", "question__paper__category"
    ).prefetch_related("knowledge_points")

    if current_kp:
        qs = qs.filter(
            Q(subject=current_kp.chapter.subject)
            | Q(question__subject=current_kp.chapter.subject)
        )
    elif query.subject_id:
        qs = qs.filter(
            Q(subject_id=query.subject_id) | Q(question__subject_id=query.subject_id)
        )

    if query.q:
        qs = qs.filter(
            Q(custom_content__icontains=query.q)
            | Q(my_mistake_detail__icontains=query.q)
            | Q(takeaway_notes__icontains=query.q)
            | Q(question__content__icontains=query.q)
            | Q(question__question_number__icontains=query.q)
            | Q(knowledge_points__name__icontains=query.q)
        ).distinct()

    qs = qs.order_by("is_resolved", "-is_starred", "-created_at")[:50]

    results = []
    for m in qs:
        kps = list(m.knowledge_points.all())
        is_already_linked = m.id in current_ids
        if not is_already_linked and current_kp:
            is_already_linked = any(kp.id == current_kp.id for kp in kps)

        summary = get_mistake_summary(m)
        summary["is_linked"] = is_already_linked
        summary["created_date"] = m.created_at.strftime("%m-%d")
        summary["knowledge_points"] = [{"id": kp.id, "name": kp.name} for kp in kps]
        results.append(summary)

    return {"total": len(results), "results": results}
