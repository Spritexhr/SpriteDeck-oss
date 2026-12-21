# -*- coding: utf-8 -*-
"""
学科笔记 API 视图与序列化器 (Subject Notes / Sparks)
"""
import json
import re
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.db import models

from apps.common.services.recycle_service import recycle_delete
from .models import SubjectSpark
from apps.mistakes.models import MistakeRecord


def _serialize_spark(s):
    """序列化学科笔记 / Spark 灵感"""
    img = s.image.url if s.image else None

    # 序列化关联的错题例证
    related_mistakes = []
    for m in s.related_mistakes.select_related("question", "source", "subject").all():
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

    return {
        "id": s.id,
        "title": s.title,
        "note_type": s.note_type,
        "note_type_display": s.get_note_type_display(),
        "subject": {"id": s.subject.id, "name": s.subject.name} if s.subject else None,
        "chapter": {"id": s.chapter.id, "name": s.chapter.name} if s.chapter else None,
        "content": s.content,
        "image": img,
        "related_mistakes": related_mistakes,
        "mistake_ids": [m["id"] for m in related_mistakes],
        "created_at": s.created_at.strftime("%Y-%m-%d %H:%M"),
        "updated_at": s.updated_at.strftime("%Y-%m-%d %H:%M"),
        # 向后兼容旧字段
        "spark_type": s.spark_type,
        "spark_type_display": s.get_spark_type_display(),
        "spark_rating": s.spark_rating,
        "status": s.status,
        "status_display": s.get_status_display(),
        "knowledge_points": [
            {"id": kp.id, "name": kp.name}
            for kp in s.knowledge_points.all()
        ],
    }


def _get_request_user(request):
    """获取当前已认证用户"""
    u = getattr(request, 'user', None)
    if u and u.is_authenticated:
        return u
    return None


@require_http_methods(["GET"])
def api_list_sparks(request):
    """学科笔记列表 (支持学科、笔记形式、全文检索与错题ID关联，用户强隔离)"""
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"results": []})

    qs = (
        SubjectSpark.objects
        .select_related("subject", "chapter")
        .prefetch_related(
            "knowledge_points",
            "related_mistakes__question",
            "related_mistakes__source",
        )
        .filter(user=user)
    )

    search = request.GET.get("search", "").strip()
    if search:
        qs = qs.filter(
            models.Q(title__icontains=search) |
            models.Q(content__icontains=search)
        )
    
    spark_id = request.GET.get("id") or request.GET.get("spark_id")
    if spark_id:
        qs = qs.filter(id=spark_id)
    
    # 笔记形式筛选 (ARTICLE: 专题文章, TIP: 快速小贴士)
    note_type = request.GET.get("note_type")
    if note_type:
        qs = qs.filter(note_type=note_type)

    # 学科筛选
    subject_id = request.GET.get("subject")
    if subject_id:
        qs = qs.filter(subject_id=subject_id)

    chapter_id = request.GET.get("chapter")
    if chapter_id:
        qs = qs.filter(chapter_id=chapter_id)

    # 兼容旧参数
    stype = request.GET.get("type")
    if stype:
        qs = qs.filter(spark_type=stype)
        
    status = request.GET.get("status")
    if status:
        qs = qs.filter(status=status)
        
    rating = request.GET.get("rating")
    if rating:
        qs = qs.filter(spark_rating__gte=rating)
        
    qs = qs.order_by("-updated_at", "-created_at")
    return JsonResponse({"results": [_serialize_spark(s) for s in qs]})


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

        # 解析错题 IDs
        raw_mistake_ids = payload.get("mistake_ids") or []
        mistake_ids = []
        if isinstance(raw_mistake_ids, list):
            for x in raw_mistake_ids:
                try:
                    mistake_ids.append(int(x))
                except (ValueError, TypeError):
                    pass
        elif isinstance(raw_mistake_ids, str):
            # 支持逗号、空格分隔的 ID 输入如 "12, 19 35"
            parts = re.findall(r'\d+', raw_mistake_ids)
            mistake_ids = [int(p) for p in parts]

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

        # 关联属于当前用户的错题
        if mistake_ids:
            matched_mistakes = MistakeRecord.objects.filter(user=user, id__in=mistake_ids)
            spark.related_mistakes.set(matched_mistakes)
        else:
            spark.related_mistakes.clear()

        # 关联考点 (可选)
        if "knowledge_point_ids" in payload:
            spark.knowledge_points.set(payload["knowledge_point_ids"])

        return JsonResponse({"success": True, "spark": _serialize_spark(spark)}, status=200 if note_id else 201)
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
    parts = re.findall(r'\d+', raw_ids)
    if not parts:
        return JsonResponse({"results": []})

    ids = [int(p) for p in parts][:20]
    mistakes = MistakeRecord.objects.select_related("question", "source", "subject").filter(user=user, id__in=ids)

    results = []
    for m in mistakes:
        preview_text = ""
        if m.custom_content:
            preview_text = m.custom_content.strip()[:100]
        elif m.question and m.question.content:
            preview_text = m.question.content.strip()[:100]

        img_url = None
        if m.custom_image:
            img_url = m.custom_image.url
        elif m.question and m.question.raw_image:
            img_url = m.question.raw_image.url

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
