# -*- coding: utf-8 -*-
"""
课程体系与知识图谱 API 视图 (Knowledge Tree, Points, Private CRUD)

实现完全平等的 UGC 私有隔离 + 已插卡带快照树只读融合。
"""
import json
from collections import defaultdict

from django.db.models import Count, Q
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from apps.cartridges.models import (
    CartridgeReleaseChapter,
    CartridgeReleaseKnowledgePoint,
    CartridgeReleaseQuestion,
)
from apps.cartridges.services.scope_service import (
    build_source_meta_cartridge,
    build_source_meta_personal,
    get_visible_releases,
    parse_scope,
)
from apps.common.views_auth import login_required_api
from apps.curriculum.services.frequency_service import get_knowledge_point_exam_stats
from .models import Chapter, KnowledgePoint, Subject


def _parse_body(request):
    try:
        data = json.loads(request.body.decode("utf-8")) if request.body else {}
    except (ValueError, UnicodeDecodeError) as exc:
        raise ValueError(f"无效的 JSON 请求体: {exc}")
    if not isinstance(data, dict):
        raise ValueError("JSON 请求体必须为对象")
    return data


@require_http_methods(["GET"])
def api_knowledge_tree(request):
    """获取当前用户私有学科 + 已插卡带快照的学科-章节-小节-考点体系树"""
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return JsonResponse({"tree": []})

    scope_mode, cartridge_id = parse_scope(request)
    releases = get_visible_releases(user, scope_mode=scope_mode, cartridge_id=cartridge_id)
    tree = []

    # 1. 个人私有体系树（卡带专属视角下跳过）
    if scope_mode != "cartridge":
        active_q_filter = (
            Q(questions__is_active=True, questions__owner=user)
            & (Q(questions__paper__isnull=True) | Q(questions__paper__category__is_hidden_in_workspace=False))
        )
        subjects = list(
            Subject.objects.filter(owner=user)
            .annotate(question_count=Count("questions", filter=active_q_filter, distinct=True))
            .order_by("order", "id")
        )
        chapters = list(
            Chapter.objects.filter(subject__owner=user)
            .annotate(question_count=Count("questions", filter=active_q_filter, distinct=True))
            .order_by("order", "id")
        )
        kps = list(
            KnowledgePoint.objects.filter(chapter__subject__owner=user)
            .annotate(question_count=Count("questions", filter=active_q_filter, distinct=True))
            .order_by("-importance", "-frequency", "id")
        )

        ch_kps_map = defaultdict(list)
        for kp in kps:
            ch_kps_map[kp.chapter_id].append({
                "id": kp.id,
                "name": kp.name,
                "importance": kp.importance,
                "frequency": kp.question_count,
                "question_count": kp.question_count,
                "is_readonly": False,
            })

        sub_top_chapters = defaultdict(list)
        ch_sub_chapters = defaultdict(list)
        for ch in chapters:
            if ch.parent_id is None:
                sub_top_chapters[ch.subject_id].append(ch)
            else:
                ch_sub_chapters[ch.parent_id].append(ch)

        personal_meta = build_source_meta_personal(user)
        for sub in subjects:
            top_chapters = sub_top_chapters.get(sub.id, [])
            ch_list = []
            for ch in top_chapters:
                sub_chs = ch_sub_chapters.get(ch.id, [])
                sub_ch_list = [
                    {
                        "id": sch.id,
                        "name": sch.name,
                        "question_count": sch.question_count,
                        "knowledge_points": ch_kps_map.get(sch.id, []),
                    }
                    for sch in sub_chs
                ]
                total_ch_q_count = ch.question_count + sum(
                    sch["question_count"] for sch in sub_ch_list
                )
                ch_list.append({
                    "id": ch.id,
                    "name": ch.name,
                    "question_count": total_ch_q_count,
                    "direct_question_count": ch.question_count,
                    "direct_kps": ch_kps_map.get(ch.id, []),
                    "sub_chapters": sub_ch_list,
                })

            tree.append({
                "id": sub.id,
                "name": sub.name,
                "code": sub.code,
                "subject_tag": sub.normalized_tag,
                "question_count": sub.question_count,
                "is_readonly": False,
                "source_meta": personal_meta,
                "chapters": ch_list,
            })

    # 2. 已插卡带快照体系树
    if releases:
        release_ids = [r.id for r in releases]
        rel_q_counts = dict(
            CartridgeReleaseQuestion.objects.filter(release_id__in=release_ids)
            .values("release_id")
            .annotate(cnt=Count("id"))
            .values_list("release_id", "cnt")
        )
        cr_chapters = list(
            CartridgeReleaseChapter.objects.filter(release_id__in=release_ids)
            .annotate(question_count=Count("questions", distinct=True))
            .order_by("order", "id")
        )
        cr_kps = list(
            CartridgeReleaseKnowledgePoint.objects.filter(release_id__in=release_ids)
            .annotate(question_count=Count("questions", distinct=True))
            .order_by("-importance", "-frequency", "id")
        )

        cr_ch_kps_map = defaultdict(list)
        for kp in cr_kps:
            cr_ch_kps_map[kp.chapter_id].append({
                "id": f"crk-{kp.id}",
                "name": kp.name,
                "importance": kp.importance,
                "frequency": kp.frequency,
                "question_count": kp.question_count,
                "is_readonly": True,
            })

        rel_top_chapters = defaultdict(list)
        cr_sub_chapters = defaultdict(list)
        for ch in cr_chapters:
            if ch.parent_id is None:
                rel_top_chapters[ch.release_id].append(ch)
            else:
                cr_sub_chapters[ch.parent_id].append(ch)

        for rel in releases:
            cartridge = rel.cartridge
            top_chapters = rel_top_chapters.get(rel.id, [])
            ch_list = []
            for ch in top_chapters:
                sub_chs = cr_sub_chapters.get(ch.id, [])
                sub_ch_list = [
                    {
                        "id": f"crc-{sch.id}",
                        "name": sch.name,
                        "question_count": sch.question_count,
                        "knowledge_points": cr_ch_kps_map.get(sch.id, []),
                    }
                    for sch in sub_chs
                ]
                total_ch_q_count = ch.question_count + sum(
                    sch["question_count"] for sch in sub_ch_list
                )
                ch_list.append({
                    "id": f"crc-{ch.id}",
                    "name": ch.name,
                    "question_count": total_ch_q_count,
                    "direct_question_count": ch.question_count,
                    "direct_kps": cr_ch_kps_map.get(ch.id, []),
                    "sub_chapters": sub_ch_list,
                })

            tree.append({
                "id": f"crg-{rel.id}",
                "name": f"{cartridge.cover_icon} {cartridge.title}",
                "code": cartridge.subject_tag,
                "subject_tag": cartridge.subject_tag,
                "subject_name": cartridge.subject_name,
                "question_count": rel_q_counts.get(rel.id, 0),
                "is_readonly": True,
                "source_meta": build_source_meta_cartridge(rel),
                "chapters": ch_list,
            })

    return JsonResponse({"tree": tree})


@require_http_methods(["GET"])
@login_required_api
def api_get_knowledge_point_detail(request, kp_id):
    """本人私有考点详情与关联本人题目"""
    from apps.questions.views import _serialize_question

    try:
        kp = KnowledgePoint.objects.select_related(
            "chapter__subject__owner", "chapter__parent"
        ).get(id=kp_id, chapter__subject__owner=request.user)
        related_qs = [
            _serialize_question(q, simple=True)
            for q in (
                kp.questions.filter(owner=request.user, is_active=True)
                .select_related("owner", "subject", "chapter__parent", "paper__category")
                .prefetch_related("knowledge_points", "subject__question_types")[:20]
            )
        ]
        exam_stats = get_knowledge_point_exam_stats(kp.id, owner=request.user)
        return JsonResponse({
            "id": kp.id,
            "uid": str(kp.uid),
            "name": kp.name,
            "subject": kp.chapter.subject.name,
            "chapter": kp.chapter.name,
            "parent_chapter": kp.chapter.parent.name if kp.chapter.parent else None,
            "importance": kp.importance,
            "frequency": exam_stats.get("frequency", 0),
            "exam_stats": exam_stats,
            "recent_year": exam_stats.get("recent_year"),
            "years": exam_stats.get("years", []),
            "core_formulas": kp.core_formulas,
            "summary_notes": kp.summary_notes,
            "examiner_style": kp.examiner_style,
            "related_questions": related_qs,
            "is_readonly": False,
            "source_meta": build_source_meta_personal(kp.chapter.subject.owner),
        })
    except KnowledgePoint.DoesNotExist:
        return JsonResponse({"error": "Knowledge point not found"}, status=404)


@require_http_methods(["GET"])
@login_required_api
def api_get_cartridge_knowledge_point_detail(request, crk_id):
    """已插卡带快照考点只读详情与本卡带内关联快照题"""
    from apps.questions.views import _serialize_cartridge_question

    releases = get_visible_releases(request.user, scope_mode="all")
    release_ids = [r.id for r in releases]
    if not release_ids:
        return JsonResponse({"error": "Knowledge point not found"}, status=404)

    try:
        crk = CartridgeReleaseKnowledgePoint.objects.select_related(
            "release__cartridge__owner", "chapter__parent"
        ).get(id=crk_id, release_id__in=release_ids)
    except CartridgeReleaseKnowledgePoint.DoesNotExist:
        return JsonResponse({"error": "Knowledge point not found"}, status=404)

    rel_qs_qs = (
        crk.questions.filter(release_id=crk.release_id)
        .select_related(
            "release__cartridge__owner",
            "paper",
            "chapter__parent",
            "raw_image_blob",
            "image_blob",
            "answer_image_blob",
        )
        .prefetch_related("knowledge_points")
    )
    related_qs = [_serialize_cartridge_question(q, simple=True) for q in rel_qs_qs[:20]]
    all_years = sorted({y for y in rel_qs_qs.exclude(year__isnull=True).values_list("year", flat=True)})
    q_types = {}
    for qt in rel_qs_qs.values_list("question_type", flat=True):
        q_types[qt] = q_types.get(qt, 0) + 1
    total_cnt = rel_qs_qs.count()

    exam_stats = {
        "frequency": crk.frequency or total_cnt,
        "years": all_years,
        "recent_year": all_years[-1] if all_years else None,
        "question_types": q_types,
        "total_questions": total_cnt,
    }
    return JsonResponse({
        "id": f"crk-{crk.id}",
        "uid": str(crk.source_uid),
        "name": crk.name,
        "subject": crk.release.cartridge.subject_name,
        "chapter": crk.chapter.name,
        "parent_chapter": crk.chapter.parent.name if crk.chapter.parent else None,
        "importance": crk.importance,
        "frequency": crk.frequency,
        "exam_stats": exam_stats,
        "recent_year": exam_stats["recent_year"],
        "years": all_years,
        "core_formulas": crk.core_formulas,
        "summary_notes": crk.summary_notes,
        "examiner_style": crk.examiner_style,
        "related_questions": related_qs,
        "is_readonly": True,
        "source_meta": build_source_meta_cartridge(crk.release),
    })


@require_http_methods(["GET"])
def api_list_knowledge_points(request):
    """查询当前用户私有学科下的考点列表"""
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return JsonResponse({"total": 0, "results": []})

    subject_name = request.GET.get("subject", "").strip()
    query = request.GET.get("q", "").strip()

    kps = KnowledgePoint.objects.select_related("chapter__subject").filter(
        chapter__subject__owner=user
    )
    if subject_name:
        if subject_name.isdigit():
            kps = kps.filter(chapter__subject_id=int(subject_name))
        else:
            kps = kps.filter(chapter__subject__name__icontains=subject_name)
    if query:
        kps = kps.filter(name__icontains=query)

    kps = kps.order_by("-importance", "-frequency")[:60]

    data = [
        {
            "id": kp.id,
            "name": kp.name,
            "subject": kp.chapter.subject.name,
            "chapter": kp.chapter.name,
            "importance": kp.importance,
            "frequency": kp.frequency,
        }
        for kp in kps
    ]
    return JsonResponse({"total": len(data), "results": data})


# ==============================================================================
# 轻量私有课程管理接口 (Subject / Chapter / KnowledgePoint CRUD)
# ==============================================================================

def _serialize_subject(s, question_count=None):
    return {
        "id": s.id,
        "uid": str(s.uid),
        "name": s.name,
        "code": s.code or "",
        "subject_tag": s.normalized_tag,
        "description": s.description or "",
        "order": s.order,
        "question_count": question_count if question_count is not None else getattr(s, "question_count", 0),
        "created_at": s.created_at.strftime("%Y-%m-%d %H:%M"),
        "updated_at": s.updated_at.strftime("%Y-%m-%d %H:%M"),
    }


def _serialize_chapter(c, question_count=None):
    return {
        "id": c.id,
        "uid": str(c.uid),
        "name": c.name,
        "subject_id": c.subject_id,
        "subject_name": c.subject.name if c.subject_id else "",
        "parent_id": c.parent_id,
        "parent_name": c.parent.name if c.parent_id else None,
        "order": c.order,
        "question_count": question_count if question_count is not None else getattr(c, "question_count", 0),
    }


def _serialize_kp(kp):
    return {
        "id": kp.id,
        "uid": str(kp.uid),
        "name": kp.name,
        "chapter_id": kp.chapter_id,
        "chapter_name": kp.chapter.name if kp.chapter_id else "",
        "subject_id": kp.chapter.subject_id if kp.chapter_id else None,
        "subject_name": kp.chapter.subject.name if kp.chapter_id and kp.chapter.subject_id else "",
        "importance": kp.importance,
        "frequency": kp.frequency,
        "examiner_style": kp.examiner_style or "",
        "core_formulas": kp.core_formulas or "",
        "summary_notes": kp.summary_notes or "",
    }


@csrf_exempt
@require_http_methods(["GET", "POST", "PATCH", "PUT", "DELETE"])
@login_required_api
def api_manage_subjects(request, s_id=None):
    """私有学科 CRUD"""
    user = request.user

    if request.method == "GET":
        qs = (
            Subject.objects.filter(owner=user)
            .annotate(
                question_count=Count(
                    "questions",
                    filter=Q(questions__is_active=True, questions__owner=user),
                    distinct=True,
                )
            )
            .order_by("order", "id")
        )
        if s_id is not None:
            subj = qs.filter(id=s_id).first()
            if not subj:
                return JsonResponse({"error": "学科不存在或无权访问"}, status=404)
            return JsonResponse(_serialize_subject(subj))
        return JsonResponse({"results": [_serialize_subject(s) for s in qs]})

    try:
        payload = _parse_body(request)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    if request.method == "POST":
        name = (payload.get("name") or "").strip()
        if not name:
            return JsonResponse({"error": "学科名称不能为空"}, status=400)
        if Subject.objects.filter(owner=user, name=name).exists():
            return JsonResponse({"error": f"已存在名为「{name}」的学科"}, status=400)
        code = (payload.get("code") or "").strip() or None
        order_val = payload.get("order", 0)
        try:
            order_int = max(int(order_val or 0), 0)
        except (TypeError, ValueError):
            return JsonResponse({"error": "order 必须为非负整数"}, status=400)
        subj = Subject.objects.create(
            owner=user,
            name=name,
            code=code,
            description=(payload.get("description") or "").strip(),
            order=order_int,
        )
        return JsonResponse({"success": True, "subject": _serialize_subject(subj, 0)}, status=201)

    target_id = s_id if s_id is not None else payload.get("id")
    if not target_id or not str(target_id).isdigit():
        return JsonResponse({"error": "缺少有效的学科 ID"}, status=400)
    subj = Subject.objects.filter(id=int(target_id), owner=user).first()
    if not subj:
        return JsonResponse({"error": "学科不存在或无权操作"}, status=404)

    if request.method == "DELETE":
        q_cnt = subj.questions.filter(is_active=True).count()
        if q_cnt > 0:
            return JsonResponse(
                {"error": f"无法删除学科「{subj.name}」：其下仍有 {q_cnt} 道在用题目，请先清空题目。"},
                status=400,
            )
        name = subj.name
        subj.delete()
        return JsonResponse({"success": True, "message": f"学科「{name}」已删除"})

    if "name" in payload:
        new_name = (payload.get("name") or "").strip()
        if not new_name:
            return JsonResponse({"error": "学科名称不能为空"}, status=400)
        if Subject.objects.filter(owner=user, name=new_name).exclude(id=subj.id).exists():
            return JsonResponse({"error": f"已存在名为「{new_name}」的学科"}, status=400)
        subj.name = new_name
    if "code" in payload:
        subj.code = (payload.get("code") or "").strip() or None
    if "description" in payload:
        subj.description = (payload.get("description") or "").strip()
    if "order" in payload:
        try:
            subj.order = max(int(payload.get("order") or 0), 0)
        except (TypeError, ValueError):
            return JsonResponse({"error": "order 必须为非负整数"}, status=400)
    subj.save()
    q_cnt = subj.questions.filter(is_active=True, owner=user).count()
    return JsonResponse({"success": True, "subject": _serialize_subject(subj, q_cnt)})


@csrf_exempt
@require_http_methods(["GET", "POST", "PATCH", "PUT", "DELETE"])
@login_required_api
def api_manage_chapters(request, c_id=None):
    """私有章节 CRUD"""
    user = request.user

    if request.method == "GET":
        qs = (
            Chapter.objects.filter(subject__owner=user)
            .select_related("subject", "parent")
            .annotate(
                question_count=Count(
                    "questions",
                    filter=Q(questions__is_active=True, questions__owner=user),
                    distinct=True,
                )
            )
            .order_by("subject__order", "order", "id")
        )
        if c_id is not None:
            ch = qs.filter(id=c_id).first()
            if not ch:
                return JsonResponse({"error": "章节不存在或无权访问"}, status=404)
            return JsonResponse(_serialize_chapter(ch))

        subject_id = (request.GET.get("subject_id") or request.GET.get("subject") or "").strip()
        if subject_id and subject_id.isdigit():
            qs = qs.filter(subject_id=int(subject_id))
        return JsonResponse({"results": [_serialize_chapter(c) for c in qs]})

    try:
        payload = _parse_body(request)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    if request.method == "POST":
        name = (payload.get("name") or "").strip()
        subject_id = payload.get("subject_id")
        if not name:
            return JsonResponse({"error": "章节名称不能为空"}, status=400)
        if not subject_id or not str(subject_id).isdigit():
            return JsonResponse({"error": "请提供有效的 subject_id"}, status=400)
        subj = Subject.objects.filter(id=int(subject_id), owner=user).first()
        if not subj:
            return JsonResponse({"error": "所属学科不存在或无权操作"}, status=404)

        parent = None
        parent_id = payload.get("parent_id")
        if parent_id not in (None, "", 0, "0"):
            if not str(parent_id).isdigit():
                return JsonResponse({"error": "无效的 parent_id"}, status=400)
            parent = Chapter.objects.filter(id=int(parent_id), subject=subj).first()
            if not parent:
                return JsonResponse({"error": "父级章节不存在或不属于该学科"}, status=404)

        try:
            order_int = max(int(payload.get("order") or 0), 0)
        except (TypeError, ValueError):
            return JsonResponse({"error": "order 必须为非负整数"}, status=400)

        ch = Chapter.objects.create(subject=subj, parent=parent, name=name, order=order_int)
        return JsonResponse({"success": True, "chapter": _serialize_chapter(ch, 0)}, status=201)

    target_id = c_id if c_id is not None else payload.get("id")
    if not target_id or not str(target_id).isdigit():
        return JsonResponse({"error": "缺少有效的章节 ID"}, status=400)
    ch = Chapter.objects.select_related("subject", "parent").filter(
        id=int(target_id), subject__owner=user
    ).first()
    if not ch:
        return JsonResponse({"error": "章节不存在或无权操作"}, status=404)

    if request.method == "DELETE":
        name = ch.name
        ch.delete()
        return JsonResponse({"success": True, "message": f"章节「{name}」已删除"})

    if "name" in payload:
        new_name = (payload.get("name") or "").strip()
        if not new_name:
            return JsonResponse({"error": "章节名称不能为空"}, status=400)
        ch.name = new_name
    if "parent_id" in payload:
        pid = payload.get("parent_id")
        if pid in (None, "", 0, "0"):
            ch.parent = None
        elif str(pid).isdigit():
            if int(pid) == ch.id:
                return JsonResponse({"error": "不能将章节设为自身的父级"}, status=400)
            parent = Chapter.objects.filter(id=int(pid), subject=ch.subject).first()
            if not parent:
                return JsonResponse({"error": "父级章节不存在或不属于同一学科"}, status=404)
            ch.parent = parent
        else:
            return JsonResponse({"error": "无效的 parent_id"}, status=400)
    if "order" in payload:
        try:
            ch.order = max(int(payload.get("order") or 0), 0)
        except (TypeError, ValueError):
            return JsonResponse({"error": "order 必须为非负整数"}, status=400)
    ch.save()
    q_cnt = ch.questions.filter(is_active=True, owner=user).count()
    return JsonResponse({"success": True, "chapter": _serialize_chapter(ch, q_cnt)})


@csrf_exempt
@require_http_methods(["GET", "POST", "PATCH", "PUT", "DELETE"])
@login_required_api
def api_manage_knowledge_points(request, kp_id=None):
    """私有考点 CRUD"""
    user = request.user

    if request.method == "GET":
        qs = KnowledgePoint.objects.filter(chapter__subject__owner=user).select_related(
            "chapter__subject"
        ).order_by("chapter__subject__order", "chapter__order", "-importance", "id")
        if kp_id is not None:
            kp = qs.filter(id=kp_id).first()
            if not kp:
                return JsonResponse({"error": "考点不存在或无权访问"}, status=404)
            return JsonResponse(_serialize_kp(kp))

        chapter_id = (request.GET.get("chapter_id") or "").strip()
        if chapter_id and chapter_id.isdigit():
            qs = qs.filter(chapter_id=int(chapter_id))
        subject_id = (request.GET.get("subject_id") or "").strip()
        if subject_id and subject_id.isdigit():
            qs = qs.filter(chapter__subject_id=int(subject_id))
        return JsonResponse({"results": [_serialize_kp(kp) for kp in qs]})

    try:
        payload = _parse_body(request)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    if request.method == "POST":
        name = (payload.get("name") or "").strip()
        chapter_id = payload.get("chapter_id")
        if not name:
            return JsonResponse({"error": "考点名称不能为空"}, status=400)
        if not chapter_id or not str(chapter_id).isdigit():
            return JsonResponse({"error": "请提供有效的 chapter_id"}, status=400)
        ch = Chapter.objects.select_related("subject").filter(
            id=int(chapter_id), subject__owner=user
        ).first()
        if not ch:
            return JsonResponse({"error": "所属章节不存在或无权操作"}, status=404)

        try:
            importance = min(max(int(payload.get("importance") or 3), 1), 5)
        except (TypeError, ValueError):
            return JsonResponse({"error": "importance 必须为 1~5 的整数"}, status=400)

        kp = KnowledgePoint.objects.create(
            chapter=ch,
            name=name,
            importance=importance,
            examiner_style=payload.get("examiner_style") or "",
            core_formulas=payload.get("core_formulas") or "",
            summary_notes=payload.get("summary_notes") or "",
        )
        return JsonResponse({"success": True, "knowledge_point": _serialize_kp(kp)}, status=201)

    target_id = kp_id if kp_id is not None else payload.get("id")
    if not target_id or not str(target_id).isdigit():
        return JsonResponse({"error": "缺少有效的考点 ID"}, status=400)
    kp = KnowledgePoint.objects.select_related("chapter__subject").filter(
        id=int(target_id), chapter__subject__owner=user
    ).first()
    if not kp:
        return JsonResponse({"error": "考点不存在或无权操作"}, status=404)

    if request.method == "DELETE":
        name = kp.name
        kp.delete()
        return JsonResponse({"success": True, "message": f"考点「{name}」已删除"})

    if "name" in payload:
        new_name = (payload.get("name") or "").strip()
        if not new_name:
            return JsonResponse({"error": "考点名称不能为空"}, status=400)
        kp.name = new_name
    if "chapter_id" in payload and payload.get("chapter_id"):
        cid = payload.get("chapter_id")
        if not str(cid).isdigit():
            return JsonResponse({"error": "无效的 chapter_id"}, status=400)
        ch = Chapter.objects.select_related("subject").filter(
            id=int(cid), subject__owner=user
        ).first()
        if not ch:
            return JsonResponse({"error": "目标章节不存在或无权操作"}, status=404)
        kp.chapter = ch
    if "importance" in payload and payload.get("importance") not in (None, ""):
        try:
            kp.importance = min(max(int(payload.get("importance")), 1), 5)
        except (TypeError, ValueError):
            return JsonResponse({"error": "importance 必须为 1~5 的整数"}, status=400)
    for field_name in ("examiner_style", "core_formulas", "summary_notes"):
        if field_name in payload and payload.get(field_name) is not None:
            setattr(kp, field_name, payload.get(field_name))
    kp.save()
    return JsonResponse({"success": True, "knowledge_point": _serialize_kp(kp)})
