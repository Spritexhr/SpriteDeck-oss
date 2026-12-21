# -*- coding: utf-8 -*-
"""
课程体系与知识图谱 API 视图 (Knowledge Tree, Points)
"""
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from .models import Subject, Chapter, KnowledgePoint


@require_http_methods(["GET"])
def api_knowledge_tree(request):
    """获取完整学科-章节-小节-考点体系树 (极速聚合，零 N+1 慢查询)"""
    from collections import defaultdict
    from django.db.models import Count

    # 1. 一次性查出全量科目、章节与考点及其关联真题数 (共 3 次 SQL)
    subjects = list(
        Subject.objects.annotate(question_count=Count("questions", distinct=True))
        .order_by("order", "id")
    )
    chapters = list(
        Chapter.objects.annotate(question_count=Count("questions", distinct=True))
        .order_by("order", "id")
    )
    kps = list(
        KnowledgePoint.objects.annotate(question_count=Count("questions", distinct=True))
        .order_by("-importance", "-frequency", "id")
    )

    # 2. 内存构建考点与章节映射
    ch_kps_map = defaultdict(list)
    for kp in kps:
        ch_kps_map[kp.chapter_id].append({
            "id": kp.id,
            "name": kp.name,
            "importance": kp.importance,
            "frequency": kp.frequency,
            "question_count": kp.question_count,
        })

    # 3. 内存构建大章与小节映射
    sub_top_chapters = defaultdict(list)
    ch_sub_chapters = defaultdict(list)
    for ch in chapters:
        if ch.parent_id is None:
            sub_top_chapters[ch.subject_id].append(ch)
        else:
            ch_sub_chapters[ch.parent_id].append(ch)

    # 4. 组装最终体系树
    tree = []
    for sub in subjects:
        top_chapters = sub_top_chapters.get(sub.id, [])
        ch_list = []
        for ch in top_chapters:
            sub_chs = ch_sub_chapters.get(ch.id, [])
            sub_ch_list = []
            for sch in sub_chs:
                sub_ch_list.append({
                    "id": sch.id,
                    "name": sch.name,
                    "question_count": sch.question_count,
                    "knowledge_points": ch_kps_map.get(sch.id, []),
                })

            # 大章总题量：大章直属题目数 + 所有子小节题目数之和 (杜绝大章显示0题)
            total_ch_q_count = ch.question_count + sum(sch["question_count"] for sch in sub_ch_list)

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
            "question_count": sub.question_count,
            "chapters": ch_list,
        })

    return JsonResponse({"tree": tree})


@require_http_methods(["GET"])
def api_get_knowledge_point_detail(request, kp_id):
    """考点详情与关联考题"""
    from apps.questions.views import _serialize_question
    try:
        kp = KnowledgePoint.objects.select_related("chapter__subject", "chapter__parent").prefetch_related("questions").get(id=kp_id)
        related_qs = [
            _serialize_question(q, simple=True)
            for q in kp.questions.select_related("subject", "chapter__parent", "paper__category").all()[:20]
        ]
        exam_stats = kp.get_exam_stats()
        return JsonResponse({
            "id": kp.id,
            "name": kp.name,
            "subject": kp.chapter.subject.name,
            "chapter": kp.chapter.name,
            "parent_chapter": kp.chapter.parent.name if kp.chapter.parent else None,
            "importance": kp.importance,
            "frequency": kp.frequency,
            "exam_stats": exam_stats,
            "recent_year": exam_stats.get("recent_year"),
            "years": exam_stats.get("years", []),
            "core_formulas": kp.core_formulas,
            "summary_notes": kp.summary_notes,
            "examiner_style": kp.examiner_style,
            "related_questions": related_qs,
        })
    except KnowledgePoint.DoesNotExist:
        return JsonResponse({"error": "Knowledge point not found"}, status=404)


@require_http_methods(["GET"])
def api_list_knowledge_points(request):
    """查询当前数据库中的考点列表"""
    subject_name = request.GET.get("subject", "").strip()
    query = request.GET.get("q", "").strip()

    kps = KnowledgePoint.objects.select_related("chapter__subject").all()
    if subject_name:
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
