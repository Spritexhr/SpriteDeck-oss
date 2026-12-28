# -*- coding: utf-8 -*-
"""
全局元数据、仪表盘统计与跨模块搜索 API 视图

严格实施完全平等的 UGC 私有隔离 + 已插卡带快照只读融合。
"""
from collections import defaultdict

from django.db import models
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from apps.cartridges.models import (
    CartridgeReleaseChapter,
    CartridgeReleaseKnowledgePoint,
    CartridgeReleaseNote,
    CartridgeReleasePaper,
    CartridgeReleaseQuestion,
)
from apps.cartridges.services.scope_service import (
    STANDARD_SUBJECT_TAGS,
    get_personal_uid_set,
    get_user_mounted_installs,
    get_visible_releases,
    parse_scope,
)
from apps.common.views_auth import login_required_api
from apps.questions.paper_assignment import paper_display


@require_http_methods(["GET"])
@login_required_api
def api_get_meta(request):
    """获取动态筛选项元数据（严格收口至本人私有 + 已插卡带快照融合）"""
    from apps.curriculum.models import Chapter, Subject, SubjectQuestionType
    from apps.mistakes.models import MistakeRecord, MistakeSource
    from apps.questions.models import ExamPaper, ExamQuestion
    from apps.sparks.models import SubjectSpark
    from apps.study_logs.models import ExamCountdownConfig, StudyDailyLog

    user = request.user
    scope_mode, cartridge_id = parse_scope(request)

    # 已插卡带列表（无论当前过滤什么 scope，均返回全量已挂载卡带用于前端切换器）
    mounted_installs = list(
        get_user_mounted_installs(user).select_related("cartridge__latest_release")
    )
    mounted_cartridges = []
    for inst in mounted_installs:
        c = inst.cartridge
        rel = inst.installed_release
        latest = c.latest_release
        mounted_cartridges.append({
            "id": c.id,
            "uid": str(c.uid),
            "title": c.title,
            "subject_tag": c.subject_tag,
            "subject_name": c.subject_name,
            "version": rel.version if rel else "",
            "latest_version": latest.version if latest else (rel.version if rel else ""),
            "cover_icon": c.cover_icon,
            "cover_color": c.cover_color,
            "allow_fork": c.allow_fork,
            "has_update": bool(latest and rel and latest.id != rel.id),
            "author_username": c.owner.username if c.owner_id else "",
        })

    releases = get_visible_releases(user, scope_mode=scope_mode, cartridge_id=cartridge_id)
    release_ids = [r.id for r in releases]

    # 1. 个人可见在用题过滤（排除工作台收纳隐藏类别）
    non_hidden_q_filter = (
        models.Q(is_active=True, owner=user)
        & (models.Q(paper__isnull=True) | models.Q(paper__category__is_hidden_in_workspace=False))
    )

    subjects_data = []
    chapters_data = []
    years_set = set()
    papers_data = []
    types_data = []
    type_display_map = dict(ExamQuestion.TYPE_CHOICES)

    personal_subjects = []
    if scope_mode != "cartridge":
        personal_subjects = list(
            Subject.objects.filter(owner=user)
            .annotate(
                question_count=models.Count(
                    "questions",
                    filter=(
                        models.Q(questions__is_active=True, questions__owner=user)
                        & (
                            models.Q(questions__paper__isnull=True)
                            | models.Q(questions__paper__category__is_hidden_in_workspace=False)
                        )
                    ),
                    distinct=True,
                )
            )
            .order_by("order", "id")
        )
        for s in personal_subjects:
            subjects_data.append({
                "id": s.id,
                "name": s.name,
                "code": s.code,
                "subject_tag": s.normalized_tag,
                "question_count": s.question_count,
                "is_readonly": False,
            })

        chapters = (
            Chapter.objects.filter(subject__owner=user)
            .select_related("subject", "parent")
            .annotate(
                question_count=models.Count(
                    "questions",
                    filter=(
                        models.Q(questions__is_active=True, questions__owner=user)
                        & (
                            models.Q(questions__paper__isnull=True)
                            | models.Q(questions__paper__category__is_hidden_in_workspace=False)
                        )
                    ),
                    distinct=True,
                )
            )
            .order_by("subject__order", "order", "id")
        )
        for c in chapters:
            chapters_data.append({
                "id": c.id,
                "name": c.name,
                "subject_id": c.subject_id,
                "parent_id": c.parent_id,
                "parent_name": c.parent.name if c.parent else None,
                "question_count": c.question_count,
                "is_readonly": False,
            })

        years_set.update(
            ExamQuestion.objects.filter(non_hidden_q_filter)
            .exclude(year__isnull=True)
            .values_list("year", flat=True)
            .distinct()
        )

        papers = (
            ExamPaper.objects.filter(
                owner=user, category__is_hidden_in_workspace=False
            )
            .select_related("category__subject")
            .annotate(
                question_count=models.Count(
                    "questions",
                    filter=models.Q(questions__is_active=True, questions__owner=user),
                )
            )
            .filter(question_count__gt=0)
            .order_by("category__subject__order", "category__name", "sequence", "id")
        )
        for paper in papers:
            papers_data.append({
                "id": paper.id,
                "subject_id": paper.category.subject_id,
                "category_name": paper.category.name,
                "sequence": paper.sequence,
                "question_count": paper.question_count,
                "is_readonly": False,
            })

        q_counts = {
            (item["subject_id"], item["question_type"]): item["cnt"]
            for item in ExamQuestion.objects.filter(non_hidden_q_filter)
            .values("subject_id", "question_type")
            .annotate(cnt=models.Count("id"))
        }

        sqt_qs = (
            SubjectQuestionType.objects.filter(is_active=True, subject__owner=user)
            .select_related("subject")
            .order_by("subject__order", "order", "id")
        )
        for sqt in sqt_qs:
            types_data.append({
                "id": sqt.id,
                "subject_id": sqt.subject_id,
                "subject_name": sqt.subject.name,
                "code": sqt.code,
                "name": sqt.name,
                "order": sqt.order,
                "count": q_counts.get((sqt.subject_id, sqt.code), 0),
                "is_readonly": False,
            })

        configured_pairs = {(sqt.subject_id, sqt.code) for sqt in sqt_qs}
        for (sub_id, q_type), cnt in q_counts.items():
            if sub_id and q_type and (sub_id, q_type) not in configured_pairs:
                sub = next((s for s in personal_subjects if s.id == sub_id), None)
                disp_name = type_display_map.get(q_type, q_type)
                if " (" in disp_name:
                    disp_name = disp_name.split(" (")[0]
                types_data.append({
                    "id": None,
                    "subject_id": sub_id,
                    "subject_name": sub.name if sub else "",
                    "code": q_type,
                    "name": disp_name,
                    "order": 99,
                    "count": cnt,
                    "is_readonly": False,
                })

    # 2. 已插卡带元数据融合（按 source_uid 对本人私有记录去重）
    if release_ids:
        personal_q_uids = (
            get_personal_uid_set(user, ExamQuestion, owner_field="owner")
            if scope_mode != "cartridge"
            else set()
        )
        personal_paper_uids = (
            get_personal_uid_set(user, ExamPaper, owner_field="owner")
            if scope_mode != "cartridge"
            else set()
        )

        crq_base = CartridgeReleaseQuestion.objects.filter(release_id__in=release_ids)
        if personal_q_uids:
            crq_base = crq_base.exclude(source_uid__in=personal_q_uids)

        rel_q_counts = dict(
            crq_base.values("release_id")
            .annotate(cnt=models.Count("id"))
            .values_list("release_id", "cnt")
        )
        years_set.update(
            crq_base.exclude(year__isnull=True).values_list("year", flat=True).distinct()
        )

        for rel in releases:
            c = rel.cartridge
            subjects_data.append({
                "id": f"crg-{rel.id}",
                "name": f"{c.cover_icon} {c.title}",
                "code": c.subject_tag,
                "subject_tag": c.subject_tag,
                "subject_name": c.subject_name,
                "question_count": rel_q_counts.get(rel.id, 0),
                "is_readonly": True,
                "cartridge_id": c.id,
            })

        cr_ch_counts = dict(
            crq_base.exclude(chapter_id__isnull=True)
            .values("chapter_id")
            .annotate(cnt=models.Count("id"))
            .values_list("chapter_id", "cnt")
        )
        for ch in (
            CartridgeReleaseChapter.objects.filter(release_id__in=release_ids)
            .select_related("parent")
            .order_by("release_id", "order", "id")
        ):
            chapters_data.append({
                "id": f"crc-{ch.id}",
                "name": ch.name,
                "subject_id": f"crg-{ch.release_id}",
                "parent_id": f"crc-{ch.parent_id}" if ch.parent_id else None,
                "parent_name": ch.parent.name if ch.parent else None,
                "question_count": cr_ch_counts.get(ch.id, 0),
                "is_readonly": True,
            })

        cr_paper_counts = dict(
            crq_base.exclude(paper_id__isnull=True)
            .values("paper_id")
            .annotate(cnt=models.Count("id"))
            .values_list("paper_id", "cnt")
        )
        cr_papers = CartridgeReleasePaper.objects.filter(release_id__in=release_ids)
        if personal_paper_uids:
            cr_papers = cr_papers.exclude(source_uid__in=personal_paper_uids)
        for cp in cr_papers.order_by("release_id", "category_name", "order", "id"):
            cnt = cr_paper_counts.get(cp.id, 0)
            if cnt > 0:
                papers_data.append({
                    "id": f"crp-{cp.id}",
                    "subject_id": f"crg-{cp.release_id}",
                    "category_name": cp.category_name,
                    "sequence": cp.sequence,
                    "question_count": cnt,
                    "is_readonly": True,
                })

        cr_type_counts = defaultdict(lambda: {"cnt": 0, "disp": ""})
        for rel_id, q_type, q_disp in crq_base.values_list(
            "release_id", "question_type", "question_type_display"
        ):
            entry = cr_type_counts[(rel_id, q_type)]
            entry["cnt"] += 1
            if q_disp and not entry["disp"]:
                entry["disp"] = q_disp

        rel_map = {r.id: r for r in releases}
        for (rel_id, q_type), entry in cr_type_counts.items():
            rel = rel_map.get(rel_id)
            disp_name = entry["disp"] or type_display_map.get(q_type, q_type)
            if " (" in disp_name:
                disp_name = disp_name.split(" (")[0]
            types_data.append({
                "id": None,
                "subject_id": f"crg-{rel_id}",
                "subject_name": rel.cartridge.title if rel else "",
                "code": q_type,
                "name": disp_name,
                "order": 99,
                "count": entry["cnt"],
                "is_readonly": True,
            })

    years = sorted(years_set, reverse=True)

    error_reasons = [
        {"code": code, "name": label}
        for code, label in MistakeRecord.REASON_CHOICES
    ]
    mastery_levels = [
        {"level": lvl, "name": label}
        for lvl, label in MistakeRecord.MASTERY_CHOICES
    ]

    source_qs = MistakeSource.objects.filter(is_active=True, user=user)
    sorted_sources = sorted(source_qs, key=lambda s: (s.order, s.id))
    seen_source_codes = set()
    source_categories = []
    for s in sorted_sources:
        clean_code = (s.name or "").strip()
        if not clean_code or clean_code in seen_source_codes:
            continue
        seen_source_codes.add(clean_code)
        source_categories.append({
            "id": s.id,
            "code": clean_code,
            "name": f"{s.icon} {clean_code}" if s.icon else clean_code,
            "raw_name": clean_code,
            "badge_color": s.badge_color,
            "subject_id": s.subject_id,
            "is_custom": bool(s.user_id),
        })

    spark_types = [
        {"code": code, "name": label}
        for code, label in SubjectSpark.SPARK_TYPE_CHOICES
    ]
    spark_statuses = [
        {"code": code, "name": label}
        for code, label in SubjectSpark.STATUS_CHOICES
    ]
    moods = [
        {"code": code, "name": label}
        for code, label in StudyDailyLog.MOOD_CHOICES
    ]

    countdown_config = ExamCountdownConfig.get_active_config(user=user)
    countdown_data = countdown_config.calculate_countdown() if countdown_config else {}
    roadmap = countdown_data.get("weeks_roadmap", [])
    current_week = countdown_data.get("current_week", 1)
    total_weeks = countdown_data.get("total_weeks", 14)

    existing_weeks = set(
        MistakeRecord.objects.filter(user=user).values_list("week_number", flat=True).distinct()
    )

    weeks_data = []
    max_week_num = max([total_weeks, current_week] + list(existing_weeks) + [1])
    for w in range(1, max_week_num + 1):
        roadmap_item = next((item for item in roadmap if item["week"] == w), None)
        is_cur = (w == current_week and countdown_data.get("status") == "in_progress")
        is_past = roadmap_item.get("is_past", False) if roadmap_item else (w < current_week)
        range_display = roadmap_item.get("range_display", "") if roadmap_item else ""

        name = f"第 {w} 周产生的错题" + (" (本周)" if is_cur else "")
        weeks_data.append({
            "week": w,
            "name": name,
            "raw_name": f"第 {w} 周产生的错题",
            "range_display": range_display,
            "is_current": is_cur,
            "is_past": is_past,
            "has_mistakes": w in existing_weeks,
        })

    weeks_data.append({
        "week": 0,
        "name": "第 1 周前产生的错题",
        "raw_name": "第 1 周前产生的错题",
        "range_display": "开学预备期",
        "is_current": False,
        "is_past": True,
        "has_mistakes": 0 in existing_weeks,
    })

    return JsonResponse({
        "subjects": subjects_data,
        "chapters": chapters_data,
        "years": years,
        "papers": papers_data,
        "types": types_data,
        "mounted_cartridges": mounted_cartridges,
        "subject_tags": STANDARD_SUBJECT_TAGS,
        "error_reasons": error_reasons,
        "mastery_levels": mastery_levels,
        "source_categories": source_categories,
        "spark_types": spark_types,
        "spark_statuses": spark_statuses,
        "moods": moods,
        "weeks": weeks_data,
    })


@require_http_methods(["GET"])
@login_required_api
def api_dashboard_stats(request):
    """获取全站核心概览数据与复盘热力指标 (本人私有 + 已插卡带快照去重统计)"""
    from apps.curriculum.models import KnowledgePoint
    from apps.mistakes.models import MistakeRecord
    from apps.mistakes.views import _serialize_mistake
    from apps.questions.models import ExamQuestion
    from apps.sparks.models import SubjectSpark
    from apps.sparks.views import _serialize_spark
    from apps.study_logs.models import ExamCountdownConfig, StudyDailyLog
    from apps.study_logs.views import _serialize_daily_log

    user = request.user
    now = timezone.now()
    start_of_week = (now - timezone.timedelta(days=now.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    mounted_installs = list(
        get_user_mounted_installs(user).select_related("cartridge__latest_release")
    )
    mounted_cartridges_count = len(mounted_installs)
    pending_updates_count = sum(
        1
        for inst in mounted_installs
        if inst.cartridge.latest_release_id
        and inst.installed_release_id
        and inst.cartridge.latest_release_id != inst.installed_release_id
    )
    release_ids = [inst.installed_release_id for inst in mounted_installs if inst.installed_release_id]

    personal_q_count = (
        ExamQuestion.objects.filter(owner=user, is_active=True)
        .filter(models.Q(paper__isnull=True) | models.Q(paper__category__is_hidden_in_workspace=False))
        .count()
    )
    personal_kp_count = KnowledgePoint.objects.filter(chapter__subject__owner=user).count()
    personal_spark_count = SubjectSpark.objects.filter(user=user).count()

    extra_q_count = 0
    extra_kp_count = 0
    extra_spark_count = 0
    if release_ids:
        personal_q_uids = get_personal_uid_set(user, ExamQuestion, owner_field="owner")
        crq_qs = CartridgeReleaseQuestion.objects.filter(release_id__in=release_ids)
        if personal_q_uids:
            crq_qs = crq_qs.exclude(source_uid__in=personal_q_uids)
        extra_q_count = crq_qs.count()

        personal_kp_uids = get_personal_uid_set(user, KnowledgePoint, owner_field="chapter__subject__owner")
        crkp_qs = CartridgeReleaseKnowledgePoint.objects.filter(release_id__in=release_ids)
        if personal_kp_uids:
            crkp_qs = crkp_qs.exclude(source_uid__in=personal_kp_uids)
        extra_kp_count = crkp_qs.count()

        personal_spark_uids = get_personal_uid_set(user, SubjectSpark, owner_field="user")
        crn_qs = CartridgeReleaseNote.objects.filter(release_id__in=release_ids)
        if personal_spark_uids:
            crn_qs = crn_qs.exclude(source_uid__in=personal_spark_uids)
        extra_spark_count = crn_qs.count()

    total_questions = personal_q_count + extra_q_count
    total_kp = personal_kp_count + extra_kp_count
    total_sparks = personal_spark_count + extra_spark_count

    total_mistakes = MistakeRecord.objects.filter(user=user).count()
    this_week_mistakes = MistakeRecord.objects.filter(user=user, created_at__gte=start_of_week).count()
    this_week_due = MistakeRecord.objects.filter(
        user=user, is_resolved=False, created_at__gte=start_of_week
    ).count()
    due_mistakes = MistakeRecord.objects.filter(user=user, is_resolved=False).count()
    resolved_mistakes = MistakeRecord.objects.filter(user=user, is_resolved=True).count()
    starred_mistakes = MistakeRecord.objects.filter(user=user, is_starred=True).count()

    recent_due = (
        MistakeRecord.objects.select_related(
            "subject",
            "source",
            "question__owner",
            "question__subject",
            "question__chapter",
            "cartridge_question__release__cartridge__owner",
        )
        .prefetch_related("knowledge_points")
        .filter(user=user, is_resolved=False)
        .order_by("-is_starred", "-created_at")[:6]
    )

    recent_sparks = (
        SubjectSpark.objects.select_related("user", "subject", "chapter")
        .filter(user=user)
        .order_by("-created_at")[:6]
    )

    recent_logs = (
        StudyDailyLog.objects.filter(user=user)
        .prefetch_related("subjects")
        .order_by("-date")[:7]
    )

    countdown_config = ExamCountdownConfig.get_active_config(user=user)
    countdown_data = countdown_config.calculate_countdown()

    return JsonResponse({
        "stats": {
            "total_questions": total_questions,
            "total_mistakes": total_mistakes,
            "this_week_mistakes": this_week_mistakes,
            "this_week_due": this_week_due,
            "due_mistakes": due_mistakes,
            "resolved_mistakes": resolved_mistakes,
            "starred_mistakes": starred_mistakes,
            "total_knowledge_points": total_kp,
            "total_sparks": total_sparks,
            "total_notes": total_sparks,
            "mounted_cartridges_count": mounted_cartridges_count,
            "pending_updates_count": pending_updates_count,
        },
        "countdown": countdown_data,
        "recent_due_mistakes": [_serialize_mistake(m) for m in recent_due],
        "recent_sparks": [_serialize_spark(s) for s in recent_sparks],
        "recent_notes": [_serialize_spark(s) for s in recent_sparks],
        "recent_daily_logs": [_serialize_daily_log(l) for l in recent_logs],
    })


@require_http_methods(["GET"])
@login_required_api
def api_global_search(request):
    """
    统一全局搜索接口 (供顶部 ⌘K 全局搜索面板使用)
    严格隔离至用户本人私有数据 + 已插卡带快照（按 source_uid 去重）
    """
    from apps.curriculum.models import KnowledgePoint
    from apps.mistakes.models import MistakeRecord
    from apps.questions.models import ExamQuestion
    from apps.sparks.models import SubjectSpark

    user = request.user
    q = request.GET.get("q", "").strip()
    if not q:
        return JsonResponse({
            "questions": [],
            "mistakes": [],
            "knowledge_points": [],
            "sparks": [],
        })

    terms = q.split()
    releases = get_visible_releases(user, scope_mode="all")
    release_ids = [r.id for r in releases]

    # 1. 真题匹配（本人私有 + 已插卡带去重）
    q_filter = models.Q(owner=user, is_active=True) & (
        models.Q(paper__isnull=True) | models.Q(paper__category__is_hidden_in_workspace=False)
    )
    for term in terms:
        clean_t = term.lstrip("#")
        term_q = (
            models.Q(content__icontains=term)
            | models.Q(question_number__icontains=term)
            | models.Q(analysis__icontains=term)
            | models.Q(subject__name__icontains=term)
            | models.Q(chapter__name__icontains=term)
            | models.Q(knowledge_points__name__icontains=term)
            | models.Q(paper__category__name__icontains=term)
            | models.Q(paper__sequence__icontains=term)
        )
        if clean_t.isdigit():
            term_q |= models.Q(id=int(clean_t)) | models.Q(question_number__icontains=clean_t)
            if len(clean_t) == 4:
                term_q |= models.Q(year=int(clean_t)) | models.Q(paper__sequence=clean_t)
        q_filter &= term_q

    questions = (
        ExamQuestion.objects.select_related("subject", "paper__category")
        .prefetch_related("knowledge_points")
        .filter(q_filter)
        .distinct()
        .order_by("-year", "id")[:6]
    )
    questions_data = [
        {
            "id": item.id,
            "title": (
                f"[{item.subject.name if item.subject else '未分类'}] "
                f"{item.question_number or '#' + str(item.id)} "
                f"({paper_display(item) or '未分卷'})"
            ),
            "snippet": item.content[:100],
            "type": "question",
            "url": f"/questions/{item.id}",
        }
        for item in questions
    ]

    if release_ids and len(questions_data) < 6:
        personal_q_uids = get_personal_uid_set(user, ExamQuestion, owner_field="owner")
        crq_filter = models.Q(release_id__in=release_ids)
        for term in terms:
            clean_t = term.lstrip("#")
            term_c = (
                models.Q(content__icontains=term)
                | models.Q(question_number__icontains=term)
                | models.Q(analysis__icontains=term)
                | models.Q(release__cartridge__subject_name__icontains=term)
                | models.Q(release__cartridge__title__icontains=term)
                | models.Q(chapter__name__icontains=term)
                | models.Q(knowledge_points__name__icontains=term)
                | models.Q(paper__category_name__icontains=term)
                | models.Q(paper__sequence__icontains=term)
            )
            if clean_t.isdigit():
                term_c |= models.Q(question_number__icontains=clean_t)
                if len(clean_t) == 4:
                    term_c |= models.Q(year=int(clean_t)) | models.Q(paper__sequence=clean_t)
            crq_filter &= term_c

        crq_qs = (
            CartridgeReleaseQuestion.objects.select_related("release__cartridge", "paper")
            .filter(crq_filter)
        )
        if personal_q_uids:
            crq_qs = crq_qs.exclude(source_uid__in=personal_q_uids)
        remain = 6 - len(questions_data)
        for item in crq_qs.distinct().order_by("-year", "id")[:remain]:
            paper_str = (
                f"{item.paper.category_name} {item.paper.sequence}"
                if item.paper
                else (f"{item.year}年" if item.year else "卡带题")
            )
            questions_data.append({
                "id": f"crq-{item.id}",
                "title": (
                    f"[{item.release.cartridge.title}] "
                    f"{item.question_number or '#crq-' + str(item.id)} ({paper_str})"
                ),
                "snippet": item.content[:100],
                "type": "question",
                "is_readonly": True,
                "url": f"/questions/crq-{item.id}",
            })

    # 2. 错题匹配 (仅当前用户)
    m_filter = models.Q(user=user)
    for term in terms:
        clean_t = term.lstrip("#")
        term_m = (
            models.Q(custom_content__icontains=term)
            | models.Q(my_mistake_detail__icontains=term)
            | models.Q(takeaway_notes__icontains=term)
            | models.Q(question__content__icontains=term)
            | models.Q(question__question_number__icontains=term)
            | models.Q(subject__name__icontains=term)
            | models.Q(knowledge_points__name__icontains=term)
        )
        if clean_t.isdigit():
            term_m |= models.Q(id=int(clean_t)) | models.Q(question__id=int(clean_t))
        m_filter &= term_m

    mistakes = (
        MistakeRecord.objects.select_related("subject", "question__subject")
        .prefetch_related("knowledge_points")
        .filter(m_filter)
        .distinct()
        .order_by("-id")[:6]
    )
    mistakes_data = []
    for item in mistakes:
        title_str = (
            item.question.content[:40]
            if item.question and item.question.content
            else (
                item.custom_content[:40]
                if item.custom_content
                else (
                    str(item.question_snapshot.get("content", ""))[:40]
                    if item.question_snapshot and item.question_snapshot.get("content")
                    else f"错题 #{item.id}"
                )
            )
        )
        sub_name = (
            item.subject.name
            if item.subject
            else (
                item.question.subject.name
                if item.question and item.question.subject
                else "错题"
            )
        )
        mistakes_data.append({
            "id": item.id,
            "title": f"[{sub_name}] {item.get_error_reason_type_display()[:6]} (错题 #{item.id})",
            "snippet": item.my_mistake_detail or item.takeaway_notes or title_str,
            "type": "mistake",
            "url": f"/mistakes/{item.id}",
        })

    # 3. 核心考点匹配（本人私有 + 已插卡带去重）
    kp_filter = models.Q(chapter__subject__owner=user)
    for term in terms:
        kp_filter &= (
            models.Q(name__icontains=term)
            | models.Q(core_formulas__icontains=term)
            | models.Q(summary_notes__icontains=term)
            | models.Q(chapter__name__icontains=term)
            | models.Q(chapter__subject__name__icontains=term)
        )
    kps = (
        KnowledgePoint.objects.select_related("chapter__subject")
        .filter(kp_filter)
        .distinct()
        .order_by("-importance", "-frequency")[:6]
    )
    kps_data = [
        {
            "id": item.id,
            "title": f"[{item.chapter.subject.name}] {item.name}",
            "snippet": item.core_formulas[:100] if item.core_formulas else (
                item.summary_notes[:100] if item.summary_notes else ""
            ),
            "type": "knowledge_point",
            "url": f"/knowledge-tree?kp_id={item.id}",
        }
        for item in kps
    ]

    if release_ids and len(kps_data) < 6:
        personal_kp_uids = get_personal_uid_set(user, KnowledgePoint, owner_field="chapter__subject__owner")
        crkp_filter = models.Q(release_id__in=release_ids)
        for term in terms:
            crkp_filter &= (
                models.Q(name__icontains=term)
                | models.Q(core_formulas__icontains=term)
                | models.Q(summary_notes__icontains=term)
                | models.Q(chapter__name__icontains=term)
                | models.Q(release__cartridge__title__icontains=term)
                | models.Q(release__cartridge__subject_name__icontains=term)
            )
        crkp_qs = CartridgeReleaseKnowledgePoint.objects.select_related(
            "release__cartridge"
        ).filter(crkp_filter)
        if personal_kp_uids:
            crkp_qs = crkp_qs.exclude(source_uid__in=personal_kp_uids)
        remain = 6 - len(kps_data)
        for item in crkp_qs.distinct().order_by("-importance", "-frequency")[:remain]:
            kps_data.append({
                "id": f"crk-{item.id}",
                "title": f"[{item.release.cartridge.title}] {item.name}",
                "snippet": item.core_formulas[:100] if item.core_formulas else (
                    item.summary_notes[:100] if item.summary_notes else ""
                ),
                "type": "knowledge_point",
                "is_readonly": True,
                "url": f"/knowledge-tree?kp_id=crk-{item.id}",
            })

    # 4. Spark 笔记匹配（本人私有 + 已插卡带去重）
    s_filter = models.Q(user=user)
    for term in terms:
        clean_t = term.lstrip("#")
        term_s = (
            models.Q(title__icontains=term)
            | models.Q(content__icontains=term)
            | models.Q(subject__name__icontains=term)
            | models.Q(knowledge_points__name__icontains=term)
        )
        if clean_t.isdigit():
            term_s |= models.Q(id=int(clean_t))
        s_filter &= term_s

    sparks = (
        SubjectSpark.objects.select_related("subject")
        .filter(s_filter)
        .distinct()
        .order_by("-created_at")[:6]
    )
    sparks_data = [
        {
            "id": item.id,
            "title": f"[{item.subject.name if item.subject else '笔记'}] {item.title}",
            "snippet": item.content[:100],
            "type": "spark",
            "url": f"/sparks?spark_id={item.id}",
        }
        for item in sparks
    ]

    if release_ids and len(sparks_data) < 6:
        personal_spark_uids = get_personal_uid_set(user, SubjectSpark, owner_field="user")
        crn_filter = models.Q(release_id__in=release_ids)
        for term in terms:
            crn_filter &= (
                models.Q(title__icontains=term)
                | models.Q(content__icontains=term)
                | models.Q(release__cartridge__title__icontains=term)
                | models.Q(release__cartridge__subject_name__icontains=term)
                | models.Q(knowledge_points__name__icontains=term)
            )
        crn_qs = CartridgeReleaseNote.objects.select_related(
            "release__cartridge"
        ).filter(crn_filter)
        if personal_spark_uids:
            crn_qs = crn_qs.exclude(source_uid__in=personal_spark_uids)
        remain = 6 - len(sparks_data)
        for item in crn_qs.distinct().order_by("-release__created_at", "-id")[:remain]:
            sparks_data.append({
                "id": f"crn-{item.id}",
                "title": f"[{item.release.cartridge.title}] {item.title}",
                "snippet": item.content[:100],
                "type": "spark",
                "is_readonly": True,
                "url": f"/sparks?spark_id=crn-{item.id}",
            })

    return JsonResponse({
        "questions": questions_data,
        "mistakes": mistakes_data,
        "knowledge_points": kps_data,
        "sparks": sparks_data,
    })
