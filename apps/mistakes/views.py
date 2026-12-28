# -*- coding: utf-8 -*-
"""
错题本 API 视图 (Mistake Records)

参数校验与响应序列化统一收口至 apps.mistakes.schemas，
视图层聚焦权限隔离、查询装配与业务编排。
"""
import json
from collections import defaultdict

from django.core.paginator import Paginator
from django.db import models
from django.db.models.deletion import ProtectedError
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from apps.cartridges.models import CartridgeReleaseQuestion
from apps.cartridges.services.scope_service import get_visible_releases, normalize_subject_tag
from apps.common.schemas import SchemaValidationError, parse_json_body, parse_query_params
from apps.common.services.recycle_service import recycle_delete
from apps.common.views_auth import login_required_api
from apps.curriculum.models import Chapter, Subject
from apps.questions.models import ExamQuestion
from .models import MistakeRecord, MistakeSource
from .schemas import (
    MistakeListQuery,
    MistakePatchPayload,
    MistakeReviewPayload,
    MistakeSourceCreatePayload,
    MistakeSourceUpdatePayload,
    VALID_REASON_TYPES,
    get_start_of_week,
    serialize_mistake,
    serialize_mistake_source,
)

# 向后兼容别名：exams/views_api.py、apps/common/views.py 与 apps/curriculum/views_mindmap.py 引用此符号
_serialize_mistake = serialize_mistake


def _get_request_user(request):
    """获取当前已认证用户"""
    user = getattr(request, "user", None)
    if user and user.is_authenticated:
        return user
    return None


def _get_user_mistake(user, m_id: int, *, detailed: bool = False) -> MistakeRecord:
    """按用户权限隔离加载指定错题记录"""
    qs = MistakeRecord.objects
    if detailed:
        qs = qs.select_related(
            "subject",
            "source",
            "question__owner",
            "question__subject",
            "question__chapter__parent",
            "question__paper__category",
            "cartridge_question__release__cartridge__owner",
            "cartridge_question__paper",
            "cartridge_question__chapter__parent",
            "cartridge_question__raw_image_blob",
            "cartridge_question__image_blob",
            "cartridge_question__answer_image_blob",
        ).prefetch_related("knowledge_points", "question__knowledge_points", "cartridge_question__knowledge_points")
    if not user.is_superuser:
        qs = qs.filter(user=user)
    return qs.get(id=m_id)


@require_http_methods(["GET"])
def api_list_mistakes(request):
    """错题本列表检索与多维筛选 (支持当周错题与周度攻坚筛选，用户强隔离)"""
    try:
        query = parse_query_params(request, MistakeListQuery)
    except SchemaValidationError as exc:
        return exc.to_response()

    user = _get_request_user(request)
    if not user:
        return JsonResponse({"total": 0, "page": 1, "num_pages": 1, "results": []})

    qs = MistakeRecord.objects.select_related(
        "subject",
        "source",
        "question__owner",
        "question__subject",
        "question__chapter__parent",
        "question__paper__category",
        "cartridge_question__release__cartridge__owner",
        "cartridge_question__paper",
        "cartridge_question__chapter__parent",
        "cartridge_question__raw_image_blob",
        "cartridge_question__image_blob",
        "cartridge_question__answer_image_blob",
    ).prefetch_related(
        "knowledge_points", "question__knowledge_points", "cartridge_question__knowledge_points"
    ).filter(user=user)

    start_of_week = get_start_of_week()

    if query.this_week:
        qs = qs.filter(created_at__gte=start_of_week)
    if query.week_due or query.due_today:
        qs = qs.filter(is_resolved=False)
    if query.week is not None:
        qs = qs.filter(week_number=query.week)
    if query.starred:
        qs = qs.filter(is_starred=True)
    if query.resolved is not None:
        qs = qs.filter(is_resolved=query.resolved)
    if query.mastery is not None:
        qs = qs.filter(mastery_level=query.mastery)
    if query.reason:
        qs = qs.filter(error_reason_type=query.reason)

    # 错题来源独立键/分类筛选 (兼容 source_id 与 source_category 字符串)
    source_val = query.source or query.source_id
    if source_val:
        if source_val.isdigit():
            qs = qs.filter(source_id=int(source_val))
        else:
            qs = qs.filter(
                models.Q(source__name__icontains=source_val)
                | models.Q(source_category__icontains=source_val)
            )

    if query.source_category:
        qs = qs.filter(
            models.Q(source__name=query.source_category)
            | models.Q(source_category=query.source_category)
        )

    if query.subject:
        if query.subject.isdigit():
            s_id = int(query.subject)
            qs = qs.filter(models.Q(subject_id=s_id) | models.Q(question__subject_id=s_id))
        elif query.subject.startswith("crg-") and query.subject[4:].isdigit():
            rel_id = int(query.subject[4:])
            qs = qs.filter(
                models.Q(cartridge_question__release_id=rel_id)
                | models.Q(question_snapshot__release_id=rel_id)
            )
        else:
            qs = qs.filter(
                models.Q(subject__name__icontains=query.subject)
                | models.Q(question__subject__name__icontains=query.subject)
            )

    if query.chapter is not None:
        child_ids = list(Chapter.objects.filter(parent_id=query.chapter).values_list("id", flat=True))
        qs = qs.filter(
            models.Q(question__chapter_id=query.chapter)
            | models.Q(question__chapter_id__in=child_ids)
        )

    if query.search:
        qs = qs.filter(
            models.Q(custom_content__icontains=query.search)
            | models.Q(my_mistake_detail__icontains=query.search)
            | models.Q(takeaway_notes__icontains=query.search)
            | models.Q(question__content__icontains=query.search)
            | models.Q(question__question_number__icontains=query.search)
            | models.Q(knowledge_points__name__icontains=query.search)
        ).distinct()

    qs = qs.order_by("is_resolved", "-is_starred", "-created_at")

    paginator = Paginator(qs, query.page_size)
    curr_page = paginator.get_page(query.page)

    return JsonResponse({
        "total": paginator.count,
        "page": query.page,
        "num_pages": paginator.num_pages,
        "results": [serialize_mistake(m, start_of_week=start_of_week) for m in curr_page],
    })


@csrf_exempt
@require_http_methods(["GET", "PATCH", "POST"])
def api_get_mistake_detail(request, m_id):
    """错题详情读取与快速编辑更新 (用户权限校验 + Pydantic 参数校验)"""
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    try:
        m = _get_user_mistake(user, m_id, detailed=True)
    except MistakeRecord.DoesNotExist:
        return JsonResponse({"error": "Mistake not found"}, status=404)

    if request.method in ["PATCH", "POST"]:
        try:
            payload = parse_json_body(request, MistakePatchPayload, allow_empty=True)
        except SchemaValidationError as exc:
            return exc.to_response()

        fields = payload.model_fields_set
        update_fields: list[str] = []

        direct_fields = (
            "mastery_level",
            "error_reason_type",
            "my_mistake_detail",
            "takeaway_notes",
            "custom_answer",
            "custom_content",
            "is_starred",
        )
        for field_name in direct_fields:
            if field_name in fields:
                setattr(m, field_name, getattr(payload, field_name))
                update_fields.append(field_name)

        if "is_resolved" in fields:
            m.is_resolved = payload.is_resolved
            if m.is_resolved and m.mastery_level < 3:
                m.mastery_level = 3
                if "mastery_level" not in update_fields:
                    update_fields.append("mastery_level")
            update_fields.append("is_resolved")

        if "source_id" in fields:
            if payload.source_id:
                src_qs = MistakeSource.objects.filter(id=payload.source_id)
                if not user.is_superuser:
                    src_qs = src_qs.filter(user=user)
                src = src_qs.first()
                if not src:
                    return JsonResponse({"error": "错题来源不存在或无权绑定"}, status=404)
                m.source = src
                m.source_category = src.name
                update_fields.extend(["source", "source_category"])
            else:
                m.source = None
                m.source_category = payload.source_category if "source_category" in fields else ""
                update_fields.extend(["source", "source_category"])
        elif "source_category" in fields:
            m.source_category = payload.source_category
            update_fields.append("source_category")

        if update_fields:
            m.save(update_fields=update_fields)

    return JsonResponse(serialize_mistake(m))


@csrf_exempt
@require_http_methods(["POST"])
def api_review_mistake(request, m_id):
    """周末复盘打卡 (+掌握度/推荐周末复查节点)"""
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"error": "Unauthorized"}, status=401)
    try:
        m = _get_user_mistake(user, m_id)
    except MistakeRecord.DoesNotExist:
        return JsonResponse({"error": "Mistake not found"}, status=404)

    try:
        payload = parse_json_body(request, MistakeReviewPayload, allow_empty=True)
    except SchemaValidationError as exc:
        return exc.to_response()

    m.mark_reviewed(mastered=payload.mastered)
    return JsonResponse({"success": True, "mistake": serialize_mistake(m)})


@csrf_exempt
@require_http_methods(["POST"])
def api_toggle_star_mistake(request, m_id):
    """切换错题重点星标"""
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"error": "Unauthorized"}, status=401)
    try:
        m = _get_user_mistake(user, m_id)
    except MistakeRecord.DoesNotExist:
        return JsonResponse({"error": "Mistake not found"}, status=404)

    m.is_starred = not m.is_starred
    m.save(update_fields=["is_starred"])
    return JsonResponse({"success": True, "is_starred": m.is_starred})


@csrf_exempt
@require_http_methods(["POST"])
def api_toggle_resolve_mistake(request, m_id):
    """切换错题已攻克状态"""
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"error": "Unauthorized"}, status=401)
    try:
        m = _get_user_mistake(user, m_id)
    except MistakeRecord.DoesNotExist:
        return JsonResponse({"error": "Mistake not found"}, status=404)

    m.is_resolved = not m.is_resolved
    if m.is_resolved:
        m.mastery_level = 3
    m.save(update_fields=["is_resolved", "mastery_level"])
    return JsonResponse({"success": True, "is_resolved": m.is_resolved, "mastery_level": m.mastery_level})


@csrf_exempt
@require_http_methods(["POST"])
def api_intake_mistake(request):
    """
    HTTP POST 接口：录入错题与真题
    支持 JSON Body 或 Multipart Form-Data (含文件上传，自动绑定当前操作用户)
    """
    from exams.services.intake_service import intake_mistake

    user = _get_request_user(request)
    try:
        image_source = None
        payload = {}

        if request.content_type and "application/json" in request.content_type:
            payload = json.loads(request.body.decode("utf-8"))
            if not isinstance(payload, dict):
                return JsonResponse({"success": False, "error": "JSON 请求体必须为对象"}, status=400)
            image_source = payload.get("image_base64") or payload.get("image_path")
        else:
            payload = request.POST.dict()
            for json_field in ("knowledge_points", "options"):
                if json_field in payload:
                    try:
                        payload[json_field] = json.loads(payload[json_field])
                    except Exception:
                        pass
            if "image" in request.FILES:
                image_source = request.FILES["image"]

        dual_write = str(payload.get("dual_write", "true")).lower() in ["true", "1", "yes"]
        res = intake_mistake(
            payload=payload,
            image_source=image_source,
            dual_write_exam=dual_write,
            user=user,
        )
        return JsonResponse(res, status=201 if res.get("success") else 400)
    except Exception as exc:
        return JsonResponse({"success": False, "error": str(exc)}, status=400)


@require_http_methods(["GET"])
def api_list_mistake_sources(request):
    """获取当前用户可见的私有错题来源/错题本列表（单次聚合统计，避免 N+1 查询）"""
    user = _get_request_user(request)
    qs = MistakeSource.objects.select_related("subject", "user").filter(is_active=True)
    if user and not user.is_superuser:
        qs = qs.filter(user=user)
    elif not user:
        qs = qs.none()

    sorted_sources = sorted(
        qs,
        key=lambda s: (
            s.order,
            0 if (user and s.user_id == getattr(user, "id", None)) else 1,
            s.id,
        ),
    )

    # 一次性拉取当前用户错题的 (id, source_id, source_category)，避免循环内 N+1 count 查询
    by_source_id: dict[int, set[int]] = defaultdict(set)
    by_category: dict[str, set[int]] = defaultdict(set)
    if user and sorted_sources:
        for m_id, src_id, src_cat in MistakeRecord.objects.filter(user=user).values_list(
            "id", "source_id", "source_category"
        ):
            if src_id is not None:
                by_source_id[src_id].add(m_id)
            if src_cat:
                by_category[src_cat].add(m_id)

    seen_names: set[str] = set()
    results = []
    for source in sorted_sources:
        clean_name = (source.name or "").strip()
        if not clean_name or clean_name in seen_names:
            continue
        seen_names.add(clean_name)
        matched_ids = by_source_id.get(source.id, set()) | by_category.get(clean_name, set())
        results.append(
            serialize_mistake_source(
                source,
                user,
                len(matched_ids),
                clean_name=clean_name,
                include_order=True,
            )
        )

    return JsonResponse({"results": results, "total": len(results)})


@csrf_exempt
@require_http_methods(["POST"])
def api_create_mistake_source(request):
    """当前登录用户创建自定义错题来源/错题本"""
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    try:
        payload = parse_json_body(request, MistakeSourceCreatePayload, allow_empty=False)
    except SchemaValidationError as exc:
        return exc.to_response()

    if MistakeSource.objects.filter(user=user, name=payload.name).exists():
        return JsonResponse({"error": f"已存在名为「{payload.name}」的错题来源"}, status=400)

    subject = Subject.objects.filter(id=payload.subject_id).first() if payload.subject_id else None
    source = MistakeSource.objects.create(
        user=user,
        name=payload.name,
        code=payload.code,
        subject=subject,
        icon=payload.icon,
        badge_color=payload.badge_color,
        description=payload.description,
        order=payload.order,
    )
    return JsonResponse(
        {
            "success": True,
            "source": serialize_mistake_source(source, user, 0, include_order=False),
        },
        status=201,
    )


@csrf_exempt
@require_http_methods(["GET", "PATCH", "PUT", "DELETE"])
def api_manage_mistake_source(request, s_id):
    """获取、编辑或删除特定自定义错题来源 (仅创建者或超级管理员有权操作)"""
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    try:
        qs = MistakeSource.objects.select_related("subject", "user")
        source = qs.get(id=s_id) if user.is_superuser else qs.get(id=s_id, user=user)
    except MistakeSource.DoesNotExist:
        return JsonResponse({"error": "错题来源不存在或无权操作"}, status=404)

    if request.method == "DELETE":
        name = source.name
        try:
            batch = recycle_delete(source, user=user, source="web")
        except ProtectedError:
            count = source.mistakes.count()
            return JsonResponse(
                {
                    "error": f"无法删除错题本【{name}】：该题本下当前仍含有 {count} 道错题！必须先转移或清空所有错题后方可删除。",
                },
                status=400,
            )
        return JsonResponse({
            "success": True,
            "message": f"成功删除错题来源「{name}」",
            "recycle_batch_id": batch.id,
        })

    if request.method in ["PATCH", "PUT"]:
        try:
            payload = parse_json_body(request, MistakeSourceUpdatePayload, allow_empty=True)
        except SchemaValidationError as exc:
            return exc.to_response()

        fields = payload.model_fields_set
        if "name" in fields and payload.name:
            if MistakeSource.objects.filter(user=source.user, name=payload.name).exclude(id=source.id).exists():
                return JsonResponse({"error": f"已存在名为「{payload.name}」的错题来源"}, status=400)
            source.name = payload.name
        if "icon" in fields:
            source.icon = payload.icon
        if "badge_color" in fields:
            source.badge_color = payload.badge_color
        if "description" in fields:
            source.description = payload.description
        if "order" in fields:
            source.order = payload.order
        if "subject_id" in fields:
            source.subject = (
                Subject.objects.filter(id=payload.subject_id).first() if payload.subject_id else None
            )
        source.save()

    count = source.mistakes.filter(user=user).count() if not user.is_superuser else source.mistakes.count()
    return JsonResponse(serialize_mistake_source(source, user, count, include_order=False))


@csrf_exempt
@require_http_methods(["POST"])
@login_required_api
def api_create_mistake_from_question(request):
    """
    一键从本人私有题或已插卡带快照题记为错题。
    卡带题自动落盘完整 question_snapshot，拔卡/卸载后仍 100% 完整可读。
    """
    user = request.user
    try:
        payload = json.loads(request.body.decode("utf-8")) if request.body else {}
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"error": "无效的 JSON 请求体"}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"error": "JSON 请求体必须为对象"}, status=400)

    ref_id = str(payload.get("ref_id") or "").strip()
    raw_q_id = payload.get("question_id")
    raw_crq_id = payload.get("cartridge_question_id")

    target_kind = None
    target_pk = None
    if ref_id:
        if ref_id.startswith("crq-") and ref_id[4:].isdigit():
            target_kind = "crq"
            target_pk = int(ref_id[4:])
        elif ref_id.isdigit():
            target_kind = "q"
            target_pk = int(ref_id)
        else:
            return JsonResponse({"error": f"无效的 ref_id: {ref_id}"}, status=400)
    elif raw_crq_id not in (None, "") and str(raw_crq_id).isdigit():
        target_kind = "crq"
        target_pk = int(raw_crq_id)
    elif raw_q_id not in (None, "") and str(raw_q_id).isdigit():
        target_kind = "q"
        target_pk = int(raw_q_id)
    else:
        return JsonResponse({"error": "请提供 ref_id、question_id 或 cartridge_question_id"}, status=400)

    error_reason_type = (payload.get("error_reason_type") or "CONCEPT").strip()
    if error_reason_type not in VALID_REASON_TYPES:
        error_reason_type = "CONCEPT"
    my_mistake_detail = payload.get("my_mistake_detail") or ""
    takeaway_notes = payload.get("takeaway_notes") or ""
    is_starred = bool(payload.get("is_starred", False))

    # 解析错题来源 (严格限定本人私有来源)
    src_obj = None
    src_cat = (payload.get("source_category") or "").strip()
    raw_source_id = payload.get("source_id")
    if raw_source_id not in (None, "", 0, "0"):
        if not str(raw_source_id).isdigit():
            return JsonResponse({"error": "无效的 source_id"}, status=400)
        src_obj = MistakeSource.objects.filter(id=int(raw_source_id), user=user).first()
        if not src_obj:
            return JsonResponse({"error": "错题来源不存在或无权绑定"}, status=404)
        src_cat = src_obj.name

    type_display_map = dict(ExamQuestion.TYPE_CHOICES)

    if target_kind == "crq":
        releases = get_visible_releases(user, scope_mode="all")
        release_ids = [r.id for r in releases]
        crq = (
            CartridgeReleaseQuestion.objects.select_related(
                "release__cartridge__owner",
                "paper",
                "chapter__parent",
                "raw_image_blob",
                "image_blob",
                "answer_image_blob",
            )
            .prefetch_related("knowledge_points")
            .filter(id=target_pk, release_id__in=release_ids)
            .first()
        )
        if not crq:
            return JsonResponse({"error": "卡带题目不存在或未挂载对应卡带"}, status=404)

        rel = crq.release
        cartridge = rel.cartridge
        from_cartridge = {
            "cartridge_id": cartridge.id,
            "cartridge_title": cartridge.title,
            "version": rel.version,
            "subject_tag": cartridge.subject_tag,
            "subject_name": cartridge.subject_name,
            "author_username": cartridge.owner.username if cartridge.owner_id else "",
            "cover_icon": cartridge.cover_icon,
            "cover_color": cartridge.cover_color,
        }
        snapshot = {
            "id": f"crq-{crq.id}",
            "ref_id": f"crq-{crq.id}",
            "uid": str(crq.source_uid),
            "cartridge_question_id": crq.id,
            "subject": {
                "id": None,
                "name": cartridge.subject_name,
                "code": cartridge.subject_tag,
            },
            "chapter": {
                "id": f"crc-{crq.chapter.id}",
                "name": crq.chapter.name,
                "parent_name": crq.chapter.parent.name if crq.chapter.parent else None,
            } if crq.chapter else None,
            "year": crq.year,
            "paper": {
                "id": crq.paper_id,
                "category_name": crq.paper.category_name,
                "sequence": crq.paper.sequence,
            } if crq.paper else None,
            "page": crq.page,
            "question_number": crq.question_number,
            "question_type": crq.question_type,
            "question_type_display": crq.question_type_display or type_display_map.get(
                crq.question_type, crq.question_type
            ),
            "score": str(crq.score),
            "difficulty": crq.difficulty,
            "content": crq.content,
            "options": crq.options or {},
            "sub_questions": crq.sub_questions or [],
            "raw_image": crq.raw_image_blob.url if crq.raw_image_blob else None,
            "image": crq.image_blob.url if crq.image_blob else None,
            "answer_image": crq.answer_image_blob.url if crq.answer_image_blob else None,
            "answer": crq.answer or "",
            "analysis": crq.analysis or "",
            "trap_analysis": crq.trap_analysis or "",
            "source": crq.source or "",
            "truncation_type": crq.truncation_type or "NONE",
            "knowledge_points": [
                {
                    "id": f"crk-{kp.id}",
                    "name": kp.name,
                    "importance": kp.importance,
                    "frequency": kp.frequency,
                }
                for kp in crq.knowledge_points.all()
            ],
            "from_cartridge": from_cartridge,
        }

        norm_tag = normalize_subject_tag(cartridge.subject_tag or cartridge.subject_name)
        matched_subject = None
        if norm_tag:
            matched_subject = Subject.objects.filter(
                owner=user, code__iexact=norm_tag
            ).first()
        if not matched_subject and cartridge.subject_name:
            matched_subject = Subject.objects.filter(
                owner=user, name=cartridge.subject_name
            ).first()

        mistake = MistakeRecord.objects.create(
            user=user,
            cartridge_question=crq,
            question_snapshot=snapshot,
            subject=matched_subject,
            source=src_obj,
            source_category=src_cat,
            error_reason_type=error_reason_type,
            my_mistake_detail=my_mistake_detail,
            takeaway_notes=takeaway_notes,
            is_starred=is_starred,
        )
    else:
        q = (
            ExamQuestion.objects.select_related("subject")
            .prefetch_related("knowledge_points")
            .filter(id=target_pk, owner=user, is_active=True)
            .first()
        )
        if not q:
            return JsonResponse({"error": "题目不存在或无权操作"}, status=404)

        mistake = MistakeRecord.objects.create(
            user=user,
            question=q,
            subject=q.subject,
            source=src_obj,
            source_category=src_cat,
            error_reason_type=error_reason_type,
            my_mistake_detail=my_mistake_detail,
            takeaway_notes=takeaway_notes,
            is_starred=is_starred,
        )
        kps = list(q.knowledge_points.all())
        if kps:
            mistake.knowledge_points.set(kps)

    mistake = _get_user_mistake(user, mistake.id, detailed=True)
    return JsonResponse({"success": True, "mistake": serialize_mistake(mistake)}, status=201)
