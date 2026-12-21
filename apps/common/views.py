# -*- coding: utf-8 -*-
"""
全局元数据、仪表盘统计与跨模块搜索 API 视图
"""
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django.db import models
from apps.common.views_auth import login_required_api
from apps.questions.paper_assignment import paper_display


@require_http_methods(["GET"])
@login_required_api
def api_get_meta(request):
    """获取动态筛选项元数据 (学科列表、章节树状快照、真实年份分布、题型列表、错因、掌握度、灵感类型与心态)"""
    from apps.curriculum.models import Subject, Chapter
    from apps.questions.models import ExamQuestion
    from apps.mistakes.models import MistakeRecord, MistakeSource
    from apps.sparks.models import SubjectSpark
    from apps.study_logs.models import StudyDailyLog

    subjects = Subject.objects.all().order_by("order", "id")
    subjects_data = [
        {
            "id": s.id,
            "name": s.name,
            "code": s.code,
            "question_count": s.questions.count(),
        }
        for s in subjects
    ]

    # 所有章节列表 (含所属学科与父级章节关系，便于前端做级联筛选)
    chapters = Chapter.objects.select_related("subject", "parent").all().order_by("subject__order", "order", "id")
    chapters_data = [
        {
            "id": c.id,
            "name": c.name,
            "subject_id": c.subject_id,
            "parent_id": c.parent_id,
            "parent_name": c.parent.name if c.parent else None,
            "question_count": c.questions.filter(is_active=True).count(),
        }
        for c in chapters
    ]

    years = list(
        ExamQuestion.objects.filter(is_active=True).exclude(year__isnull=True)
        .values_list("year", flat=True)
        .distinct()
        .order_by("-year")
    )

    # 选卷用科目下的试卷类别和卷次。年份列表只保留给尚未挂卷的旧数据。
    from apps.questions.models import ExamPaper

    papers = (
        ExamPaper.objects.select_related("category__subject")
        .annotate(
            question_count=models.Count(
                "questions",
                filter=models.Q(questions__is_active=True),
            )
        )
        .filter(question_count__gt=0)
        .order_by("category__subject__order", "category__name", "sequence", "id")
    )
    papers_data = [
        {
            "id": paper.id,
            "subject_id": paper.category.subject_id,
            "category_name": paper.category.name,
            "sequence": paper.sequence,
            "question_count": paper.question_count,
        }
        for paper in papers
    ]

    from apps.curriculum.models import SubjectQuestionType

    # 统计全库 (subject_id, question_type) 的真实题目数量
    q_counts = {
        (item["subject_id"], item["question_type"]): item["cnt"]
        for item in ExamQuestion.objects.filter(is_active=True).values("subject_id", "question_type")
        .annotate(cnt=models.Count("id"))
    }


    # 动态查询所有启用的学科题型
    sqt_qs = SubjectQuestionType.objects.filter(is_active=True).select_related("subject").order_by("subject__order", "order", "id")
    types_data = [
        {
            "id": sqt.id,
            "subject_id": sqt.subject_id,
            "subject_name": sqt.subject.name,
            "code": sqt.code,
            "name": sqt.name,
            "order": sqt.order,
            "count": q_counts.get((sqt.subject_id, sqt.code), 0),
        }
        for sqt in sqt_qs
    ]

    # 兜底：若有未在配置中登记但真实存在的 (subject_id, question_type)，自动补全
    configured_pairs = {(sqt.subject_id, sqt.code) for sqt in sqt_qs}
    type_display_map = dict(ExamQuestion.TYPE_CHOICES)
    for (sub_id, q_type), cnt in q_counts.items():
        if sub_id and q_type and (sub_id, q_type) not in configured_pairs:
            sub = next((s for s in subjects if s.id == sub_id), None)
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
            })


    error_reasons = [
        {"code": code, "name": label}
        for code, label in MistakeRecord.REASON_CHOICES
    ]

    mastery_levels = [
        {"level": lvl, "name": label}
        for lvl, label in MistakeRecord.MASTERY_CHOICES
    ]

    source_qs = MistakeSource.objects.filter(is_active=True)
    user = getattr(request, "user", None)
    if user and user.is_authenticated and not user.is_superuser:
        source_qs = source_qs.filter(user=user)
    elif not user or not user.is_authenticated:
        source_qs = source_qs.none()

    # 按照优先级排序与名称去重：
    # 1. 优先按 order 升序
    # 2. 同 order 且同名时：优先保留当前用户专属项 (user=user)
    # 3. 按唯一名称 (code/raw_name) 去重，杜绝前端筛选下拉框出现重复选项
    sorted_sources = sorted(
        source_qs,
        key=lambda s: (
            s.order,
            0 if (user and s.user_id == getattr(user, "id", None)) else 1,
            s.id,
        ),
    )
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
            "is_custom": bool(s.user),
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

    # 动态获取备考周次列表 (基于当前激活的倒计时配置与实际错题分布)
    from apps.study_logs.models import ExamCountdownConfig
    countdown_config = ExamCountdownConfig.get_active_config(user=user)
    countdown_data = countdown_config.calculate_countdown() if countdown_config else {}
    roadmap = countdown_data.get("weeks_roadmap", [])
    current_week = countdown_data.get("current_week", 1)
    total_weeks = countdown_data.get("total_weeks", 14)

    mistake_weeks_qs = MistakeRecord.objects
    if user and user.is_authenticated and not user.is_superuser:
        mistake_weeks_qs = mistake_weeks_qs.filter(models.Q(user=user) | models.Q(user__isnull=True))
    existing_weeks = set(mistake_weeks_qs.values_list("week_number", flat=True).distinct())

    weeks_data = []
    # 1. 正常周次 (1 到 total_weeks，确保至少覆盖当前周与已有错题周次)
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

    # 2. 第 1 周前产生的错题 (预备周)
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
    """获取全站核心概览数据与复盘热力指标 (多用户个人数据强隔离)"""
    from apps.curriculum.models import KnowledgePoint
    from apps.questions.models import ExamQuestion
    from apps.mistakes.models import MistakeRecord
    from apps.sparks.models import SubjectSpark
    from apps.study_logs.models import StudyDailyLog, ExamCountdownConfig
    from apps.mistakes.views import _serialize_mistake
    from apps.sparks.views import _serialize_spark
    from apps.study_logs.views import _serialize_daily_log

    user = request.user
    now = timezone.now()
    start_of_week = (now - timezone.timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)

    total_questions = ExamQuestion.objects.filter(is_active=True).count()
    total_mistakes = MistakeRecord.objects.filter(user=user).count()
    this_week_mistakes = MistakeRecord.objects.filter(user=user, created_at__gte=start_of_week).count()
    this_week_due = MistakeRecord.objects.filter(user=user, is_resolved=False, created_at__gte=start_of_week).count()
    due_mistakes = MistakeRecord.objects.filter(user=user, is_resolved=False).count()
    resolved_mistakes = MistakeRecord.objects.filter(user=user, is_resolved=True).count()
    starred_mistakes = MistakeRecord.objects.filter(user=user, is_starred=True).count()
    total_kp = KnowledgePoint.objects.count()
    total_sparks = SubjectSpark.objects.filter(user=user).count()
    
    # 周度待复盘错题 (仅当前用户未攻克、重点标星、最新录入，最多 6 条)
    recent_due = MistakeRecord.objects.select_related("question__subject", "question__chapter").prefetch_related("knowledge_points").filter(
        user=user,
        is_resolved=False
    ).order_by("-is_starred", "-created_at")[:6]
    
    # 最新 Spark 灵感 (仅当前用户，最多 6 条)
    recent_sparks = SubjectSpark.objects.select_related("subject", "chapter").filter(user=user).order_by("-created_at")[:6]
    
    # 近 7 天日记打卡 (仅当前用户)
    recent_logs = StudyDailyLog.objects.filter(user=user).prefetch_related("subjects").order_by("-date")[:7]
    
    # 考研目标与第几周倒计时数据 (优先当前用户个性化配置)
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
    同时查找：真题、错题、核心考点、Spark 灵感 (用户隔离)
    """
    from apps.curriculum.models import KnowledgePoint
    from apps.questions.models import ExamQuestion
    from apps.mistakes.models import MistakeRecord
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

    # 多词拆分支持 (例如: "2002 极限", "化工 传热", "#12")
    terms = q.split()

    # 1. 真题匹配 (公共真题或自己创建的真题，前 6 条)
    q_filter = models.Q(created_by__isnull=True) | models.Q(created_by=user)
    for term in terms:
        clean_t = term.lstrip("#")
        term_q = (
            models.Q(content__icontains=term) |
            models.Q(question_number__icontains=term) |
            models.Q(analysis__icontains=term) |
            models.Q(subject__name__icontains=term) |
            models.Q(chapter__name__icontains=term) |
            models.Q(knowledge_points__name__icontains=term) |
            models.Q(paper__category__name__icontains=term) |
            models.Q(paper__sequence__icontains=term)
        )
        if clean_t.isdigit():
            term_q |= models.Q(id=int(clean_t)) | models.Q(question_number__icontains=clean_t)
            if len(clean_t) == 4:
                term_q |= models.Q(year=int(clean_t)) | models.Q(paper__sequence=clean_t)
        q_filter &= term_q

    questions = (
        ExamQuestion.objects.filter(is_active=True).select_related("subject", "paper__category")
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

    # 2. 错题匹配 (仅当前用户的错题，前 6 条)
    m_filter = models.Q(user=user)
    for term in terms:
        clean_t = term.lstrip("#")
        term_m = (
            models.Q(custom_content__icontains=term) |
            models.Q(my_mistake_detail__icontains=term) |
            models.Q(takeaway_notes__icontains=term) |
            models.Q(question__content__icontains=term) |
            models.Q(question__question_number__icontains=term) |
            models.Q(subject__name__icontains=term) |
            models.Q(knowledge_points__name__icontains=term)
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
            item.question.content[:40] if item.question and item.question.content
            else (item.custom_content[:40] if item.custom_content else f"错题 #{item.id}")
        )
        sub_name = item.subject.name if item.subject else (item.question.subject.name if item.question and item.question.subject else "错题")
        mistakes_data.append({
            "id": item.id,
            "title": f"[{sub_name}] {item.get_error_reason_type_display()[:6]} (错题 #{item.id})",
            "snippet": item.my_mistake_detail or item.takeaway_notes or title_str,
            "type": "mistake",
            "url": f"/mistakes/{item.id}",
        })

    # 3. 核心考点匹配 (前 6 条)
    kp_filter = models.Q()
    for term in terms:
        kp_filter &= (
            models.Q(name__icontains=term) |
            models.Q(core_formulas__icontains=term) |
            models.Q(summary_notes__icontains=term) |
            models.Q(chapter__name__icontains=term) |
            models.Q(chapter__subject__name__icontains=term)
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
            "snippet": item.core_formulas[:100] if item.core_formulas else (item.summary_notes[:100] if item.summary_notes else ""),
            "type": "knowledge_point",
            "url": f"/knowledge-tree?kp_id={item.id}",
        }
        for item in kps
    ]

    # 4. Spark 灵感匹配 (仅当前用户的灵感，前 6 条)
    s_filter = models.Q(user=user)
    for term in terms:
        clean_t = term.lstrip("#")
        term_s = (
            models.Q(title__icontains=term) |
            models.Q(content__icontains=term) |
            models.Q(subject__name__icontains=term) |
            models.Q(knowledge_points__name__icontains=term)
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

    return JsonResponse({
        "questions": questions_data,
        "mistakes": mistakes_data,
        "knowledge_points": kps_data,
        "sparks": sparks_data,
    })
