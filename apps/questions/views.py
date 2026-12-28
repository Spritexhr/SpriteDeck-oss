# -*- coding: utf-8 -*-
"""
真题与考题 API 视图 (Exam Questions)

实现完全平等的 UGC 私有隔离 + 已插卡带只读快照融合：
- 个人题：严格限定 owner=request.user（工作台收纳隐藏的试卷类别默认过滤）
- 卡带题：来自用户已插卡带快照（CartridgeReleaseQuestion），按 source_uid 对本人私有题去重
- 提供前端轻量的私有试卷类别、试卷、题目 CRUD 管理接口
"""
import json
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from apps.cartridges.models import CartridgeReleaseChapter, CartridgeReleaseQuestion
from apps.cartridges.services.scope_service import (
    build_source_meta_cartridge,
    build_source_meta_personal,
    get_personal_uid_set,
    get_visible_releases,
    normalize_subject_tag,
    parse_scope,
)
from apps.common.services.media_service import (
    MediaValidationError,
    assign_image_field,
    clear_image_field,
    resolve_media_source,
    rollback_created_files,
)
from apps.common.services.recycle_service import recycle_delete
from apps.common.views_auth import login_required_api
from apps.curriculum.models import Chapter, KnowledgePoint, Subject
from apps.questions.paper_assignment import question_paper_fields
from .models import ExamPaper, ExamPaperCategory, ExamQuestion

_TYPE_DISPLAY_MAP = dict(ExamQuestion.TYPE_CHOICES)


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
    """序列化本人私有真题对象"""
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
        "ref_id": str(q.id),
        "uid": str(q.uid),
        "is_readonly": False,
        "source_meta": build_source_meta_personal(q.owner),
        "subject": {
            "id": q.subject.id,
            "name": q.subject.name,
            "code": q.subject.code,
        } if q.subject else None,
        "chapter": {
            "id": q.chapter.id,
            "name": q.chapter.name,
            "parent_name": q.chapter.parent.name if q.chapter.parent else None,
        } if q.chapter else (
            {"id": None, "name": q.chapter_name, "parent_name": None} if q.chapter_name else None
        ),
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
        "has_answer": bool(
            (q.answer and q.answer.strip()) or ans_img or (q.analysis and q.analysis.strip())
        ),
        "analysis": q.analysis or "",
    }

    if not simple:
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


def _serialize_cartridge_question(crq, simple=False):
    """序列化已插卡带中的只读快照题目，与 _serialize_question 字段结构完全一致"""
    release = crq.release
    cartridge = release.cartridge
    raw_img = crq.raw_image_blob.url if crq.raw_image_blob else None
    diagram_img = crq.image_blob.url if crq.image_blob else None
    ans_img = crq.answer_image_blob.url if crq.answer_image_blob else None

    kps = [
        {
            "id": f"crk-{kp.id}",
            "name": kp.name,
            "importance": kp.importance,
            "frequency": kp.frequency,
        }
        for kp in crq.knowledge_points.all()
    ]

    trunc = crq.truncation_type or "NONE"
    type_display = crq.question_type_display or _TYPE_DISPLAY_MAP.get(
        crq.question_type, crq.question_type
    )

    data = {
        "id": f"crq-{crq.id}",
        "ref_id": f"crq-{crq.id}",
        "uid": str(crq.source_uid),
        "cartridge_question_id": crq.id,
        "is_readonly": True,
        "source_meta": build_source_meta_cartridge(release),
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
        "question_type_display": type_display,
        "score": crq.score,
        "difficulty": crq.difficulty,
        "content": crq.content,
        "options": crq.options or {},
        "sub_questions": crq.sub_questions or [],
        "raw_image": raw_img,
        "image": diagram_img,
        "answer_image": ans_img,
        "knowledge_points": kps,
        "truncation_type": trunc,
        "is_truncated": trunc != "NONE",
        "is_truncated_at_bottom": trunc in ("BOTTOM", "BOTH"),
        "is_truncated_at_top": trunc in ("TOP", "BOTH"),
        "answer": crq.answer or "",
        "has_answer": bool(
            (crq.answer and crq.answer.strip()) or ans_img or (crq.analysis and crq.analysis.strip())
        ),
        "analysis": crq.analysis or "",
    }

    if not simple:
        data.update({
            "options": crq.options or {},
            "sub_questions": crq.sub_questions or [],
            "answer": crq.answer or "",
            "analysis": crq.analysis or "",
            "trap_analysis": crq.trap_analysis or "",
            "source": crq.source or "",
            "source_file": "",
            "full_content": crq.content,
            "full_options": crq.options or {},
        })
    return data


def _build_question_sort_key(order: str, year, page, difficulty, kind_rank: int, pk: int):
    """构造跨表归并排序键，兼容 None 年份与页码"""
    year_missing = 0 if year is not None else 1
    y = int(year) if year is not None else 0
    page_missing = 0 if page is not None else 1
    p = int(page) if page is not None else 0
    d = int(difficulty) if difficulty is not None else 0

    if order == "year_asc":
        return (year_missing, y, page_missing, p, kind_rank, pk)
    if order == "difficulty_desc":
        return (-d, year_missing, -y, page_missing, p, kind_rank, pk)
    if order == "difficulty_asc":
        return (d, year_missing, -y, page_missing, p, kind_rank, pk)
    return (year_missing, -y, page_missing, p, kind_rank, pk)


def _parse_json_or_multipart(request):
    """统一解析 JSON 或 multipart/form-data 请求体"""
    content_type = request.content_type or ""
    if "application/json" in content_type:
        try:
            body = json.loads(request.body.decode("utf-8")) if request.body else {}
        except (ValueError, UnicodeDecodeError) as exc:
            raise ValueError(f"无效的 JSON 请求体: {exc}")
        if not isinstance(body, dict):
            raise ValueError("JSON 请求体必须为对象")
        return body, False

    data = request.POST.dict()
    for field_name in ("options", "sub_questions", "knowledge_point_ids", "knowledge_points"):
        raw = data.get(field_name)
        if isinstance(raw, str) and raw.strip():
            try:
                data[field_name] = json.loads(raw)
            except ValueError:
                pass
    return data, True


@require_http_methods(["GET"])
def api_list_questions(request):
    """真题分页与多维筛选列表（严格私有隔离 + 已插卡带快照融合）"""
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return JsonResponse({"total": 0, "page": 1, "num_pages": 1, "results": []})

    scope_mode, cartridge_id = parse_scope(request)
    releases = get_visible_releases(user, scope_mode=scope_mode, cartridge_id=cartridge_id)
    release_ids = [r.id for r in releases]

    # 1. 构建个人题查询集（卡带专属视角下为空）
    if scope_mode == "cartridge":
        p_qs = ExamQuestion.objects.none()
    else:
        p_qs = ExamQuestion.objects.filter(owner=user, is_active=True).filter(
            models.Q(paper__isnull=True) | models.Q(paper__category__is_hidden_in_workspace=False)
        )

    # 2. 构建卡带快照题查询集（融合视角下按 source_uid 排除本人已拥有原题，防重复）
    if release_ids:
        c_qs = CartridgeReleaseQuestion.objects.filter(release_id__in=release_ids)
        if scope_mode != "cartridge":
            personal_q_uids = get_personal_uid_set(user, ExamQuestion, owner_field="owner")
            if personal_q_uids:
                c_qs = c_qs.exclude(source_uid__in=personal_q_uids)
    else:
        c_qs = CartridgeReleaseQuestion.objects.none()

    # 3. 学科标签筛选 (subject_tag)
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

    # 4. 学科筛选 (subject: 支持数字 ID / crg-<release_id> / 名称或代码)
    subject_val = (request.GET.get("subject") or "").strip()
    if subject_val:
        if subject_val.startswith("crg-") and subject_val[4:].isdigit():
            rel_id = int(subject_val[4:])
            p_qs = p_qs.none()
            c_qs = c_qs.filter(release_id=rel_id)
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

    # 5. 章节筛选 (支持数字 ID 与 crc-<chapter_id>)
    chapter_raw = (request.GET.get("chapter") or "").strip()
    if chapter_raw:
        if chapter_raw.startswith("crc-") and chapter_raw[4:].isdigit():
            crc_id = int(chapter_raw[4:])
            p_qs = p_qs.none()
            child_crc_ids = list(
                CartridgeReleaseChapter.objects.filter(
                    parent_id=crc_id, release_id__in=release_ids
                ).values_list("id", flat=True)
            )
            c_qs = c_qs.filter(
                models.Q(chapter_id=crc_id) | models.Q(chapter_id__in=child_crc_ids)
            )
        elif chapter_raw.isdigit():
            ch_id = int(chapter_raw)
            child_ids = list(
                Chapter.objects.filter(parent_id=ch_id, subject__owner=user).values_list("id", flat=True)
            )
            p_qs = p_qs.filter(models.Q(chapter_id=ch_id) | models.Q(chapter_id__in=child_ids))
            c_qs = c_qs.none()
        else:
            p_qs = p_qs.none()
            c_qs = c_qs.none()

    # 6. 试卷类别与卷次筛选
    paper_category = (request.GET.get("paper_category") or "").strip()
    if paper_category:
        p_qs = p_qs.filter(paper__category__name=paper_category)
        c_qs = c_qs.filter(paper__category_name=paper_category)

    paper_sequence = (request.GET.get("paper_sequence") or "").strip()
    if paper_sequence:
        p_qs = p_qs.filter(paper__sequence=paper_sequence)
        c_qs = c_qs.filter(paper__sequence=paper_sequence)

    # 7. 年份 / 题型 / 难度
    year = (request.GET.get("year") or "").strip()
    if year and year.isdigit():
        y_int = int(year)
        p_qs = p_qs.filter(year=y_int)
        c_qs = c_qs.filter(year=y_int)

    qtype = (request.GET.get("type") or "").strip()
    if qtype:
        p_qs = p_qs.filter(question_type=qtype)
        c_qs = c_qs.filter(question_type=qtype)

    difficulty = (request.GET.get("difficulty") or "").strip()
    if difficulty and difficulty.isdigit():
        d_int = int(difficulty)
        p_qs = p_qs.filter(difficulty=d_int)
        c_qs = c_qs.filter(difficulty=d_int)

    # 8. 图片过滤
    has_raw_image = (request.GET.get("has_raw_image") or "").strip().lower()
    if has_raw_image in ("1", "true"):
        p_qs = p_qs.filter(raw_image__isnull=False).exclude(raw_image="")
        c_qs = c_qs.filter(raw_image_blob__isnull=False)
    elif has_raw_image in ("0", "false"):
        p_qs = p_qs.filter(models.Q(raw_image__isnull=True) | models.Q(raw_image=""))
        c_qs = c_qs.filter(raw_image_blob__isnull=True)

    has_diagram = (request.GET.get("has_diagram") or "").strip().lower()
    if has_diagram in ("1", "true"):
        p_qs = p_qs.filter(image__isnull=False).exclude(image="")
        c_qs = c_qs.filter(image_blob__isnull=False)

    # 9. 全文搜索
    search = (request.GET.get("search") or "").strip()
    if search:
        search_q = (
            models.Q(content__icontains=search)
            | models.Q(answer__icontains=search)
            | models.Q(analysis__icontains=search)
            | models.Q(question_number__icontains=search)
            | models.Q(knowledge_points__name__icontains=search)
        )
        p_qs = p_qs.filter(search_q).distinct()
        c_qs = c_qs.filter(search_q).distinct()

    # 10. 轻量元组归并分页，再水合当前页记录
    order = (request.GET.get("order") or "-year").strip()
    try:
        page = max(int(request.GET.get("page", 1)), 1)
    except (TypeError, ValueError):
        page = 1
    try:
        page_size = min(max(int(request.GET.get("page_size", 15)), 1), 100)
    except (TypeError, ValueError):
        page_size = 15

    merged_keys = []
    for pk, y_val, pg_val, diff_val in p_qs.values_list("id", "year", "page", "difficulty"):
        merged_keys.append((_build_question_sort_key(order, y_val, pg_val, diff_val, 0, pk), "p", pk))
    for pk, y_val, pg_val, diff_val in c_qs.values_list("id", "year", "page", "difficulty"):
        merged_keys.append((_build_question_sort_key(order, y_val, pg_val, diff_val, 1, pk), "c", pk))

    merged_keys.sort(key=lambda item: item[0])
    total = len(merged_keys)
    num_pages = max((total + page_size - 1) // page_size, 1)
    if page > num_pages:
        page = num_pages
    start = (page - 1) * page_size
    page_slice = merged_keys[start:start + page_size]

    p_ids = [pk for _, kind, pk in page_slice if kind == "p"]
    c_ids = [pk for _, kind, pk in page_slice if kind == "c"]

    p_map = {}
    if p_ids:
        for q in (
            ExamQuestion.objects.filter(id__in=p_ids)
            .select_related("owner", "subject", "chapter__parent", "paper__category")
            .prefetch_related("knowledge_points", "subject__question_types")
        ):
            p_map[q.id] = q

    c_map = {}
    if c_ids:
        for crq in (
            CartridgeReleaseQuestion.objects.filter(id__in=c_ids)
            .select_related(
                "release__cartridge__owner",
                "paper",
                "chapter__parent",
                "raw_image_blob",
                "image_blob",
                "answer_image_blob",
            )
            .prefetch_related("knowledge_points")
        ):
            c_map[crq.id] = crq

    results = []
    for _, kind, pk in page_slice:
        if kind == "p" and pk in p_map:
            results.append(_serialize_question(p_map[pk], simple=True))
        elif kind == "c" and pk in c_map:
            results.append(_serialize_cartridge_question(c_map[pk], simple=True))

    return JsonResponse({
        "total": total,
        "page": page,
        "num_pages": num_pages,
        "results": results,
    })


@require_http_methods(["GET"])
@login_required_api
def api_get_question_detail(request, q_id):
    """获取单道本人私有真题的全部详细信息与解析"""
    try:
        q = (
            ExamQuestion.objects.select_related(
                "owner", "subject", "chapter__parent", "paper__category"
            )
            .prefetch_related("knowledge_points", "subject__question_types")
            .get(id=q_id, owner=request.user)
        )
        return JsonResponse(_serialize_question(q, simple=False))
    except ExamQuestion.DoesNotExist:
        return JsonResponse({"error": "Question not found"}, status=404)


@require_http_methods(["GET"])
@login_required_api
def api_get_cartridge_question_detail(request, crq_id):
    """获取单道已插卡带快照题目的只读详细信息"""
    releases = get_visible_releases(request.user, scope_mode="all")
    release_ids = [r.id for r in releases]
    if not release_ids:
        return JsonResponse({"error": "Question not found"}, status=404)

    try:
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
            .get(id=crq_id, release_id__in=release_ids)
        )
        return JsonResponse(_serialize_cartridge_question(crq, simple=False))
    except CartridgeReleaseQuestion.DoesNotExist:
        return JsonResponse({"error": "Question not found"}, status=404)


# ==============================================================================
# 私有 UGC 试卷类别 / 试卷 / 题目 CRUD 管理接口
# ==============================================================================

def _serialize_paper_category(cat, paper_count=None, question_count=None):
    """序列化私有试卷类别"""
    return {
        "id": cat.id,
        "uid": str(cat.uid),
        "name": cat.name,
        "subject_id": cat.subject_id,
        "subject_name": cat.subject.name if cat.subject_id else "",
        "is_hidden_in_workspace": cat.is_hidden_in_workspace,
        "paper_count": paper_count if paper_count is not None else getattr(cat, "paper_count", 0),
        "question_count": question_count if question_count is not None else getattr(cat, "question_count", 0),
        "created_at": cat.created_at.strftime("%Y-%m-%d %H:%M"),
        "updated_at": cat.updated_at.strftime("%Y-%m-%d %H:%M"),
    }


def _serialize_paper(paper, question_count=None):
    """序列化私有试卷"""
    return {
        "id": paper.id,
        "uid": str(paper.uid),
        "category_id": paper.category_id,
        "category_name": paper.category.name if paper.category_id else "",
        "subject_id": paper.category.subject_id if paper.category_id else None,
        "subject_name": paper.category.subject.name if paper.category_id and paper.category.subject_id else "",
        "sequence": paper.sequence,
        "question_count": question_count if question_count is not None else getattr(paper, "question_count", 0),
        "created_at": paper.created_at.strftime("%Y-%m-%d %H:%M"),
        "updated_at": paper.updated_at.strftime("%Y-%m-%d %H:%M"),
    }


@csrf_exempt
@require_http_methods(["GET", "POST", "PATCH", "PUT", "DELETE"])
@login_required_api
def api_manage_paper_categories(request, cat_id=None):
    """私有试卷类别 CRUD（支持收纳隐藏标记 is_hidden_in_workspace）"""
    user = request.user

    if request.method == "GET":
        qs = (
            ExamPaperCategory.objects.filter(owner=user)
            .select_related("subject")
            .annotate(
                paper_count=models.Count("papers", distinct=True),
                question_count=models.Count(
                    "papers__questions",
                    filter=models.Q(papers__questions__is_active=True, papers__questions__owner=user),
                    distinct=True,
                ),
            )
            .order_by("subject__order", "id")
        )
        if cat_id is not None:
            cat = qs.filter(id=cat_id).first()
            if not cat:
                return JsonResponse({"error": "试卷类别不存在或无权访问"}, status=404)
            return JsonResponse(_serialize_paper_category(cat))

        subject_id = (request.GET.get("subject_id") or request.GET.get("subject") or "").strip()
        if subject_id and subject_id.isdigit():
            qs = qs.filter(subject_id=int(subject_id))
        return JsonResponse({"results": [_serialize_paper_category(c) for c in qs]})

    try:
        payload, _ = _parse_json_or_multipart(request)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    if request.method == "POST":
        name = (payload.get("name") or "").strip()
        subject_id = payload.get("subject_id")
        if not name:
            return JsonResponse({"error": "试卷类别名称不能为空"}, status=400)
        if not subject_id or not str(subject_id).isdigit():
            return JsonResponse({"error": "请提供有效的 subject_id"}, status=400)
        subject = Subject.objects.filter(id=int(subject_id), owner=user).first()
        if not subject:
            return JsonResponse({"error": "所属学科不存在或无权操作"}, status=404)
        if ExamPaperCategory.objects.filter(subject=subject, name=name).exists():
            return JsonResponse({"error": f"该学科下已存在试卷类别「{name}」"}, status=400)

        cat = ExamPaperCategory.objects.create(
            owner=user,
            subject=subject,
            name=name,
            is_hidden_in_workspace=bool(payload.get("is_hidden_in_workspace", False)),
        )
        return JsonResponse(
            {"success": True, "category": _serialize_paper_category(cat, 0, 0)},
            status=201,
        )

    target_id = cat_id if cat_id is not None else payload.get("id")
    if not target_id or not str(target_id).isdigit():
        return JsonResponse({"error": "缺少有效的试卷类别 ID"}, status=400)

    cat = ExamPaperCategory.objects.select_related("subject").filter(
        id=int(target_id), owner=user
    ).first()
    if not cat:
        return JsonResponse({"error": "试卷类别不存在或无权操作"}, status=404)

    if request.method == "DELETE":
        q_count = ExamQuestion.objects.filter(paper__category=cat).count()
        if q_count > 0:
            return JsonResponse(
                {"error": f"无法删除试卷类别「{cat.name}」：其下仍有关联题目 {q_count} 道，请先清空或转移题目。"},
                status=400,
            )
        cat_name = cat.name
        cat.delete()
        return JsonResponse({"success": True, "message": f"试卷类别「{cat_name}」已删除"})

    # PATCH / PUT
    update_fields = []
    if "name" in payload:
        new_name = (payload.get("name") or "").strip()
        if not new_name:
            return JsonResponse({"error": "试卷类别名称不能为空"}, status=400)
        if ExamPaperCategory.objects.filter(subject=cat.subject, name=new_name).exclude(id=cat.id).exists():
            return JsonResponse({"error": f"该学科下已存在试卷类别「{new_name}」"}, status=400)
        cat.name = new_name
        update_fields.append("name")

    if "is_hidden_in_workspace" in payload:
        raw_hidden = payload.get("is_hidden_in_workspace")
        if isinstance(raw_hidden, str):
            cat.is_hidden_in_workspace = raw_hidden.lower() in ("1", "true", "yes")
        else:
            cat.is_hidden_in_workspace = bool(raw_hidden)
        update_fields.append("is_hidden_in_workspace")

    if update_fields:
        cat.save(update_fields=update_fields + ["updated_at"])

    paper_count = cat.papers.count()
    question_count = ExamQuestion.objects.filter(
        paper__category=cat, is_active=True, owner=user
    ).count()
    return JsonResponse({
        "success": True,
        "category": _serialize_paper_category(cat, paper_count, question_count),
    })


@csrf_exempt
@require_http_methods(["GET", "POST", "PATCH", "PUT", "DELETE"])
@login_required_api
def api_manage_papers(request, paper_id=None):
    """私有试卷 CRUD"""
    user = request.user

    if request.method == "GET":
        qs = (
            ExamPaper.objects.filter(owner=user)
            .select_related("category__subject")
            .annotate(
                question_count=models.Count(
                    "questions",
                    filter=models.Q(questions__is_active=True, questions__owner=user),
                    distinct=True,
                )
            )
            .order_by("category__subject__order", "category__name", "sequence", "id")
        )
        if paper_id is not None:
            paper = qs.filter(id=paper_id).first()
            if not paper:
                return JsonResponse({"error": "试卷不存在或无权访问"}, status=404)
            return JsonResponse(_serialize_paper(paper))

        category_id = (request.GET.get("category_id") or "").strip()
        if category_id and category_id.isdigit():
            qs = qs.filter(category_id=int(category_id))
        subject_id = (request.GET.get("subject_id") or request.GET.get("subject") or "").strip()
        if subject_id and subject_id.isdigit():
            qs = qs.filter(category__subject_id=int(subject_id))
        return JsonResponse({"results": [_serialize_paper(p) for p in qs]})

    try:
        payload, _ = _parse_json_or_multipart(request)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    if request.method == "POST":
        category_id = payload.get("category_id")
        sequence = (payload.get("sequence") or "").strip()
        if not category_id or not str(category_id).isdigit():
            return JsonResponse({"error": "请提供有效的 category_id"}, status=400)
        if not sequence:
            return JsonResponse({"error": "卷次名称不能为空"}, status=400)
        cat = ExamPaperCategory.objects.select_related("subject").filter(
            id=int(category_id), owner=user
        ).first()
        if not cat:
            return JsonResponse({"error": "所属试卷类别不存在或无权操作"}, status=404)
        if ExamPaper.objects.filter(category=cat, sequence=sequence).exists():
            return JsonResponse({"error": f"类别「{cat.name}」下已存在卷次「{sequence}」"}, status=400)

        paper = ExamPaper.objects.create(owner=user, category=cat, sequence=sequence)
        return JsonResponse({"success": True, "paper": _serialize_paper(paper, 0)}, status=201)

    target_id = paper_id if paper_id is not None else payload.get("id")
    if not target_id or not str(target_id).isdigit():
        return JsonResponse({"error": "缺少有效的试卷 ID"}, status=400)

    paper = ExamPaper.objects.select_related("category__subject").filter(
        id=int(target_id), owner=user
    ).first()
    if not paper:
        return JsonResponse({"error": "试卷不存在或无权操作"}, status=404)

    if request.method == "DELETE":
        q_count = ExamQuestion.objects.filter(paper=paper).count()
        if q_count > 0:
            return JsonResponse(
                {"error": f"无法删除试卷「{paper.sequence}」：其下仍有关联题目 {q_count} 道，请先清空或转移题目。"},
                status=400,
            )
        seq = paper.sequence
        paper.delete()
        return JsonResponse({"success": True, "message": f"试卷「{seq}」已删除"})

    # PATCH / PUT
    if "category_id" in payload and payload.get("category_id"):
        cid = payload.get("category_id")
        if not str(cid).isdigit():
            return JsonResponse({"error": "无效的 category_id"}, status=400)
        new_cat = ExamPaperCategory.objects.select_related("subject").filter(
            id=int(cid), owner=user
        ).first()
        if not new_cat:
            return JsonResponse({"error": "目标试卷类别不存在或无权操作"}, status=404)
        paper.category = new_cat

    if "sequence" in payload:
        new_seq = (payload.get("sequence") or "").strip()
        if not new_seq:
            return JsonResponse({"error": "卷次名称不能为空"}, status=400)
        paper.sequence = new_seq

    if ExamPaper.objects.filter(category=paper.category, sequence=paper.sequence).exclude(id=paper.id).exists():
        return JsonResponse(
            {"error": f"类别「{paper.category.name}」下已存在卷次「{paper.sequence}」"},
            status=400,
        )
    paper.save()
    q_count = ExamQuestion.objects.filter(paper=paper, is_active=True, owner=user).count()
    return JsonResponse({"success": True, "paper": _serialize_paper(paper, q_count)})


@csrf_exempt
@require_http_methods(["POST", "PATCH", "PUT", "DELETE"])
@login_required_api
def api_manage_questions(request, q_id=None):
    """私有题目创建、编辑（含图片上传与 LaTeX 闭合校验）与停用/回收站删除"""
    user = request.user

    try:
        payload, is_multipart = _parse_json_or_multipart(request)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    # DELETE: 停用或移入回收站
    if request.method == "DELETE":
        target_id = q_id if q_id is not None else payload.get("id")
        if not target_id or not str(target_id).isdigit():
            return JsonResponse({"error": "缺少有效的题目 ID"}, status=400)
        q = ExamQuestion.objects.filter(id=int(target_id), owner=user).first()
        if not q:
            return JsonResponse({"error": "题目不存在或无权删除"}, status=404)

        deactivate_flag = str(
            request.GET.get("deactivate") or payload.get("deactivate") or ""
        ).lower() in ("1", "true", "yes")
        if deactivate_flag or request.GET.get("mode") == "deactivate":
            q.is_active = False
            q.save(update_fields=["is_active", "updated_at"])
            return JsonResponse({"success": True, "id": q.id, "is_active": False, "message": "题目已停用"})

        batch = recycle_delete(q, user=user, source="web")
        return JsonResponse({
            "success": True,
            "message": "题目已移入回收站",
            "recycle_batch_id": batch.id,
        })

    def _apply_common_fields(q, is_create=False):
        if is_create or "subject_id" in payload:
            sid = payload.get("subject_id")
            if not sid or not str(sid).isdigit():
                return "请提供有效的 subject_id"
            subj = Subject.objects.filter(id=int(sid), owner=user).first()
            if not subj:
                return "所属学科不存在或无权操作"
            q.subject = subj

        if "paper_id" in payload:
            pid = payload.get("paper_id")
            if pid in (None, "", 0, "0"):
                q.paper = None
            elif str(pid).isdigit():
                paper = ExamPaper.objects.filter(id=int(pid), owner=user).first()
                if not paper:
                    return "所属试卷不存在或无权绑定"
                q.paper = paper
            else:
                return "无效的 paper_id"

        if "chapter_id" in payload:
            cid = payload.get("chapter_id")
            if cid in (None, "", 0, "0"):
                q.chapter = None
            elif str(cid).isdigit():
                ch = Chapter.objects.filter(id=int(cid), subject__owner=user).first()
                if not ch:
                    return "所属章节不存在或无权绑定"
                q.chapter = ch
                q.chapter_name = ch.name
            else:
                return "无效的 chapter_id"

        if "year" in payload:
            raw_y = payload.get("year")
            if raw_y in (None, ""):
                q.year = None
            elif str(raw_y).isdigit():
                q.year = int(raw_y)
            else:
                return "year 必须为整数"

        if "page" in payload:
            raw_p = payload.get("page")
            if raw_p in (None, ""):
                q.page = None
            elif str(raw_p).isdigit():
                q.page = int(raw_p)
            else:
                return "page 必须为整数"

        if "score" in payload and payload.get("score") not in (None, ""):
            try:
                q.score = Decimal(str(payload.get("score")))
            except InvalidOperation:
                return "score 必须为有效数值"

        if "difficulty" in payload and payload.get("difficulty") not in (None, ""):
            try:
                d_val = int(payload.get("difficulty"))
            except (TypeError, ValueError):
                return "difficulty 必须为 1~5 的整数"
            if d_val < 1 or d_val > 5:
                return "difficulty 必须介于 1~5"
            q.difficulty = d_val

        for text_field in (
            "source",
            "source_file",
            "question_type",
            "question_number",
            "truncation_type",
            "content",
            "answer",
            "analysis",
            "trap_analysis",
            "chapter_name",
        ):
            if text_field in payload and payload.get(text_field) is not None:
                setattr(q, text_field, payload.get(text_field))

        if "options" in payload:
            opts = payload.get("options")
            if opts is None or opts == "":
                q.options = {}
            elif isinstance(opts, dict):
                q.options = opts
            else:
                return "options 必须为 JSON 对象"

        if "sub_questions" in payload:
            sq = payload.get("sub_questions")
            if sq is None or sq == "":
                q.sub_questions = []
            elif isinstance(sq, list):
                q.sub_questions = sq
            else:
                return "sub_questions 必须为 JSON 数组"

        if "is_active" in payload:
            raw_act = payload.get("is_active")
            if isinstance(raw_act, str):
                q.is_active = raw_act.lower() in ("1", "true", "yes")
            else:
                q.is_active = bool(raw_act)

        return None

    def _apply_media(q, created_files):
        for field_name in ("raw_image", "image", "answer_image"):
            clear_key = f"clear_{field_name}"
            if payload.get(clear_key) in (True, "true", "1", 1):
                clear_image_field(q, field_name)
                continue
            if is_multipart and field_name in request.FILES:
                resolved = resolve_media_source(
                    request.FILES[field_name], user=user, label=field_name
                )
                assign_image_field(q, field_name, resolved, created_files=created_files)
            elif field_name in payload:
                val = payload.get(field_name)
                if val in (None, ""):
                    clear_image_field(q, field_name)
                else:
                    resolved = resolve_media_source(val, user=user, label=field_name)
                    assign_image_field(q, field_name, resolved, created_files=created_files)

    def _apply_kps(q):
        kp_ids_raw = payload.get("knowledge_point_ids")
        if kp_ids_raw is None:
            return
        kp_ids = []
        if isinstance(kp_ids_raw, list):
            for x in kp_ids_raw:
                if str(x).isdigit():
                    kp_ids.append(int(x))
        if kp_ids:
            valid_kps = KnowledgePoint.objects.filter(
                id__in=kp_ids, chapter__subject__owner=user
            )
            q.knowledge_points.set(valid_kps)
        else:
            q.knowledge_points.clear()

    if request.method == "POST":
        q = ExamQuestion(owner=user, created_by=user)
        err = _apply_common_fields(q, is_create=True)
        if err:
            return JsonResponse({"error": err}, status=400)
        if not (q.content or "").strip():
            return JsonResponse({"error": "题干内容 content 不能为空"}, status=400)

        try:
            q.clean()
        except ValidationError as exc:
            return JsonResponse(
                {"error": "公式或内容校验失败", "details": exc.message_dict if hasattr(exc, "message_dict") else exc.messages},
                status=400,
            )

        try:
            with rollback_created_files() as created_files:
                with transaction.atomic():
                    _apply_media(q, created_files)
                    q.save()
                    _apply_kps(q)
        except MediaValidationError as exc:
            return JsonResponse({"error": str(exc)}, status=400)
        except ValidationError as exc:
            return JsonResponse({"error": str(exc)}, status=400)

        q = (
            ExamQuestion.objects.select_related(
                "owner", "subject", "chapter__parent", "paper__category"
            )
            .prefetch_related("knowledge_points", "subject__question_types")
            .get(id=q.id)
        )
        return JsonResponse({"success": True, "question": _serialize_question(q, simple=False)}, status=201)

    # PATCH / PUT
    target_id = q_id if q_id is not None else payload.get("id")
    if not target_id or not str(target_id).isdigit():
        return JsonResponse({"error": "缺少有效的题目 ID"}, status=400)
    q = ExamQuestion.objects.filter(id=int(target_id), owner=user).first()
    if not q:
        return JsonResponse({"error": "题目不存在或无权编辑"}, status=404)

    err = _apply_common_fields(q, is_create=False)
    if err:
        return JsonResponse({"error": err}, status=400)

    try:
        q.clean()
    except ValidationError as exc:
        return JsonResponse(
            {"error": "公式或内容校验失败", "details": exc.message_dict if hasattr(exc, "message_dict") else exc.messages},
            status=400,
        )

    try:
        with rollback_created_files() as created_files:
            with transaction.atomic():
                _apply_media(q, created_files)
                q.save()
                _apply_kps(q)
    except MediaValidationError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except ValidationError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    q = (
        ExamQuestion.objects.select_related(
            "owner", "subject", "chapter__parent", "paper__category"
        )
        .prefetch_related("knowledge_points", "subject__question_types")
        .get(id=q.id)
    )
    return JsonResponse({"success": True, "question": _serialize_question(q, simple=False)})
