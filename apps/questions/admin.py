# -*- coding: utf-8 -*-
"""
真题与经典考题管理后台定制 (ExamQuestion)
"""
from django.contrib import admin
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.db import models

from apps.common.admin_utils import (
    TenantIsolationAdminMixin,
    safe_math_preview_html,
)
from apps.curriculum.filters import ChapterCascadeListFilter
from .models import ExamPaper, ExamPaperCategory, ExamQuestion


class TruncationTypeListFilter(admin.SimpleListFilter):
    """版面截断状态过滤器"""
    title = "截断标注状态"
    parameter_name = "truncation_type"

    def lookups(self, request, model_admin):
        return [
            ("NONE", "🟢 正常完整 (无截断)"),
            ("BOTTOM", "✂️ 底部截断 (待续下一页)"),
            ("TOP", "📎 顶部截断 (续自上一页)"),
            ("BOTH", "⚡ 上下均截断"),
            ("ANY_TRUNCATED", "⚠️ 存在任何截断 (待补全/缝合)"),
        ]

    def queryset(self, request, queryset):
        val = self.value()
        if val == "ANY_TRUNCATED":
            return queryset.exclude(truncation_type="NONE")
        elif val:
            return queryset.filter(truncation_type=val)
        return queryset


@admin.register(ExamQuestion)
class ExamQuestionAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    user_field_name = "owner"
    allow_public_null = False

    list_select_related = ["owner", "subject", "chapter", "chapter__parent", "created_by", "paper", "paper__category"]

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("subject__question_types")

    list_display = [
        "id",
        "is_active",
        "raw_image_thumb",
        "exam_meta",
        "subject_chapter",
        "question_type_badge",
        "content_preview_styled",
        "score_display",
        "difficulty_stars",
        "truncation_badge",
    ]
    list_filter = [
        "subject",
        "is_active",
        ChapterCascadeListFilter,
        "year",
        "paper__category",
        "question_type",
        TruncationTypeListFilter,
        "difficulty",
    ]
    search_fields = [
        "content",
        "answer",
        "analysis",
        "trap_analysis",
        "source",
        "source_file",
        "paper__sequence",
        "paper__category__name",
        "question_number",
        "chapter__name",
        "chapter_name",
    ]
    autocomplete_fields = ["chapter", "subject", "created_by", "paper"]
    filter_horizontal = ["knowledge_points"]
    readonly_fields = [
        "full_content_preview_card",
        "solution_preview_card",
        "raw_image_preview_card",
        "image_preview_card",
        "answer_image_preview_card",
        "mistake_records_link",
    ]
    inlines = []
    list_per_page = 20

    fieldsets = (
        ("📌 基本考情与题目归类", {
            "fields": (
                ("created_by", "subject", "chapter"),
                ("year", "paper", "score", "difficulty"),
                ("question_type", "question_number", "page"),
                ("source", "source_file"),
            )
        }),
        ("✂️ 版面截断标注 (AI/人工)", {
            "fields": ("truncation_type",),
        }),
        ("🖼️ 原题扫描件切片 (高清对照)", {
            "fields": (
                "raw_image_preview_card",
                ("raw_image", "crop_coords"),
            )
        }),
        ("📝 结构化题干与选项内容", {
            "fields": (
                "full_content_preview_card",
                "content",
                "options",
                "sub_questions",
                "image_preview_card",
                "image",
            )
        }),
        ("💡 参考答案与深度解析 (含避坑警示)", {
            "fields": (
                "solution_preview_card",
                "answer",
                "answer_image_preview_card",
                "answer_image",
                "analysis",
                "trap_analysis",
            )
        }),
        ("🎯 关联核心考点", {
            "fields": ("knowledge_points",)
        }),
        ("📝 错题复盘与学员做错记录", {
            "classes": ("collapse",),
            "fields": ("mistake_records_link",),
        }),
    )

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == "knowledge_points":
            from apps.curriculum.models import KnowledgePoint
            kwargs["queryset"] = KnowledgePoint.objects.select_related("chapter__subject")
        return super().formfield_for_manytomany(db_field, request, **kwargs)

    # 列表项方法
    def raw_image_thumb(self, obj):
        if obj.raw_image:
            return format_html(
                '<a href="{}" target="_blank">'
                '<img src="{}" class="table-img-thumb" title="点击查看原图 (悬停可局部放大)" />'
                '</a>',
                obj.raw_image.url,
                obj.raw_image.url,
            )
        return format_html('<span class="text-muted" style="font-size: 11px;">无切图</span>')
    raw_image_thumb.short_description = "切片原图"

    def exam_meta(self, obj):
        year_tag = (
            f'<span class="badge tag-year">{obj.year}年</span>'
            if obj.year
            else '<span class="badge tag-page">未标年份</span>'
        )
        if obj.paper_id:
            year_tag += f' <span class="badge tag-page">{obj.paper.category.name} {obj.paper.sequence}</span>'
        page_str = f' <span class="badge tag-page">P.{obj.page}</span>' if obj.page else ''
        q_num = f'<div class="tag-qnum" style="margin-top:3px;">{obj.question_number or ("#"+str(obj.id))}</div>'
        return format_html(f'{year_tag}{page_str}{q_num}')
    exam_meta.short_description = "年份/题号"

    def subject_chapter(self, obj):
        sub = f'<span class="badge tag-subject">{obj.subject.name}</span>' if obj.subject else '-'
        if obj.chapter:
            p_prefix = f"<span style='color:#7f8c8d; font-size:0.85em;'>[{obj.chapter.parent.name}]</span><br>" if obj.chapter.parent else ""
            chap = f'<div class="sub-chapter-text" style="margin-top: 3px; font-weight:500; color:#2c3e50;">{p_prefix}{obj.chapter.name}</div>'
        elif obj.chapter_name:
            chap = f'<div class="sub-chapter-text" style="margin-top: 3px;">{obj.chapter_name}</div>'
        else:
            chap = ''
        return format_html(f'{sub}{chap}')
    subject_chapter.short_description = "所属科目/章节"

    def question_type_badge(self, obj):
        badge_configs = {
            "CHOICE": ("badge-choice", "background-color:#fef3c7 !important; color:#92400e !important; border:1px solid #fde68a !important;"),
            "SINGLE": ("badge-choice", "background-color:#fef3c7 !important; color:#92400e !important; border:1px solid #fde68a !important;"),
            "MULTIPLE": ("badge-choice", "background-color:#fef3c7 !important; color:#92400e !important; border:1px solid #fde68a !important;"),
            "FILL_BLANK": ("badge-fill", "background-color:#fae8ff !important; color:#86198f !important; border:1px solid #f5d0fe !important;"),
            "TRUE_FALSE_CORRECTION": ("badge-judge", "background-color:#dcfce7 !important; color:#15803d !important; border:1px solid #86efac !important;"),
            "CALCULATION": ("badge-calc", "background-color:#dbeafe !important; color:#1e40af !important; border:1px solid #93c5fd !important;"),
            "PROOF": ("badge-proof", "background-color:#f0fdf4 !important; color:#166534 !important; border:1px solid #bbf7d0 !important;"),
            "SHORT_ANSWER": ("badge-short", "background-color:#f1f5f9 !important; color:#1e293b !important; border:1px solid #cbd5e1 !important;"),
            "COMPREHENSIVE": ("badge-calc", "background-color:#dbeafe !important; color:#1e40af !important; border:1px solid #93c5fd !important;"),
        }
        cls_name, inline_style = badge_configs.get(
            obj.question_type,
            ("badge-short", "background-color:#f1f5f9 !important; color:#1e293b !important; border:1px solid #cbd5e1 !important;")
        )
        display_name = obj.get_question_type_display()
        if " (" in display_name:
            main_title, sub_desc = display_name.split(" (", 1)
            sub_desc = sub_desc.rstrip(")")
            label_html = f'{main_title} <span style="font-size:10.5px; opacity:0.85; font-weight:500;">({sub_desc})</span>'
        else:
            label_html = display_name

        return format_html(
            '<span class="badge {}" style="{} font-weight:700; padding:4px 8px; font-size:12px; display:inline-flex; align-items:center; gap:4px; vertical-align:middle;">{}</span>',
            cls_name,
            inline_style,
            mark_safe(label_html),
        )
    question_type_badge.short_description = "题型"

    def content_preview_styled(self, obj):
        return safe_math_preview_html(obj.content, max_chars=85)
    content_preview_styled.short_description = "题干预览 (LaTeX 排版)"

    def score_display(self, obj):
        return format_html('<b style="color:#0f172a; font-size:1.05rem;">{}</b> <span style="font-size:11px; color:#475569;">分</span>', obj.score)
    score_display.short_description = "分值"

    def difficulty_stars(self, obj):
        filled = "★" * obj.difficulty
        empty = "☆" * (5 - obj.difficulty)
        return format_html('<span class="difficulty-stars">{}</span><span class="difficulty-stars-empty">{}</span>', filled, empty)
    difficulty_stars.short_description = "难度"

    def truncation_badge(self, obj):
        if obj.truncation_type == "BOTTOM":
            return format_html('<span class="badge" style="background:#f59e0b; color:#fff; font-weight:600; padding:4px 8px; border-radius:4px;">✂️ 底部截断</span>')
        elif obj.truncation_type == "TOP":
            return format_html('<span class="badge" style="background:#3b82f6; color:#fff; font-weight:600; padding:4px 8px; border-radius:4px;">📎 顶部截断</span>')
        elif obj.truncation_type == "BOTH":
            return format_html('<span class="badge" style="background:#ef4444; color:#fff; font-weight:600; padding:4px 8px; border-radius:4px;">⚡ 上下均截断</span>')
        return format_html('<span class="text-muted" style="font-size: 12px;">-</span>')
    truncation_badge.short_description = "截断标注"

    def mistake_records_link(self, obj):
        if not obj or not obj.id:
            return format_html('<span class="text-muted" style="font-size:12px;">保存题目后可查看学员错题关联</span>')
        url = f"/admin/mistakes/mistakerecord/?question__id__exact={obj.id}"
        return format_html(
            '<div style="padding:10px 14px; background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px;">'
            '  <i class="fas fa-user-edit text-warning"></i> '
            '  <a href="{}" target="_blank" class="btn btn-xs btn-outline-primary ml-2 font-weight-bold">'
            '    <i class="fas fa-external-link-alt"></i> 前往错题复盘模块 (查看做错本题的学员记录与笔记)'
            '  </a>'
            '  <span class="text-muted ml-3" style="font-size:12px;">仅展示当前账号关联的个人错题复盘记录。</span>'
            '</div>',
            url
        )
    mistake_records_link.short_description = "错题复盘穿透"

    def full_content_preview_card(self, obj):
        if not obj or not obj.id:
            return format_html('<span class="text-muted" style="font-size:12px;">保存题目后生成全题排版仿真卡片</span>')
        
        full_content = obj.content or ""
        full_opts = obj.options or {}
        
        opts_html = ""
        if isinstance(full_opts, dict) and full_opts:
            items_html = "".join([
                f'<div class="option-preview-item">'
                f'  <span class="option-key-badge">{k}</span>'
                f'  <div class="option-val-text">{v}</div>'
                f'</div>'
                for k, v in sorted(full_opts.items())
            ])
            opts_html = f'<div class="options-preview-grid">{items_html}</div>'
        
        subs_html = ""
        if obj.sub_questions:
            if isinstance(obj.sub_questions, list):
                s_items = "".join([
                    f'<div class="sub-question-item"><b style="color:#0f172a;">({idx+1})</b> {sq.get("content", sq) if isinstance(sq, dict) else sq}</div>'
                    for idx, sq in enumerate(obj.sub_questions)
                ])
                subs_html = f'<div class="sub-questions-list">{s_items}</div>'
            elif isinstance(obj.sub_questions, dict):
                s_items = "".join([
                    f'<div class="sub-question-item"><b style="color:#0f172a;">{k}.</b> {v}</div>'
                    for k, v in obj.sub_questions.items()
                ])
                subs_html = f'<div class="sub-questions-list">{s_items}</div>'

        cont_badge = ""
        if obj.has_continuations:
            count = len(obj.continuation_parts.all())
            cont_badge = f'<span class="badge badge-warning ml-2" style="background:#f59e0b; color:#fff;"><i class="fas fa-link"></i> 已自动拼接 {count} 个跨页接续片段</span>'

        return format_html(
            '<div class="exam-full-preview-card tex2jax_process">'
            '  <div class="exam-full-preview-header">'
            '    <div class="exam-full-preview-title">'
            '      <i class="fas fa-file-invoice text-primary"></i> 【考卷仿真全题排版】{}'
            '    </div>'
            '    <div>'
            '      <span class="badge tag-year">{}年</span>'
            '      <span class="badge tag-page">题号: {}</span>'
            '      <span class="badge tag-count">{} 分</span>'
            '    </div>'
            '  </div>'
            '  <div class="exam-content-body">{}</div>'
            '  {}{}'
            '</div>',
            mark_safe(cont_badge),
            obj.year or "-",
            obj.question_number or f"#{obj.id}",
            obj.score or "-",
            mark_safe(full_content.replace('\n', '<br>')),
            mark_safe(opts_html),
            mark_safe(subs_html)
        )
    full_content_preview_card.short_description = "考卷级题干与选项排版仿真卡片"

    def solution_preview_card(self, obj):
        if not obj or not obj.id:
            return format_html('<span class="text-muted" style="font-size:12px;">保存题目后生成标准答案与深度解析排版全景卡片</span>')
        
        parts = []
        if obj.answer:
            parts.append(
                f'<div class="solution-answer-block">'
                f'  <strong><i class="fas fa-check-circle"></i> 参考答案:</strong> '
                f'  <span style="font-size:1.05rem; font-weight:700; margin-left:6px;">{obj.answer}</span>'
                f'</div>'
            )
        if obj.analysis:
            parts.append(
                f'<div class="solution-analysis-block">'
                f'  <div style="font-weight:700; color:#0f172a; margin-bottom:6px;"><i class="fas fa-brain text-primary"></i> 深度解析与推导演算:</div>'
                f'  <div style="white-space:pre-wrap; line-height:1.75;">{obj.analysis}</div>'
                f'</div>'
            )
        if obj.trap_analysis:
            parts.append(
                f'<div class="solution-trap-block">'
                f'  <div style="font-weight:700; margin-bottom:6px;"><i class="fas fa-exclamation-triangle"></i> 易错陷阱与命题警示:</div>'
                f'  <div style="white-space:pre-wrap; line-height:1.7;">{obj.trap_analysis}</div>'
                f'</div>'
            )
        
        if not parts:
            return format_html('<span class="text-muted" style="font-size:12px;">暂无答案与解析内容，在下方字段录入后自动实时排版</span>')
        
        return format_html(
            '<div class="solution-full-card tex2jax_process">'
            '  <div style="font-weight:700; font-size:0.95rem; color:#065f46; margin-bottom:10px; border-bottom:1px solid #d1fae5; padding-bottom:6px;">'
            '    <i class="fas fa-award"></i> 标准答案与深度解析考点排版'
            '  </div>'
            '  {}'
            '</div>',
            mark_safe("".join(parts))
        )
    solution_preview_card.short_description = "答案与解析全景排版卡片"

    # 编辑详情页的大图预览
    def raw_image_preview_card(self, obj):
        if obj and obj.raw_image:
            return format_html(
                '<div class="scan-preview-wrapper">'
                '  <div class="mb-2">'
                '    <span class="badge tag-year"><i class="fas fa-image"></i> 原始真题扫描切片</span>'
                '    <a href="{}" target="_blank" class="btn btn-sm btn-outline-info ml-2" style="font-weight:600;">'
                '      <i class="fas fa-external-link-alt"></i> 新窗口查看高清大图'
                '    </a>'
                '  </div>'
                '  <img src="{}" class="scan-preview-img" alt="扫描切片原图" />'
                '</div>',
                obj.raw_image.url,
                obj.raw_image.url,
            )
        return format_html('<span class="text-muted">暂无扫描切片</span>')
    raw_image_preview_card.short_description = "原图即时对照"

    def image_preview_card(self, obj):
        if obj and obj.image:
            return format_html(
                '<div class="scan-preview-wrapper">'
                '  <div class="mb-2">'
                '    <span class="badge tag-page"><i class="fas fa-project-diagram"></i> 题干独立示意图 / 工艺流程图</span>'
                '    <a href="{}" target="_blank" class="btn btn-sm btn-outline-secondary ml-2" style="font-weight:600;">'
                '      <i class="fas fa-external-link-alt"></i> 查看配图'
                '    </a>'
                '  </div>'
                '  <img src="{}" class="scan-preview-img" style="max-height: 240px;" alt="示意图" />'
                '</div>',
                obj.image.url,
                obj.image.url,
            )
        return format_html('<span class="text-muted">无独立配图</span>')
    image_preview_card.short_description = "题干配图预览"

    def answer_image_preview_card(self, obj):
        if obj and obj.answer_image:
            return format_html(
                '<div class="scan-preview-wrapper">'
                '  <div class="mb-2">'
                '    <span class="badge badge-proof"><i class="fas fa-pen-nib"></i> 答案手写演算 / 解析配图</span>'
                '    <a href="{}" target="_blank" class="btn btn-sm btn-outline-success ml-2" style="font-weight:600;">'
                '      <i class="fas fa-external-link-alt"></i> 查看解析图'
                '    </a>'
                '  </div>'
                '  <img src="{}" class="scan-preview-img" style="max-height: 260px;" alt="答案配图" />'
                '</div>',
                obj.answer_image.url,
                obj.answer_image.url,
            )
        return format_html('<span class="text-muted">无答案配图</span>')
    answer_image_preview_card.short_description = "答案配图预览"


@admin.register(ExamPaperCategory)
class ExamPaperCategoryAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    """科目下的试卷类别。练习册名挂在这里。"""
    user_field_name = "owner"
    list_select_related = ["owner", "subject"]

    list_display = ["id", "subject", "name", "is_hidden_in_workspace", "updated_at"]
    list_filter = ["subject", "is_hidden_in_workspace"]
    search_fields = ["name", "subject__name"]
    autocomplete_fields = ["subject", "owner"]


@admin.register(ExamPaper)
class ExamPaperAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    """一张卷。政治真题的卷次是年份，肖8的卷次是套次。"""
    user_field_name = "owner"
    list_select_related = ["owner", "category", "category__subject"]

    list_display = ["id", "category", "sequence", "updated_at"]
    list_filter = ["category__subject", "category"]
    search_fields = ["sequence", "category__name", "category__subject__name"]
    autocomplete_fields = ["category", "owner"]
