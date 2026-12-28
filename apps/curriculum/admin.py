# -*- coding: utf-8 -*-
"""
课程体系管理后台定制 (Subject, Chapter, KnowledgePoint)
"""
from django.contrib import admin
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.db import models

from apps.common.admin_utils import TenantIsolationAdminMixin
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
class SubjectAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    user_field_name = "owner"
    list_display = ["id", "name", "code", "order", "get_chapter_count", "get_question_count", "created_at"]
    list_editable = ["order"]
    search_fields = ["name", "code"]
    autocomplete_fields = ["owner"]
    inlines = [SubjectQuestionTypeInline]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("owner").annotate(
            annotated_chapter_count=models.Count("chapters", distinct=True),
            annotated_question_count=models.Count("questions", distinct=True),
        )

    fieldsets = (
        ("📚 科目基本信息", {
            "fields": (
                "owner",
                "name",
                ("code", "order"),
            )
        }),
        ("📝 附加说明", {
            "classes": ("collapse",),
            "fields": ("description",),
        }),
    )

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
class ChapterAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    owner_lookup = "subject__owner"
    list_per_page = 30
    list_select_related = ["subject", "subject__owner", "parent"]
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
class KnowledgePointAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    owner_lookup = "chapter__subject__owner"
    list_select_related = ["chapter", "chapter__subject", "chapter__subject__owner"]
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
    allow_public_null = False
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
class SubjectQuestionTypeAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    owner_lookup = "subject__owner"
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



