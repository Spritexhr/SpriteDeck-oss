# -*- coding: utf-8 -*-
"""
错题复盘管理后台定制 (MistakeRecord)
"""
from django.contrib import admin
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.db import models

from apps.common.admin_utils import safe_math_preview_html, TenantIsolationAdminMixin
from apps.common.services.single_user_service import is_single_user_mode
from .models import MistakeRecord, MistakeSource


@admin.register(MistakeSource)
class MistakeSourceAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    list_select_related = ["subject", "user"]

    def get_list_display(self, request):
        displays = list(super().get_list_display(request))
        if is_single_user_mode():
            displays = [d for d in displays if d != "user_badge"]
        return displays

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            annotated_mistake_count=models.Count("mistakes", distinct=True)
        )

    list_display = [
        "id",
        "badge_preview",
        "name",
        "user_badge",
        "subject",
        "mistake_count_display",
        "order",
        "is_active",
        "created_at",
    ]
    list_filter = ["is_active", "subject", "created_at"]
    search_fields = ["name", "code", "description"]
    list_editable = ["order", "is_active"]
    autocomplete_fields = ["subject"]
    readonly_fields = ["badge_preview_card"]
    actions = ["action_activate", "action_deactivate"]

    fieldsets = (
        ("📌 错题来源/题本核心属性 (账户私有)", {
            "fields": (
                ("name", "code"),
                ("user", "subject"),
                ("icon", "badge_color"),
                "badge_preview_card",
            )
        }),
        ("📝 来源简介与备考规划", {
            "fields": (
                "description",
            )
        }),
        ("⚙️ 权重与状态", {
            "fields": (
                ("order", "is_active"),
            )
        }),
    )

    def badge_preview(self, obj):
        bg = obj.badge_color or "#f59e0b"
        icon_str = f"{obj.icon} " if obj.icon else ""
        return format_html(
            '<span class="badge" style="background:{}; color:#fff; font-weight:700; padding:4px 8px; border-radius:4px; font-size:12px;">'
            '{}{}</span>',
            bg,
            icon_str,
            obj.name,
        )
    badge_preview.short_description = "样式效果"

    def user_badge(self, obj):
        username = obj.user.username if obj.user else "系统"
        return format_html(
            '<span class="badge" style="background:#0284c7; color:#fff; font-weight:700; padding:3px 7px; border-radius:4px; font-size:11px;">'
            '<i class="fas fa-user"></i> {}'
            '</span>',
            username
        )
    user_badge.short_description = "所属用户"

    def mistake_count_display(self, obj):
        count = getattr(obj, "annotated_mistake_count", None)
        if count is None:
            count = obj.mistakes.count()
        if count == 0:
            return format_html('<span class="text-muted" style="font-size:12px;">0 道错题 (空)</span>')
        url = f"/admin/mistakes/mistakerecord/?source__id__exact={obj.id}"
        return format_html(
            '<a href="{}" class="btn btn-xs btn-outline-primary" style="font-weight:700; border-radius:4px;" title="点击直达筛选该题本名下错题">'
            '<i class="fas fa-list-ul"></i> {} 道错题'
            '</a>',
            url,
            count
        )
    mistake_count_display.short_description = "收录错题"

    def badge_preview_card(self, obj):
        if not obj or not obj.name:
            return format_html('<span class="text-muted">（保存后可实时预览前台渲染徽章与收录题目统计）</span>')
        bg = obj.badge_color or "#f59e0b"
        icon_str = f"{obj.icon} " if obj.icon else ""
        count = obj.mistakes.count() if obj.pk else 0
        return format_html(
            '<div style="padding:10px 14px; background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; display:inline-block;">'
            '  <span class="badge" style="background:{}; color:#fff; font-weight:700; padding:6px 12px; border-radius:6px; font-size:14px;">'
            '    {}{}</span>'
            '  <span style="margin-left:12px; color:#64748b; font-size:13px;">（当前题本已累计收录 <b>{}</b> 道错题）</span>'
            '</div>',
            bg,
            icon_str,
            obj.name,
            count,
        )
    badge_preview_card.short_description = "前台渲染效果预览"

    def delete_model(self, request, obj):
        count = obj.mistakes.count()
        if count > 0:
            from django.contrib import messages
            messages.error(
                request,
                f"❌ 无法删除错题本【{obj.name}】：该题本下当前仍含有 {count} 道错题！必须先清空或转移所有错题后方可删除。",
            )
            return
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        blocked = []
        for obj in queryset:
            count = obj.mistakes.count()
            if count > 0:
                blocked.append(f"【{obj.name}】({count}题)")
        if blocked:
            from django.contrib import messages
            messages.error(
                request,
                f"❌ 批量删除被系统拦截！以下错题本下仍有错题尚未清空：{', '.join(blocked)}。请先移除或转移错题后再试！",
            )
            return
        super().delete_queryset(request, queryset)

    def save_model(self, request, obj, form, change):
        if not obj.user_id:
            obj.user = request.user
        super().save_model(request, obj, form, change)

    @admin.action(description="批量启用选中的错题来源")
    def action_activate(self, request, queryset):
        queryset.update(is_active=True)
        self.message_user(request, "已成功启用选中的错题来源！")

    @admin.action(description="批量停用选中的错题来源")
    def action_deactivate(self, request, queryset):
        queryset.update(is_active=False)
        self.message_user(request, "已成功停用选中的错题来源！")


@admin.register(MistakeRecord)
class MistakeRecordAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    list_per_page = 25
    list_select_related = [
        "source",
        "source__user",
        "source__subject",
        "subject",
        "user",
        "question",
        "question__subject",
    ]

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == "knowledge_points":
            from apps.curriculum.models import KnowledgePoint
            kwargs["queryset"] = KnowledgePoint.objects.select_related("chapter__subject")
        return super().formfield_for_manytomany(db_field, request, **kwargs)

    def get_list_display(self, request):
        displays = list(super().get_list_display(request))
        if is_single_user_mode():
            displays = [d for d in displays if d != "user_badge"]
        return displays

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("knowledge_points")

    list_display = [
        "id",
        "week_badge",
        "source_category_badge",
        "question_preview",
        "error_reason_badge",
        "mastery_badge",
        "review_progress",
        "next_review_at",
        "is_starred_badge",
        "is_resolved_badge",
    ]
    list_filter = [
        "week_number",
        "source",
        "source_category",
        "subject",
        "is_resolved",
        "is_starred",
        "mastery_level",
        "error_reason_type",
        "created_at",
    ]
    search_fields = [
        "source__name",
        "source_category",
        "custom_content",
        "my_mistake_detail",
        "takeaway_notes",
        "question__content",
    ]
    filter_horizontal = ["knowledge_points"]
    autocomplete_fields = ["question", "subject", "source"]
    readonly_fields = ["custom_image_preview_card", "question_reference_card"]
    actions = ["action_mark_reviewed_mastered", "action_toggle_star", "action_toggle_resolve"]

    fieldsets = (
        ("📂 错题来源与分类", {
            "fields": (
                ("user", "subject"),
                ("source", "source_category"),
                "question",
                "question_reference_card",
                "custom_content",
                "custom_image_preview_card",
                "custom_image",
                "custom_answer",
            )
        }),
        ("🧠 错因深度复盘与考点", {
            "fields": (
                "knowledge_points",
                "error_reason_type",
                "my_mistake_detail",
                "takeaway_notes",
            )
        }),
        ("📈 周度复盘进度与掌握度", {
            "fields": (
                ("mastery_level", "error_count", "review_count"),
                ("last_reviewed_at", "next_review_at", "week_number"),
                ("is_starred", "is_resolved"),
            )
        }),
    )

    def week_badge(self, obj):
        w = obj.week_number
        if w == 0:
            return format_html('<span class="badge" style="background:#64748b; color:#fff; font-weight:700; padding:3px 7px; border-radius:4px; font-size:11px;">第1周前</span>')
        return format_html(f'<span class="badge" style="background:#4338ca; color:#fff; font-weight:700; padding:3px 7px; border-radius:4px; font-size:11px;">第{w}周</span>')
    week_badge.short_description = "所属周次"

    def source_category_badge(self, obj):
        if obj.source:
            s = obj.source
            bg = s.badge_color or "#f59e0b"
            icon = s.icon or "📖"
            return format_html(
                '<span class="badge" style="background:{}; color:#fff; font-weight:700; padding:4px 8px; border-radius:4px; font-size:12px;">'
                '{} {}</span>',
                bg,
                icon,
                s.name,
            )
        cat = obj.source_category or "考研数学660"
        if "化工原理" in cat or "化原" in cat:
            return format_html(
                '<span class="badge" style="background:#0d9488; color:#fff; font-weight:700; padding:4px 8px; border-radius:4px; font-size:12px;">'
                '<i class="fas fa-flask"></i> 化工原理真题</span>'
            )
        return format_html(
            '<span class="badge" style="background:#f59e0b; color:#fff; font-weight:700; padding:4px 8px; border-radius:4px; font-size:12px;">'
            '<i class="fas fa-book-open"></i> {}</span>',
            cat,
        )
    source_category_badge.short_description = "错题来源"

    def question_preview(self, obj):
        if obj.question:
            q = obj.question
            year_tag = f"{q.year}年 " if q.year else ""
            q_type = q.get_question_type_display()
            q_num = f" ({q.question_number})" if q.question_number else ""
            sub = f"[{q.subject.name}] " if q.subject else ""
            preview_html = safe_math_preview_html(q.content, max_chars=70)
            return format_html(
                '<span class="badge tag-year">真题关联</span> <b style="color:#0f172a;">{}{} - {}</b>{}'
                '<div style="margin-top:3px;">{}</div>',
                sub, year_tag, q_type, q_num, preview_html
            )
        elif obj.custom_content:
            preview_html = safe_math_preview_html(obj.custom_content, max_chars=70)
            return format_html('<span class="badge tag-subject">自定义题</span> <div style="margin-top:3px;">{}</div>', preview_html)
        return format_html('<span class="badge tag-page">拍照/截图错题 #{}</span>', obj.id)
    question_preview.short_description = "错题来源与摘要"

    def question_reference_card(self, obj):
        if not obj or not obj.question:
            return format_html('<span class="text-muted" style="font-size:12px;">（本记录为独立拍照或自定义错题，未关联系统真题库）</span>')
        
        q = obj.question
        year_str = f"{q.year}年 " if q.year else ""
        sub_str = q.subject.name if q.subject else ""
        type_str = q.get_question_type_display()
        num_str = f"第 {q.question_number} 题" if q.question_number else f"#{q.id}"
        
        # 选项渲染
        opts_html = ""
        if isinstance(q.options, dict) and q.options:
            items_html = "".join([
                f'<div class="option-preview-item">'
                f'  <span class="option-key-badge">{k}</span>'
                f'  <div class="option-val-text">{v}</div>'
                f'</div>'
                for k, v in sorted(q.options.items())
            ])
            opts_html = f'<div class="options-preview-grid">{items_html}</div>'

        # 切片原图
        raw_img_html = ""
        if q.raw_image:
            raw_img_html = f'<div style="margin-top:10px;"><span class="badge tag-year mb-1">原题切片对照</span><br><a href="{q.raw_image.url}" target="_blank"><img src="{q.raw_image.url}" style="max-height:160px; border-radius:4px; border:1px solid #cbd5e1;" /></a></div>'

        # 答案与解析
        ans_html = f'<div class="solution-answer-block" style="margin-top:10px;"><strong><i class="fas fa-check-circle"></i> 原题标准答案:</strong> <span style="font-weight:700;">{q.answer}</span></div>' if q.answer else ""
        ana_html = f'<div class="solution-analysis-block"><strong style="color:#0f172a;"><i class="fas fa-brain text-primary"></i> 原题深度解析:</strong><div style="white-space:pre-wrap; margin-top:4px; line-height:1.7;">{q.analysis}</div></div>' if q.analysis else ""

        return format_html(
            '<div class="exam-full-preview-card tex2jax_process" style="border-left-color:#f59e0b; background:#fffdfa;">'
            '  <div class="exam-full-preview-header">'
            '    <div class="exam-full-preview-title" style="color:#92400e;">'
            '      <i class="fas fa-bookmark text-warning"></i> 【关联真题即时对照】{} {} ({})'
            '    </div>'
            '    <div>'
            '      <a href="/admin/questions/examquestion/{}/change/" target="_blank" class="btn btn-xs btn-outline-info">'
            '        <i class="fas fa-external-link-alt"></i> 查看真题档案'
            '      </a>'
            '    </div>'
            '  </div>'
            '  <div class="exam-content-body">{}</div>'
            '  {}{}{}{}'
            '</div>',
            sub_str,
            year_str + num_str,
            type_str,
            q.id,
            mark_safe(q.content.replace('\n', '<br>')),
            mark_safe(opts_html),
            mark_safe(raw_img_html),
            mark_safe(ans_html),
            mark_safe(ana_html),
        )
    question_reference_card.short_description = "关联真题题干与解析对照卡片"

    def error_reason_badge(self, obj):
        badge_map = {
            "CONCEPT": "badge-reason-concept",
            "CALCULATION": "badge-reason-calc",
            "TRAP": "badge-reason-trap",
            "METHOD": "badge-reason-method",
            "READING": "badge-reason-reading",
            "TIME": "badge-reason-time",
            "OTHER": "badge-reason-reading",
        }
        cls_name = badge_map.get(obj.error_reason_type, "badge-reason-reading")
        return format_html('<span class="badge {}">{}</span>', cls_name, obj.get_error_reason_type_display())
    error_reason_badge.short_description = "根因分类"

    def mastery_badge(self, obj):
        cls_name = f"badge-mastery-{obj.mastery_level}"
        return format_html(
            '<span class="badge {}" style="padding: 3px 10px; font-weight:700;">{}</span>',
            cls_name,
            obj.get_mastery_level_display(),
        )
    mastery_badge.short_description = "掌握进度"

    def review_progress(self, obj):
        return format_html(
            '<span style="font-size: 12px; color:#1e293b;">错 <b style="color:#dc2626;">{}</b> 次 / 复习 <b style="color:#16a34a;">{}</b> 次</span>',
            obj.error_count,
            obj.review_count,
        )
    review_progress.short_description = "做错/复习"

    def is_starred_badge(self, obj):
        if obj.is_starred:
            return format_html('<span style="color: #d97706; font-size: 16px; font-weight:bold;" title="重点星标">★</span>')
        return format_html('<span style="color: #cbd5e1; font-size: 16px;">☆</span>')
    is_starred_badge.short_description = "星标"

    def is_resolved_badge(self, obj):
        if obj.is_resolved:
            return format_html('<span class="badge badge-proof"><i class="fas fa-check"></i> 已攻克</span>')
        return format_html('<span class="badge tag-page">未归档</span>')
    is_resolved_badge.short_description = "攻克状态"

    def custom_image_preview_card(self, obj):
        if obj and obj.custom_image:
            return format_html(
                '<div class="scan-preview-wrapper">'
                '  <div class="mb-2"><span class="badge tag-year">错题拍照/截图上传</span> '
                '    <a href="{}" target="_blank" class="btn btn-sm btn-outline-info ml-2" style="font-weight:600;"><i class="fas fa-external-link-alt"></i> 查看原图</a>'
                '  </div>'
                '  <img src="{}" class="scan-preview-img" style="max-height: 280px;" />'
                '</div>',
                obj.custom_image.url,
                obj.custom_image.url,
            )
        return format_html('<span class="text-muted">无上传图片</span>')
    custom_image_preview_card.short_description = "错题截图预览"

    @admin.action(description="周末复盘打卡 (+掌握度)")
    def action_mark_reviewed_mastered(self, request, queryset):
        for item in queryset:
            item.mark_reviewed(mastered=True)
        self.message_user(request, f"成功为选中的 {queryset.count()} 道错题完成打卡复习！")

    @admin.action(description="切换/标记为重点星标")
    def action_toggle_star(self, request, queryset):
        for item in queryset:
            item.is_starred = not item.is_starred
            item.save(update_fields=["is_starred"])
        self.message_user(request, "已更新星标状态！")

    @admin.action(description="标记为已彻底攻克 (归档)")
    def action_toggle_resolve(self, request, queryset):
        queryset.update(is_resolved=True, mastery_level=3)
        self.message_user(request, "已将选中错题标记为已彻底攻克！")
