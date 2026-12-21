# -*- coding: utf-8 -*-
"""
课程体系管理后台定制 (Subject, Chapter, KnowledgePoint)
"""
from django.contrib import admin
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.db import models

from apps.common.admin_utils import TenantIsolationAdminMixin, PublicCurriculumAdminMixin
from apps.common.services.single_user_service import is_single_user_mode
from .filters import ChapterCascadeListFilter
from .models import Subject, Chapter, KnowledgePoint, MindMap, SubjectQuestionType


class SubjectQuestionTypeInline(admin.TabularInline):
    model = SubjectQuestionType
    extra = 1
    fields = ["order", "code", "name", "score_default", "is_active", "description"]
    verbose_name = "学科题型"
    verbose_name_plural = "📋 本学科专属题型配置"


@admin.register(Subject)
class SubjectAdmin(PublicCurriculumAdminMixin, admin.ModelAdmin):
    list_display = ["id", "name", "code", "order", "get_managed_by_display", "get_chapter_count", "get_question_count", "created_at"]
    list_editable = ["order"]
    search_fields = ["name", "code"]
    filter_horizontal = ["managed_by"]
    inlines = [SubjectQuestionTypeInline]


    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("managed_by").annotate(
            annotated_chapter_count=models.Count("chapters", distinct=True),
            annotated_question_count=models.Count("questions", distinct=True),
        )

    fieldsets = (
        ("📚 科目基本信息", {
            "fields": (
                "name",
                ("code", "order"),
                "managed_by",
            )
        }),
        ("📝 附加说明", {
            "classes": ("collapse",),
            "fields": ("description",),
        }),
    )

    def get_list_display(self, request):
        displays = list(super().get_list_display(request))
        if is_single_user_mode():
            displays = [d for d in displays if d != "get_managed_by_display"]
        return displays

    def get_fieldsets(self, request, obj=None):
        if is_single_user_mode():
            return (
                ("📚 科目基本信息", {
                    "fields": (
                        "name",
                        ("code", "order"),
                    )
                }),
                ("📝 附加说明", {
                    "classes": ("collapse",),
                    "fields": ("description",),
                }),
            )
        return self.fieldsets

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context["single_user_mode"] = is_single_user_mode()
        return super().changelist_view(request, extra_context=extra_context)

    def has_add_permission(self, request):
        """严格守卫：只有超级管理员可以添加学科"""
        return bool(request.user and request.user.is_superuser)

    def has_delete_permission(self, request, obj=None):
        """严格守卫：只有超级管理员可以删除学科"""
        return bool(request.user and request.user.is_superuser)

    def get_managed_by_display(self, obj):
        teachers = obj.managed_by.all()
        if not teachers:
            return format_html('<span class="text-muted" style="font-size:12px;">未分配 (仅管理员)</span>')
        badges = [
            format_html('<span class="badge" style="background:#0ea5e9; color:#fff; font-size:11px; margin-right:4px;"><i class="fas fa-chalkboard-teacher"></i> {}</span>', t.username)
            for t in teachers
        ]
        return mark_safe("".join(badges))
    get_managed_by_display.short_description = "授权教研人员"

    def get_urls(self):
        urls = super().get_urls()
        from django.urls import path
        custom_urls = [
            path(
                "assignment-dashboard/",
                self.admin_site.admin_view(self.subject_assignment_view),
                name="curriculum_subject_assignment",
            ),
        ]
        return custom_urls + urls

    def subject_assignment_view(self, request):
        """教研组真题库科目授权可视化管理矩阵视图 (仅限超级管理员)"""
        from django.core.exceptions import PermissionDenied
        from django.shortcuts import redirect
        from django.contrib import messages
        from django.template.response import TemplateResponse
        from django.contrib.auth import get_user_model
        from django.db import models, transaction

        if is_single_user_mode():
            raise PermissionDenied("单用户模式下已禁用教研组多用户授权矩阵。")
        if not request.user.is_superuser:
            raise PermissionDenied("【权限拦截】只有系统超级管理员拥有配置教研人员学科授权的权限！")

        User = get_user_model()

        # 1. 查询所有教研人员（属于 学科教研组 或 is_staff=True 的非超管用户）
        teachers = (
            User.objects.filter(
                models.Q(groups__name="学科教研组") | models.Q(is_staff=True)
            )
            .exclude(is_superuser=True)
            .distinct()
            .order_by("id")
        )

        # 2. 查询所有学科
        subjects = Subject.objects.all().prefetch_related("managed_by", "chapters", "questions").order_by("order", "id")

        # 3. 处理 POST 矩阵一键更新
        if request.method == "POST":
            with transaction.atomic():
                for subj in subjects:
                    selected_teacher_ids = request.POST.getlist(f"subject_{subj.id}_teachers")
                    subj.managed_by.set(selected_teacher_ids)
            messages.success(request, "🎉 成功更新教研组真题库科目授权矩阵配置！MCP 智能体服务端权限守卫已实时同步生效。")
            return redirect("admin:curriculum_subject_assignment")

        # 4. 构建可视化矩阵行数据
        matrix_rows = []
        assigned_subjects_count = 0

        for subj in subjects:
            assigned_ids = set(subj.managed_by.values_list("id", flat=True))
            if assigned_ids:
                assigned_subjects_count += 1

            cols = []
            for t in teachers:
                cols.append({
                    "teacher": t,
                    "is_assigned": t.id in assigned_ids,
                })

            matrix_rows.append({
                "subject": subj,
                "question_count": subj.questions.count(),
                "chapter_count": subj.chapters.count(),
                "assigned_teachers_count": len(assigned_ids),
                "teacher_cols": cols,
            })

        subjects_count = len(subjects)
        teachers_count = len(teachers)
        unassigned_subjects_count = subjects_count - assigned_subjects_count

        context = {
            **self.admin_site.each_context(request),
            "title": "教研组真题库科目授权可视化管理矩阵",
            "subjects_count": subjects_count,
            "teachers_count": teachers_count,
            "assigned_subjects_count": assigned_subjects_count,
            "unassigned_subjects_count": unassigned_subjects_count,
            "teachers": teachers,
            "matrix_rows": matrix_rows,
        }
        return TemplateResponse(request, "admin/curriculum/subject_assignment.html", context)

    def get_chapter_count(self, obj):
        count = getattr(obj, "annotated_chapter_count", None)
        if count is None:
            count = obj.chapters.count()
        return format_html('<span class="badge tag-page">{} 个章节</span>', count)
    get_chapter_count.short_description = "关联章节数"

    def get_question_count(self, obj):
        count = getattr(obj, "annotated_question_count", None)
        if count is None:
            count = obj.questions.count()
        return format_html('<span class="badge tag-count">{} 道真题</span>', count)
    get_question_count.short_description = "题库题目数"


class SubChapterInline(admin.TabularInline):
    model = Chapter
    extra = 1
    fk_name = "parent"
    fields = ["name", "order"]
    verbose_name = "子小节"
    verbose_name_plural = "子小节列表"


@admin.register(Chapter)
class ChapterAdmin(PublicCurriculumAdminMixin, admin.ModelAdmin):
    list_per_page = 30
    list_select_related = ["subject", "parent"]
    list_display = ["id", "chapter_hierarchy_display", "subject", "parent", "order", "get_kp_count", "get_question_count", "created_at"]
    list_filter = ["subject"]
    list_editable = ["order"]
    search_fields = ["name"]
    autocomplete_fields = ["parent", "subject"]
    inlines = [SubChapterInline]
    ordering = ["order", "id"]

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("sub_chapters").annotate(
            annotated_kp_count=models.Count("knowledge_points", distinct=True),
            annotated_question_count=models.Count("questions", distinct=True),
        )

    fieldsets = (
        ("📘 章节层级与归属", {
            "fields": (
                ("subject", "parent"),
                ("name", "order"),
            )
        }),
    )

    def chapter_hierarchy_display(self, obj):
        if not obj.parent:
            return format_html('<strong style="color: #1a5276; font-size: 1.05em;">📘 {}</strong>', obj.name)
        return format_html('&nbsp;&nbsp;&nbsp;&nbsp;<span style="color: #95a5a6;">├──</span> <span style="color: #2c3e50; font-weight: 500;">{}</span>', obj.name)
    chapter_hierarchy_display.short_description = "章节体系 (树状层级)"

    def get_kp_count(self, obj):
        if not obj.parent:
            child_ids = [c.id for c in obj.sub_chapters.all()]
            total_kp = KnowledgePoint.objects.filter(models.Q(chapter_id=obj.id) | models.Q(chapter_id__in=child_ids)).count()
            if total_kp > 0:
                return format_html('<span class="badge tag-count" style="background:#16a085; color:#fff; font-weight:600;">全章 {} 个考点</span>', total_kp)
            return format_html('<span class="badge" style="background:#ecf0f1; color:#7f8c8d;">0 个考点</span>')
        else:
            count = getattr(obj, "annotated_kp_count", None)
            if count is None:
                count = obj.knowledge_points.count()
            if count > 0:
                return format_html('<span class="badge tag-count" style="background:#27ae60; color:#fff;">{} 个考点</span>', count)
            return format_html('<span class="badge" style="background:#ecf0f1; color:#7f8c8d;">0 个考点</span>')
    get_kp_count.short_description = "考点数"

    def get_question_count(self, obj):
        from apps.questions.models import ExamQuestion
        if not obj.parent:
            child_ids = [c.id for c in obj.sub_chapters.all()]
            total_count = ExamQuestion.objects.filter(is_active=True).filter(models.Q(chapter_id=obj.id) | models.Q(chapter_id__in=child_ids)).count()
            if total_count > 0:
                url = f"/admin/questions/examquestion/?chapter_cascade=top_{obj.id}"
                return format_html(
                    '<a href="{}" class="badge tag-count" style="background:#16a085; color:#fff; text-decoration:none; padding:3px 8px; border-radius:4px; font-weight:600;" title="点击查看本章全部小节的真题">'
                    '📘 全章共 {} 题 (查看)'
                    '</a>',
                    url,
                    total_count
                )
            return format_html('<span class="badge" style="background:#ecf0f1; color:#7f8c8d;">0 题</span>')
        else:
            count = getattr(obj, "annotated_question_count", None)
            if count is None:
                count = obj.questions.count()
            if count > 0:
                url = f"/admin/questions/examquestion/?chapter_cascade={obj.id}"
                return format_html(
                    '<a href="{}" class="badge tag-count" style="background:#2980b9; color:#fff; text-decoration:none; padding:3px 8px; border-radius:4px; font-weight:500;" title="点击查看本节真题">'
                    '{} 题 (查看)'
                    '</a>',
                    url,
                    count
                )
            return format_html('<span class="badge" style="background:#ecf0f1; color:#7f8c8d;">0 题</span>')
    get_question_count.short_description = "关联真题 (点击穿透)"


@admin.register(KnowledgePoint)
class KnowledgePointAdmin(PublicCurriculumAdminMixin, admin.ModelAdmin):
    list_select_related = ["chapter", "chapter__subject"]
    list_display = [
        "id",
        "name",
        "get_subject_badge",
        "chapter",
        "importance_badge",
        "frequency_display",
        "get_question_count",
    ]
    list_filter = ["chapter__subject", ChapterCascadeListFilter, "importance"]
    search_fields = ["name", "examiner_style", "core_formulas", "summary_notes", "chapter__name"]
    autocomplete_fields = ["chapter"]
    readonly_fields = ["frequency", "kp_formula_preview_card", "exam_stats_card"]
    actions = ["sync_selected_kp_frequencies"]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            annotated_question_count=models.Count("questions", distinct=True)
        )

    fieldsets = (
        ("🎯 考点基本信息与层级", {
            "fields": (
                "name",
                "chapter",
                ("importance", "frequency"),
                "exam_stats_card",
            )
        }),
        ("📘 核心考点精讲与公式提炼 (支持 Markdown / LaTeX)", {
            "fields": (
                "kp_formula_preview_card",
                "core_formulas",
                "summary_notes",
                "examiner_style",
            )
        }),
    )

    def kp_formula_preview_card(self, obj):
        if not obj or not obj.id:
            return format_html('<span class="text-muted" style="font-size:12px;">保存后生成核心考点公式排版全景卡片</span>')
        
        formulas_html = f'<div style="margin-bottom:10px;"><strong style="color:#0f172a;"><i class="fas fa-square-root-alt text-primary"></i> 核心公式速记:</strong><div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:10px 14px; margin-top:4px; white-space:pre-wrap; line-height:1.7;">{obj.core_formulas}</div></div>' if obj.core_formulas else ""
        notes_html = f'<div style="margin-bottom:10px;"><strong style="color:#0f172a;"><i class="fas fa-book-reader text-success"></i> 突破笔记与知识精讲:</strong><div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:10px 14px; margin-top:4px; white-space:pre-wrap; line-height:1.7;">{obj.summary_notes}</div></div>' if obj.summary_notes else ""
        style_html = f'<div><strong style="color:#0f172a;"><i class="fas fa-fire text-danger"></i> 命题风格与避坑指南:</strong><div style="background:#fef2f2; border:1px solid #fecaca; border-radius:6px; padding:10px 14px; margin-top:4px; white-space:pre-wrap; line-height:1.7; color:#991b1b;">{obj.examiner_style}</div></div>' if obj.examiner_style else ""

        if not (formulas_html or notes_html or style_html):
            return format_html('<span class="text-muted" style="font-size:12px;">暂无考点精讲内容，可在下方字段录入后自动实时排版</span>')

        return format_html(
            '<div class="tex2jax_process" style="background:#ffffff; border:1px solid #cbd5e1; border-left:4px solid #2563eb; border-radius:6px; padding:14px 18px; margin-bottom:12px; box-shadow:0 1px 3px rgba(0,0,0,0.04);">'
            '  <div style="font-size:0.95rem; font-weight:700; color:#1e293b; margin-bottom:10px; border-bottom:1px solid #e2e8f0; padding-bottom:6px;">'
            '    <i class="fas fa-lightbulb text-warning"></i> 考点突破与核心公式高清排版对照'
            '  </div>'
            '  {}{}{}'
            '</div>',
            mark_safe(formulas_html),
            mark_safe(notes_html),
            mark_safe(style_html)
        )
    kp_formula_preview_card.short_description = "考点与公式排版全景卡片"

    def get_subject_badge(self, obj):
        return format_html('<span class="badge tag-subject">{}</span>', obj.chapter.subject.name)
    get_subject_badge.short_description = "所属科目"

    def importance_badge(self, obj):
        stars = "★" * obj.importance
        empty = "☆" * (5 - obj.importance)
        return format_html('<span class="difficulty-stars">{}</span><span class="difficulty-stars-empty">{}</span>', stars, empty)
    importance_badge.short_description = "考点星级"

    def frequency_display(self, obj):
        return format_html('<span class="badge tag-freq" title="真题库反推同步">{} 次考查</span>', obj.frequency)
    frequency_display.short_description = "考频"

    def get_question_count(self, obj):
        count = getattr(obj, "annotated_question_count", None)
        if count is None:
            count = obj.questions.count()
        url = f"/admin/questions/examquestion/?knowledge_points__id__exact={obj.id}"
        return format_html('<a href="{}" style="text-decoration:none;"><span class="badge tag-count">{} 题</span></a>', url, count)
    get_question_count.short_description = "关联真题"

    def exam_stats_card(self, obj):
        if not obj or not obj.id:
            return format_html('<span class="text-muted" style="font-size:12px;">保存后由真题库自动反推考查统计画像</span>')
        stats = obj.get_exam_stats()
        freq = stats["frequency"]
        years = stats["years"]
        types = stats["question_types"]
        
        years_html = " ".join([
            f'<span class="badge" style="background:#e0e7ff; color:#3730a3; margin-right:4px;">{y}</span>'
            for y in years
        ]) if years else '<span class="text-muted">暂无年份记录</span>'

        type_names = {
            "CHOICE": "选择题",
            "SINGLE": "单选",
            "MULTIPLE": "多选",
            "FILL_BLANK": "填空题",
            "TRUE_FALSE_CORRECTION": "判断改错",
            "SHORT_ANSWER": "简答题",
            "CALCULATION": "计算题",
            "PROOF": "证明题",
            "COMPREHENSIVE": "综合大题",
        }
        types_html = " ".join([
            f'<span class="badge" style="background:#f1f5f9; color:#475569; margin-right:6px;">{type_names.get(t, t)}: {c}道</span>'
            for t, c in types.items()
        ]) if types else '<span class="text-muted">暂无</span>'

        url = f"/admin/questions/examquestion/?knowledge_points__id__exact={obj.id}"
        return format_html(
            '<div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:12px 16px;">'
            '  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">'
            '    <span style="font-weight:700; color:#1e293b;"><i class="fas fa-chart-line text-info"></i> 真题动态反推画像 (Single Source of Truth)</span>'
            '    <a href="{}" class="button" style="padding:3px 10px; font-size:12px; background:#2563eb; color:#fff; border-radius:4px; text-decoration:none;" target="_blank"><i class="fas fa-external-link-alt"></i> 穿透查看真题 ({})</a>'
            '  </div>'
            '  <div style="font-size:13px; line-height:1.8; color:#334155;">'
            '    <div><strong>考查频次：</strong><span class="badge tag-freq" style="font-size:13px;">{} 次独立真题考查</span> (最近考查: <strong>{}</strong>)</div>'
            '    <div style="margin-top:4px;"><strong>历年考查年份：</strong>{}</div>'
            '    <div style="margin-top:4px;"><strong>考查题型分布：</strong>{}</div>'
            '  </div>'
            '</div>',
            url,
            freq,
            freq,
            stats["recent_year"] or "未考查",
            mark_safe(years_html),
            mark_safe(types_html),
        )
    exam_stats_card.short_description = "真题反推统计画像"

    @admin.action(description="🔄 从底层真题重新推算考频 (反推同步)")
    def sync_selected_kp_frequencies(self, request, queryset):
        count = 0
        for kp in queryset:
            kp.sync_frequency_from_exams(save=True)
            count += 1
        self.message_user(request, f"已成功从真题库重新推算并同步了 {count} 个考点的真题考查频次！")


@admin.register(MindMap)
class MindMapAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    allow_public_null = True
    list_display = ["id", "title", "subject", "get_node_count_badge", "is_default", "created_at", "updated_at"]
    list_filter = ["subject", "is_default"]
    search_fields = ["title", "description"]
    autocomplete_fields = ["subject"]

    fieldsets = (
        ("🗺️ 思维导图概况与归属", {
            "fields": (
                ("user", "title"),
                ("subject", "is_default"),
                "description",
            )
        }),
        ("🌳 结构与拓扑数据 (JSON)", {
            "classes": ("collapse",),
            "fields": ("structure_data",),
        }),
    )

    def get_node_count_badge(self, obj):
        data = obj.structure_data or {}
        children = data.get("children", [])
        return format_html('<span class="badge tag-count">{} 个主分支</span>', len(children))
    get_node_count_badge.short_description = "分支规模"


@admin.register(SubjectQuestionType)
class SubjectQuestionTypeAdmin(PublicCurriculumAdminMixin, admin.ModelAdmin):
    list_display = ["id", "subject", "order", "code", "name", "score_default", "is_active", "get_question_count", "updated_at"]
    list_editable = ["order", "is_active"]
    list_filter = ["subject", "is_active"]
    search_fields = ["code", "name", "subject__name"]
    autocomplete_fields = ["subject"]
    ordering = ["subject", "order", "id"]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("subject")

    def get_question_count(self, obj):
        from apps.questions.models import ExamQuestion
        cnt = ExamQuestion.objects.filter(subject=obj.subject, question_type=obj.code, is_active=True).count()
        return format_html('<b style="color:#0284c7;">{}</b> <span style="font-size:11px; color:#64748b;">题</span>', cnt)
    get_question_count.short_description = "关联题目数"



