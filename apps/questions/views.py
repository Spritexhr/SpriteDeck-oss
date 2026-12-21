# -*- coding: utf-8 -*-
"""
真题与考题 API 视图 (Exam Questions)
"""
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.core.paginator import Paginator
from django.db import models

from apps.curriculum.models import Chapter
from apps.questions.paper_assignment import question_paper_fields
from .models import ExamQuestion


def _paper_payload(q):
    """题目所属的这一张卷。没有挂卷时为空。"""
    fields = question_paper_fields(q)
    paper = getattr(q, "paper", None)
    if not fields["paper_category"] or paper is None:
        return None
    return {
        "id": paper.id,
        "category_name": fields["paper_category"],
        "sequence": fields["paper_sequence"],
    }


def _serialize_question(q, simple=False):
    """序列化真题对象"""
    raw_img = q.raw_image.url if q.raw_image else None
    diagram_img = q.image.url if q.image else None
    ans_img = q.answer_image.url if q.answer_image else None
    
    kps = [
        {
            "id": kp.id,
            "name": kp.name,
            "importance": kp.importance,
            "frequency": kp.frequency,
        }
        for kp in q.knowledge_points.all()
    ]
    
    data = {
        "id": q.id,
        "subject": {
            "id": q.subject.id,
            "name": q.subject.name,
            "code": q.subject.code,
        } if q.subject else None,
        "chapter": {
            "id": q.chapter.id,
            "name": q.chapter.name,
            "parent_name": q.chapter.parent.name if q.chapter.parent else None,
        } if q.chapter else ({"id": None, "name": q.chapter_name, "parent_name": None} if q.chapter_name else None),
        "year": q.year,
        "paper": _paper_payload(q),
        "page": q.page,
        "question_number": q.question_number,
        "question_type": q.question_type,
        "question_type_display": q.get_question_type_display(),
        "score": q.score,
        "difficulty": q.difficulty,
        "content": q.content,
        "options": q.options or {},
        "sub_questions": q.sub_questions or [],
        "raw_image": raw_img,
        "image": diagram_img,
        "answer_image": ans_img,
        "knowledge_points": kps,
        "truncation_type": q.truncation_type,
        "is_truncated": q.is_truncated,
        "is_truncated_at_bottom": q.is_truncated_at_bottom,
        "is_truncated_at_top": q.is_truncated_at_top,
        "answer": q.answer or "",
        "has_answer": bool((q.answer and q.answer.strip()) or ans_img or (q.analysis and q.analysis.strip())),
        "analysis": q.analysis or "",
    }
    
    if not simple:
        # 详细信息
        data.update({
            "options": q.options or {},
            "sub_questions": q.sub_questions or [],
            "answer": q.answer,
            "analysis": q.analysis,
            "trap_analysis": q.trap_analysis,
            "source": q.source,
            "source_file": q.source_file,
            "full_content": q.content,
            "full_options": q.options or {},
        })
    return data


@require_http_methods(["GET"])
def api_list_questions(request):
    """真题分页与多维筛选列表"""
    qs = ExamQuestion.objects.filter(is_active=True).select_related(
        "subject", "chapter__parent", "paper__category"
    ).prefetch_related("knowledge_points", "subject__question_types")
    
    subject_val = request.GET.get("subject", "").strip()
    if subject_val:
        if subject_val.isdigit():
            qs = qs.filter(subject_id=int(subject_val))
        else:
            qs = qs.filter(
                models.Q(subject__name__icontains=subject_val) |
                models.Q(subject__code__iexact=subject_val)
            )
        
    chapter_id = request.GET.get("chapter")
    if chapter_id:
        child_ids = list(Chapter.objects.filter(parent_id=chapter_id).values_list("id", flat=True))
        qs = qs.filter(models.Q(chapter_id=chapter_id) | models.Q(chapter_id__in=child_ids))
        
    # 选卷按试卷类别和卷次。year 只筛版本年，不能单独指定一张卷。
    paper_category = (request.GET.get("paper_category") or "").strip()
    if paper_category:
        qs = qs.filter(paper__category__name=paper_category)
    paper_sequence = (request.GET.get("paper_sequence") or "").strip()
    if paper_sequence:
        qs = qs.filter(paper__sequence=paper_sequence)

    year = request.GET.get("year")
    if year:
        qs = qs.filter(year=year)
        
    qtype = request.GET.get("type")
    if qtype:
        qs = qs.filter(question_type=qtype)
        
    difficulty = request.GET.get("difficulty")
    if difficulty:
        qs = qs.filter(difficulty=difficulty)
        
    has_raw_image = request.GET.get("has_raw_image")
    if has_raw_image in ["1", "true"]:
        qs = qs.filter(raw_image__isnull=False).exclude(raw_image="")
    elif has_raw_image in ["0", "false"]:
        qs = qs.filter(models.Q(raw_image__isnull=True) | models.Q(raw_image=""))

    has_diagram = request.GET.get("has_diagram")
    if has_diagram in ["1", "true"]:
        qs = qs.filter(image__isnull=False).exclude(image="")
        
    search = request.GET.get("search", "").strip()
    if search:
        qs = qs.filter(
            models.Q(content__icontains=search) |
            models.Q(answer__icontains=search) |
            models.Q(analysis__icontains=search) |
            models.Q(question_number__icontains=search) |
            models.Q(knowledge_points__name__icontains=search)
        ).distinct()
        
    order = request.GET.get("order", "-year")
    if order == "year_asc":
        qs = qs.order_by("year", "page", "id")
    elif order == "difficulty_desc":
        qs = qs.order_by("-difficulty", "-year", "id")
    elif order == "difficulty_asc":
        qs = qs.order_by("difficulty", "-year", "id")
    else:
        qs = qs.order_by("-year", "page", "id")
        
    page = int(request.GET.get("page", 1))
    page_size = int(request.GET.get("page_size", 15))
    
    paginator = Paginator(qs, page_size)
    curr_page = paginator.get_page(page)
    
    return JsonResponse({
        "total": paginator.count,
        "page": page,
        "num_pages": paginator.num_pages,
        "results": [_serialize_question(q, simple=True) for q in curr_page],
    })


@require_http_methods(["GET"])
def api_get_question_detail(request, q_id):
    """获取单道真题的全部详细信息与解析"""
    try:
        q = ExamQuestion.objects.select_related(
            "subject", "chapter__parent", "paper__category"
        ).prefetch_related("knowledge_points").get(id=q_id)
        return JsonResponse(_serialize_question(q, simple=False))
    except ExamQuestion.DoesNotExist:
        return JsonResponse({"error": "Question not found"}, status=404)
