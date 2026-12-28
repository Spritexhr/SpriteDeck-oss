# -*- coding: utf-8 -*-
"""
学科笔记 API 视图与序列化器 (Subject Notes / Sparks)

支持完全平等的 UGC 私有隔离 + 已插卡带快照笔记只读融合。
"""
import json
import re
from django.db import models
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from apps.cartridges.models import (
    CartridgeReleaseChapter,
    CartridgeReleaseNote,
    CartridgeReleaseQuestion,
)
from apps.cartridges.services.scope_service import (
    build_source_meta_cartridge,
    build_source_meta_personal,
    get_personal_uid_set,
    get_visible_releases,
    normalize_subject_tag,
    parse_scope,
)
from apps.common.services.recycle_service import recycle_delete
from apps.curriculum.models import Chapter, KnowledgePoint, Subject
from apps.mistakes.models import MistakeRecord
from apps.questions.models import ExamQuestion
from .models import SubjectSpark

_NOTE_TYPE_DISPLAY_MAP = dict(SubjectSpark.NOTE_TYPE_CHOICES)
_SPARK_TYPE_DISPLAY_MAP = dict(SubjectSpark.SPARK_TYPE_CHOICES)


def _serialize_bound_question(q):
    """序列化笔记绑定的个人题库/试卷题目摘要"""
    paper = getattr(q, "paper", None)
    if paper and getattr(paper, "category", None):
        paper_label = f"{paper.category.name} · {paper.sequence}"
    else:
        paper_label = q.source or ""
    img_url = None
    if q.raw_image:
        img_url = q.raw_image.url
    elif q.image:
        img_url = q.image.url
    return {
        "id": q.id,
        "is_readonly": False,
        "is_installed": True,
        "paper_label": paper_label,
        "question_number": q.question_number or "",
        "question_type_display": q.get_question_type_display(),
        "preview": (q.content or "").strip()[:140] or "暂无题干详情",
        "image": img_url,
        "subject_name": q.subject.name if q.subject else "",
        "year": q.year,
    }


def _serialize_bound_cartridge_question(crq, visible_release_ids):
    """序列化笔记绑定的卡带只读快照题目摘要（拔卡后标记 is_installed=False 防死链）"""
    paper = getattr(crq, "paper", None)
    if paper:
        paper_label = f"{paper.category_name} · {paper.sequence}"
    else:
        paper_label = crq.source or crq.release.cartridge.title
    img_url = None
    if crq.raw_image_blob:
        img_url = crq.raw_image_blob.url
    elif crq.image_blob:
        img_url = crq.image_blob.url
    return {
        "id": f"crq-{crq.id}",
        "is_readonly": True,
        "is_installed": crq.release_id in visible_release_ids,
        "paper_label": paper_label,
        "question_number": crq.question_number or "",
        "question_type_display": crq.question_type_display or crq.question_type,
        "preview": (crq.content or "").strip()[:140] or "暂无题干详情",
        "image": img_url,
        "subject_name": crq.release.cartridge.subject_name,
        "year": crq.year,
    }


def _serialize_spark(s, visible_release_ids=None):
    """序列化学科笔记 / Spark 灵感"""
    img = s.image.url if s.image else None
    if visible_release_ids is None:
        if s.user_id:
            visible_release_ids = {r.id for r in get_visible_releases(s.user, scope_mode="all")}
        else:
            visible_release_ids = set()

    related_mistakes = []
    for m in s.related_mistakes.all():
        preview_text = ""
        if m.custom_content:
            preview_text = m.custom_content.strip()[:140]
        elif m.question and m.question.content:
            preview_text = m.question.content.strip()[:140]

        img_url = None
        if m.custom_image:
            img_url = m.custom_image.url
        elif m.question and m.question.raw_image:
            img_url = m.question.raw_image.url
        elif m.question and m.question.image:
            img_url = m.question.image.url

        source_name = m.source.name if m.source else (m.source_category or "未知来源")

        related_mistakes.append({
            "id": m.id,
            "preview": preview_text or "暂无题干详情",
            "image": img_url,
            "error_reason_type": m.error_reason_type,
            "error_reason_type_display": m.get_error_reason_type_display(),
            "mastery_level": m.mastery_level,
            "mastery_level_display": m.get_mastery_level_display(),
            "source_name": source_name,
            "question_id": m.question.id if m.question else None,
        })

    related_questions = [
        _serialize_bound_question(q) for q in s.related_questions.all()
    ] + [
        _serialize_bound_cartridge_question(crq, visible_release_ids)
        for crq in s.related_cartridge_questions.all()
    ]

    return {
        "id": s.id,
        "ref_id": str(s.id),
        "uid": str(s.uid),
        "is_readonly": False,
        "source_meta": build_source_meta_personal(s.user),
        "title": s.title,
        "note_type": s.note_type,
        "note_type_display": s.get_note_type_display(),
        "subject": {"id": s.subject.id, "name": s.subject.name} if s.subject else None,
        "chapter": {"id": s.chapter.id, "name": s.chapter.name} if s.chapter else None,
        "content": s.content,
        "image": img,
        "related_mistakes": related_mistakes,
        "mistake_ids": [m["id"] for m in related_mistakes],
        "related_questions": related_questions,
        "question_ids": [q["id"] for q in related_questions],
        "created_at": s.created_at.strftime("%Y-%m-%d %H:%M"),
        "updated_at": s.updated_at.strftime("%Y-%m-%d %H:%M"),
        # 向后兼容旧字段
        "spark_type": s.spark_type,
        "spark_type_display": s.get_spark_type_display(),
        "spark_rating": s.spark_rating,
        "status": s.status,
        "status_display": s.get_status_display(),
        "knowledge_points": [
            {
                "id": kp.id,
                "name": kp.name,
                "subject_id": kp.chapter.subject_id if kp.chapter_id else None,
                "subject_name": kp.chapter.subject.name if kp.chapter_id and kp.chapter.subject_id else "",
                "chapter_name": kp.chapter.name if kp.chapter_id else "",
            }
            for kp in s.knowledge_points.all()
        ],
    }


def _serialize_cartridge_note(n, visible_release_ids=None):
    """序列化已插卡带中的只读快照笔记，结构与 _serialize_spark 完全一致"""
    release = n.release
    cartridge = release.cartridge
    created_str = release.created_at.strftime("%Y-%m-%d %H:%M")
    if visible_release_ids is None:
        visible_release_ids = {n.release_id}

    related_questions = [
        _serialize_bound_cartridge_question(crq, visible_release_ids)
        for crq in n.related_questions.all()
    ]

    return {
        "id": f"crn-{n.id}",
        "ref_id": f"crn-{n.id}",
        "uid": str(n.source_uid),
        "cartridge_note_id": n.id,
        "is_readonly": True,
        "source_meta": build_source_meta_cartridge(release),
        "title": n.title,
        "note_type": n.note_type,
        "note_type_display": _NOTE_TYPE_DISPLAY_MAP.get(n.note_type, n.note_type),
        "subject": {
            "id": None,
            "name": cartridge.subject_name,
            "code": cartridge.subject_tag,
        },
        "chapter": {"id": f"crc-{n.chapter.id}", "name": n.chapter.name} if n.chapter else None,
        "content": n.content,
        "image": n.image_blob.url if n.image_blob else None,
        "related_mistakes": [],
        "mistake_ids": [],
        "related_questions": related_questions,
        "question_ids": [q["id"] for q in related_questions],
        "created_at": created_str,
        "updated_at": created_str,
        "spark_type": n.spark_type,
        "spark_type_display": _SPARK_TYPE_DISPLAY_MAP.get(n.spark_type, n.spark_type),
        "spark_rating": 3,
        "status": "CRYSTALLIZED",
        "status_display": "💎 卡带收录",
        "knowledge_points": [
            {
                "id": f"crk-{kp.id}",
                "name": kp.name,
                "chapter_name": kp.chapter.name if kp.chapter_id else "",
            }
            for kp in n.knowledge_points.all()
        ],
    }


def _get_request_user(request):
    """获取当前已认证用户"""
    u = getattr(request, "user", None)
    if u and u.is_authenticated:
        return u
    return None


@require_http_methods(["GET"])
def api_list_sparks(request):
    """学科笔记列表（严格私有隔离 + 已插卡带快照笔记只读融合）"""
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"results": []})

    scope_mode, cartridge_id = parse_scope(request)
    releases = get_visible_releases(user, scope_mode=scope_mode, cartridge_id=cartridge_id)
    release_ids = [r.id for r in releases]
    all_visible_release_ids = {r.id for r in get_visible_releases(user, scope_mode="all")}

    if scope_mode == "cartridge":
        p_qs = SubjectSpark.objects.none()
    else:
        p_qs = (
            SubjectSpark.objects.select_related("user", "subject", "chapter")
            .prefetch_related(
                "knowledge_points__chapter__subject",
                "related_mistakes__question",
                "related_mistakes__source",
                "related_mistakes__subject",
                "related_questions__subject",
                "related_questions__paper__category",
                "related_cartridge_questions__release__cartridge",
                "related_cartridge_questions__paper",
                "related_cartridge_questions__raw_image_blob",
                "related_cartridge_questions__image_blob",
            )
            .filter(user=user)
        )

    if release_ids:
        c_qs = (
            CartridgeReleaseNote.objects.select_related(
                "release__cartridge__owner", "chapter", "image_blob"
            )
            .prefetch_related(
                "knowledge_points__chapter",
                "related_questions__release__cartridge",
                "related_questions__paper",
                "related_questions__raw_image_blob",
                "related_questions__image_blob",
            )
            .filter(release_id__in=release_ids)
        )
        if scope_mode != "cartridge":
            personal_spark_uids = get_personal_uid_set(user, SubjectSpark, owner_field="user")
            if personal_spark_uids:
                c_qs = c_qs.exclude(source_uid__in=personal_spark_uids)
    else:
        c_qs = CartridgeReleaseNote.objects.none()

    search = (request.GET.get("search") or "").strip()
    if search:
        sq = models.Q(title__icontains=search) | models.Q(content__icontains=search)
        p_qs = p_qs.filter(sq)
        c_qs = c_qs.filter(sq)

    spark_id = (request.GET.get("id") or request.GET.get("spark_id") or "").strip()
    if spark_id:
        if spark_id.startswith("crn-") and spark_id[4:].isdigit():
            p_qs = p_qs.none()
            c_qs = c_qs.filter(id=int(spark_id[4:]))
        elif spark_id.isdigit():
            p_qs = p_qs.filter(id=int(spark_id))
            c_qs = c_qs.none()
        else:
            p_qs = p_qs.none()
            c_qs = c_qs.none()

    note_type = (request.GET.get("note_type") or "").strip()
    if note_type:
        p_qs = p_qs.filter(note_type=note_type)
        c_qs = c_qs.filter(note_type=note_type)

    subject_tag_raw = (request.GET.get("subject_tag") or "").strip()
    if subject_tag_raw:
        norm_tag = normalize_subject_tag(subject_tag_raw) or subject_tag_raw.lower()
        p_qs = p_qs.filter(
            models.Q(subject__code__iexact=norm_tag)
            | models.Q(subject__code__iexact=subject_tag_raw)
            | models.Q(subject__name__iexact=subject_tag_raw)
        )
        c_qs = c_qs.filter(
            models.Q(release__cartridge__subject_tag__iexact=norm_tag)
            | models.Q(release__cartridge__subject_tag__iexact=subject_tag_raw)
        )

    subject_val = (request.GET.get("subject") or "").strip()
    if subject_val:
        if subject_val.startswith("crg-") and subject_val[4:].isdigit():
            p_qs = p_qs.none()
            c_qs = c_qs.filter(release_id=int(subject_val[4:]))
        elif subject_val.isdigit():
            sub_id = int(subject_val)
            p_qs = p_qs.filter(subject_id=sub_id)
            sub_obj = Subject.objects.filter(owner=user, id=sub_id).first()
            if sub_obj:
                sub_tag = normalize_subject_tag(sub_obj.code or sub_obj.name) or sub_obj.normalized_tag
                c_qs = c_qs.filter(
                    models.Q(release__cartridge__subject_tag__iexact=sub_tag)
                    | models.Q(release__cartridge__subject_name__iexact=sub_obj.name)
                )
            else:
                c_qs = c_qs.none()
        else:
            norm_s = normalize_subject_tag(subject_val) or subject_val.lower()
            p_qs = p_qs.filter(
                models.Q(subject__name__icontains=subject_val)
                | models.Q(subject__code__iexact=subject_val)
                | models.Q(subject__code__iexact=norm_s)
            )
            c_qs = c_qs.filter(
                models.Q(release__cartridge__subject_name__icontains=subject_val)
                | models.Q(release__cartridge__subject_tag__iexact=subject_val)
                | models.Q(release__cartridge__subject_tag__iexact=norm_s)
            )

    chapter_raw = (request.GET.get("chapter") or "").strip()
    if chapter_raw:
        if chapter_raw.startswith("crc-") and chapter_raw[4:].isdigit():
            p_qs = p_qs.none()
            crc_id = int(chapter_raw[4:])
            child_ids = list(
                CartridgeReleaseChapter.objects.filter(
                    parent_id=crc_id, release_id__in=release_ids
                ).values_list("id", flat=True)
            )
            c_qs = c_qs.filter(models.Q(chapter_id=crc_id) | models.Q(chapter_id__in=child_ids))
        elif chapter_raw.isdigit():
            p_qs = p_qs.filter(chapter_id=int(chapter_raw))
            c_qs = c_qs.none()

    stype = (request.GET.get("type") or "").strip()
    if stype:
        p_qs = p_qs.filter(spark_type=stype)
        c_qs = c_qs.filter(spark_type=stype)

    status = (request.GET.get("status") or "").strip()
    if status:
        p_qs = p_qs.filter(status=status)
        if status != "CRYSTALLIZED":
            c_qs = c_qs.none()

    rating = (request.GET.get("rating") or "").strip()
    if rating and rating.isdigit():
        r_val = int(rating)
        p_qs = p_qs.filter(spark_rating__gte=r_val)
        if r_val > 3:
            c_qs = c_qs.none()

    # 反向筛选：按绑定的考点、错题、试卷题目查找关联笔记
    kp_filter = (request.GET.get("kp_id") or "").strip()
    if kp_filter:
        if kp_filter.startswith("crk-") and kp_filter[4:].isdigit():
            p_qs = p_qs.none()
            c_qs = c_qs.filter(knowledge_points__id=int(kp_filter[4:])).distinct()
        elif kp_filter.isdigit():
            p_qs = p_qs.filter(knowledge_points__id=int(kp_filter)).distinct()
            c_qs = c_qs.none()
        else:
            p_qs = p_qs.none()
            c_qs = c_qs.none()

    mistake_filter = (request.GET.get("mistake_id") or "").strip()
    if mistake_filter:
        if mistake_filter.isdigit():
            p_qs = p_qs.filter(related_mistakes__id=int(mistake_filter)).distinct()
        else:
            p_qs = p_qs.none()
        c_qs = c_qs.none()

    question_filter = (request.GET.get("question_id") or "").strip()
    if question_filter:
        if question_filter.startswith("crq-") and question_filter[4:].isdigit():
            crq_id = int(question_filter[4:])
            p_qs = p_qs.filter(related_cartridge_questions__id=crq_id).distinct()
            c_qs = c_qs.filter(related_questions__id=crq_id).distinct()
        elif question_filter.isdigit():
            p_qs = p_qs.filter(related_questions__id=int(question_filter)).distinct()
            c_qs = c_qs.none()
        else:
            p_qs = p_qs.none()
            c_qs = c_qs.none()

    p_items = [
        _serialize_spark(s, visible_release_ids=all_visible_release_ids)
        for s in p_qs.order_by("-updated_at", "-created_at")
    ]
    c_items = [
        _serialize_cartridge_note(n, visible_release_ids=all_visible_release_ids)
        for n in c_qs.order_by("-release__created_at", "-id")
    ]

    results = p_items + c_items
    results.sort(key=lambda item: item.get("updated_at") or "", reverse=True)
    return JsonResponse({"results": results})


@csrf_exempt
@require_http_methods(["POST"])
def api_create_spark(request):
    """创建或更新学科笔记 (支持新建与就地更新、错题 ID 绑定，用户强隔离)"""
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    try:
        payload = json.loads(request.body.decode("utf-8"))
        note_id = payload.get("id")

        title = payload.get("title", "").strip()
        if not title:
            title = "未命名笔记"

        note_type = payload.get("note_type", "ARTICLE")
        if note_type not in ["ARTICLE", "TIP"]:
            note_type = "ARTICLE"

        subject_id = payload.get("subject_id")
        chapter_id = payload.get("chapter_id")
        content = payload.get("content", "")

        if subject_id:
            if not Subject.objects.filter(id=subject_id, owner=user).exists():
                return JsonResponse({"error": "所属学科不存在或无权限"}, status=404)
        if chapter_id:
            if not Chapter.objects.filter(id=chapter_id, subject__owner=user).exists():
                return JsonResponse({"error": "所属章节不存在或无权限"}, status=404)

        if note_id:
            spark = SubjectSpark.objects.filter(user=user, id=note_id).first()
            if not spark:
                return JsonResponse({"error": "笔记不存在或无权限编辑"}, status=404)
            spark.title = title
            spark.note_type = note_type
            if subject_id:
                spark.subject_id = subject_id
            spark.chapter_id = chapter_id
            spark.content = content
            spark.save()
        else:
            if not subject_id:
                return JsonResponse({"error": "请选择所属学科"}, status=400)
            spark = SubjectSpark.objects.create(
                user=user,
                title=title,
                note_type=note_type,
                subject_id=subject_id,
                chapter_id=chapter_id,
                content=content,
                spark_type=payload.get("spark_type", "TRICK"),
                spark_rating=payload.get("spark_rating", 3),
                status=payload.get("status", "VERIFIED"),
            )

        if "mistake_ids" in payload:
            raw_mistake_ids = payload.get("mistake_ids") or []
            mistake_ids = []
            if isinstance(raw_mistake_ids, list):
                for x in raw_mistake_ids:
                    try:
                        mistake_ids.append(int(x))
                    except (ValueError, TypeError):
                        pass
            elif isinstance(raw_mistake_ids, str):
                parts = re.findall(r"\d+", raw_mistake_ids)
                mistake_ids = [int(p) for p in parts]

            if mistake_ids:
                matched_mistakes = MistakeRecord.objects.filter(user=user, id__in=mistake_ids)
                spark.related_mistakes.set(matched_mistakes)
            else:
                spark.related_mistakes.clear()

        if "knowledge_point_ids" in payload:
            kp_ids = [int(x) for x in (payload["knowledge_point_ids"] or []) if str(x).isdigit()]
            valid_kps = KnowledgePoint.objects.filter(id__in=kp_ids, chapter__subject__owner=user)
            spark.knowledge_points.set(valid_kps)

        visible_release_ids = {r.id for r in get_visible_releases(user, scope_mode="all")}
        if "question_ids" in payload:
            raw_q_ids = payload.get("question_ids") or []
            if isinstance(raw_q_ids, str):
                raw_q_ids = [p for p in re.split(r"[\s,，;；]+", raw_q_ids.strip()) if p]
            personal_q_ids = []
            cartridge_q_ids = []
            if isinstance(raw_q_ids, list):
                for item in raw_q_ids:
                    token = str(item).strip()
                    if token.startswith("crq-") and token[4:].isdigit():
                        cartridge_q_ids.append(int(token[4:]))
                    elif token.isdigit():
                        personal_q_ids.append(int(token))

            if personal_q_ids:
                valid_pqs = ExamQuestion.objects.filter(owner=user, id__in=personal_q_ids)
                spark.related_questions.set(valid_pqs)
            else:
                spark.related_questions.clear()

            if cartridge_q_ids:
                existing_crq_ids = set(
                    spark.related_cartridge_questions.values_list("id", flat=True)
                )
                valid_cqs = CartridgeReleaseQuestion.objects.filter(
                    models.Q(release_id__in=visible_release_ids) | models.Q(id__in=existing_crq_ids),
                    id__in=cartridge_q_ids,
                )
                spark.related_cartridge_questions.set(valid_cqs)
            else:
                spark.related_cartridge_questions.clear()

        return JsonResponse(
            {
                "success": True,
                "spark": _serialize_spark(spark, visible_release_ids=visible_release_ids),
            },
            status=200 if note_id else 201,
        )
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


@csrf_exempt
@require_http_methods(["POST", "DELETE"])
def api_delete_spark(request, spark_id):
    """删除学科笔记 (用户强隔离)"""
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    spark = SubjectSpark.objects.filter(user=user, id=spark_id).first()
    if not spark:
        return JsonResponse({"error": "笔记不存在或无权限删除"}, status=404)

    batch = recycle_delete(spark, user=user, source="web")
    return JsonResponse({
        "success": True,
        "message": "笔记已成功删除",
        "recycle_batch_id": batch.id,
    })


@require_http_methods(["GET"])
def api_get_mistake_brief(request):
    """查询错题简要信息 (供笔记编辑时输入错题 ID 实时预览对应题目)"""
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"results": []})

    raw_ids = request.GET.get("ids", "") or request.GET.get("id", "")
    parts = re.findall(r"\d+", raw_ids)
    if not parts:
        return JsonResponse({"results": []})

    ids = [int(p) for p in parts][:20]
    mistakes = MistakeRecord.objects.select_related("question", "source", "subject").filter(
        user=user, id__in=ids
    )

    results = []
    for m in mistakes:
        preview_text = ""
        if m.custom_content:
            preview_text = m.custom_content.strip()[:100]
        elif m.question and m.question.content:
            preview_text = m.question.content.strip()[:100]
        elif m.question_snapshot and m.question_snapshot.get("content"):
            preview_text = str(m.question_snapshot.get("content")).strip()[:100]

        img_url = None
        if m.custom_image:
            img_url = m.custom_image.url
        elif m.question and m.question.raw_image:
            img_url = m.question.raw_image.url
        elif m.question_snapshot and m.question_snapshot.get("raw_image"):
            img_url = m.question_snapshot.get("raw_image")

        source_name = m.source.name if m.source else (m.source_category or "错题")

        results.append({
            "id": m.id,
            "preview": preview_text or "暂无题干详情",
            "image": img_url,
            "error_reason_type_display": m.get_error_reason_type_display(),
            "mastery_level": m.mastery_level,
            "source_name": source_name,
        })

    return JsonResponse({"results": results})
