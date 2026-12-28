# -*- coding: utf-8 -*-
"""
学科笔记管理后台定制 (SubjectNote / SubjectSpark)
"""
from django.contrib import admin
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from apps.common.admin_utils import TenantIsolationAdminMixin
from .models import SubjectSpark


@admin.register(SubjectSpark)
class SubjectSparkAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    list_select_related = ["user", "subject", "chapter"]
    list_display = [
        "id",
        "note_type_badge",
        "title",
        "subject_badge",
        "mistakes_count_badge",
        "image_thumb",
        "updated_at",
    ]
    list_filter = [
        "note_type",
        "subject",
        "updated_at",
        "created_at",
    ]
    search_fields = [
        "title",
        "content",
        "subject__name",
        "chapter__name",
    ]
    filter_horizontal = [
        "related_mistakes",
        "knowledge_points",
        "related_questions",
        "related_cartridge_questions",
    ]
    autocomplete_fields = ["subject", "chapter"]
    readonly_fields = ["image_preview_card", "spark_content_preview_card"]
    list_per_page = 20

    fieldsets = (
        ("📝 笔记概况与学科归属", {
            "fields": (
                ("user", "subject", "chapter"),
                "title",
                "note_type",
                "related_mistakes",
                "knowledge_points",
                "related_questions",
                "related_cartridge_questions",
            )
        }),
        ("📖 笔记核心正文与配图 (支持 Markdown / LaTeX)", {
            "fields": (
                "spark_content_preview_card",
                "content",
                "image_preview_card",
                "image",
            )
        }),
        ("⚙️ 历史分类兼容参数 (默认折叠)", {
            "classes": ("collapse",),
            "fields": (
                ("spark_type", "spark_rating", "status"),
            )
        }),
    )

    def note_type_badge(self, obj):
        if obj.note_type == "TIP":
            return format_html('<span class="badge" style="background:#fef3c7; color:#92400e; border:1px solid #fde68a; font-weight:600;">💡 快速小贴士</span>')
        return format_html('<span class="badge" style="background:#e0f2fe; color:#0369a1; border:1px solid #bae6fd; font-weight:600;">📄 专题文章</span>')
    note_type_badge.short_description = "形式"
    note_type_badge.admin_order_field = "note_type"

    def subject_badge(self, obj):
        if not obj.subject:
            return "-"
        if obj.chapter:
            return format_html(
                '<span class="badge tag-subject">{}</span> <span class="sub-chapter-text" style="font-size:11px;">({})</span>',
                obj.subject.name,
                obj.chapter.name,
            )
        return format_html('<span class="badge tag-subject">{}</span>', obj.subject.name)
    subject_badge.short_description = "所属学科"

    def mistakes_count_badge(self, obj):
        kp_count = obj.knowledge_points.count()
        m_count = obj.related_mistakes.count()
        q_count = obj.related_questions.count() + obj.related_cartridge_questions.count()
        if kp_count or m_count or q_count:
            return format_html(
                '<span class="badge" style="background:#ecfdf5; color:#047857; border:1px solid #a7f3d0; font-weight:600;">'
                '考点 {} · 错题 {} · 题目 {}</span>',
                kp_count,
                m_count,
                q_count,
            )
        return format_html('<span class="text-muted" style="font-size:11px;">未关联</span>')
    mistakes_count_badge.short_description = "关联内容"

    def spark_content_preview_card(self, obj):
        if not obj or not obj.id or not obj.content:
            return format_html('<span class="text-muted" style="font-size:12px;">在下方录入笔记后保存可生成排版卡片</span>')
        type_title = "💡 核心防错小贴士 / 心法便签:" if obj.note_type == "TIP" else "📄 专题文章与推导排版:"
        border_color = "#f59e0b" if obj.note_type == "TIP" else "#3b82f6"
        header_color = "#b45309" if obj.note_type == "TIP" else "#1d4ed8"

        return format_html(
            '<div class="tex2jax_process" style="background:#ffffff; border:1px solid #cbd5e1; border-left:4px solid {}; border-radius:6px; padding:12px 16px; margin-bottom:10px; line-height:1.75;">'
            '  <div style="font-weight:700; color:{}; margin-bottom:6px;">{}</div>'
            '  <div style="white-space:pre-wrap;">{}</div>'
            '</div>',
            border_color,
            header_color,
            type_title,
            mark_safe(obj.content.replace('\n', '<br>'))
        )
    spark_content_preview_card.short_description = "笔记内容即时排版"

    def image_thumb(self, obj):
        if obj.image:
            return format_html(
                '<a href="{}" target="_blank">'
                '<img src="{}" class="table-img-thumb" title="点击查看笔记配图原图" />'
                '</a>',
                obj.image.url,
                obj.image.url,
            )
        return format_html('<span class="text-muted" style="font-size: 11px;">无配图</span>')
    image_thumb.short_description = "草图/配图"

    def image_preview_card(self, obj):
        if obj and obj.image:
            return format_html(
                '<div class="scan-preview-wrapper">'
                '  <div class="mb-2">'
                '    <span class="badge tag-year"><i class="fas fa-image"></i> 笔记手绘草图 / 配图</span>'
                '    <a href="{}" target="_blank" class="btn btn-sm btn-outline-info ml-2" style="font-weight:600;">'
                '      <i class="fas fa-external-link-alt"></i> 新窗口查看高清大图'
                '    </a>'
                '  </div>'
                '  <img src="{}" class="scan-preview-img" alt="笔记配图" />'
                '</div>',
                obj.image.url,
                obj.image.url,
            )
        return format_html('<span class="text-muted">暂无手绘草图/配图</span>')
    image_preview_card.short_description = "草图即时预览"
