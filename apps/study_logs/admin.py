# -*- coding: utf-8 -*-
"""
学习日记管理后台定制 (StudyDailyLog)
"""
from django.contrib import admin
from django.utils.html import format_html
from apps.common.admin_utils import TenantIsolationAdminMixin
from .models import StudyDailyLog, ExamCountdownConfig, PomodoroSession
from .services import sync_auto_duration


@admin.register(StudyDailyLog)
class StudyDailyLogAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    list_select_related = ["user"]

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("subjects")

    list_display = [
        "date_display",
        "title",
        "duration_display",
        "created_at",
    ]
    list_filter = [
        "date",
    ]
    search_fields = [
        "title",
        "content",
        "completed_tasks",
        "summary_notes",
    ]
    filter_horizontal = ["subjects"]
    list_per_page = 20
    readonly_fields = ["duration_hours", "duration_auto"]

    def save_model(self, request, obj, form, change):
        """时长只随番茄钟累计，后台保存也不能手填"""
        obj.duration_auto = True
        super().save_model(request, obj, form, change)
        sync_auto_duration(obj)
        obj.save(update_fields=["duration_hours", "duration_auto", "updated_at"])

    fieldsets = (
        ("📅 学习日常记录", {
            "fields": (
                ("user", "date", "duration_hours", "duration_auto"),
                "title",
                "content",
            )
        }),
        ("📁 历史扩展与兼容字段", {
            "classes": ("collapse",),
            "fields": (
                ("efficiency_score", "mood"),
                "subjects",
                "completed_tasks",
                "blockers_and_questions",
                "tomorrow_plan",
                "summary_notes",
            )
        }),
    )

    def date_display(self, obj):
        return format_html('<span class="badge tag-year"><i class="fas fa-calendar-alt"></i> {}</span>', obj.date)
    date_display.short_description = "打卡日期"
    date_display.admin_order_field = "date"

    def duration_display(self, obj):
        source = "🍅 番茄钟" if obj.duration_auto else "手填"
        return format_html(
            '<b style="color:#0f172a; font-size:1.05rem;">{}</b> <span style="font-size:11px; color:#475569;">h · {}</span>',
            obj.duration_hours,
            source,
        )
    duration_display.short_description = "学习时长"
    duration_display.admin_order_field = "duration_hours"

    def efficiency_stars(self, obj):
        filled = "★" * obj.efficiency_score
        empty = "☆" * (5 - obj.efficiency_score)
        return format_html('<span class="difficulty-stars">{}</span><span class="difficulty-stars-empty">{}</span>', filled, empty)
    efficiency_stars.short_description = "专注效率"
    efficiency_stars.admin_order_field = "efficiency_score"

    def mood_badge(self, obj):
        mood_styles = {
            "EXCELLENT": "badge-mood-excellent",
            "FOCUSED": "badge-mood-focused",
            "STEADY": "badge-mood-steady",
            "STRUGGLING": "badge-mood-struggling",
            "TIRED": "badge-mood-tired",
        }
        cls_name = mood_styles.get(obj.mood, "badge-short")
        return format_html('<span class="badge {}">{}</span>', cls_name, obj.get_mood_display())
    mood_badge.short_description = "今日状态"

    def subjects_display(self, obj):
        subjects = obj.subjects.all()
        if not subjects:
            return format_html('<span class="text-muted" style="font-size:12px;">未标记科目</span>')
        badges = [f'<span class="badge tag-subject">{s.name}</span>' for s in subjects]
        return format_html(" ".join(badges))
    subjects_display.short_description = "攻坚科目"


@admin.register(PomodoroSession)
class PomodoroSessionAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    list_select_related = ["user"]
    list_display = ["date", "subject", "minutes", "ended_at"]
    list_filter = ["date", "subject"]
    date_hierarchy = "date"
    readonly_fields = ["client_id", "created_at"]
    list_per_page = 50


from .models import ExamCountdownConfig

@admin.register(ExamCountdownConfig)
class ExamCountdownConfigAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    allow_public_null = True
    list_display = [
        "title",
        "exam_dates_display",
        "first_week_display",
        "current_week_display",
        "days_remaining_display",
        "is_active_badge",
        "updated_at",
    ]
    list_editable = []
    list_filter = ["is_active"]
    search_fields = ["title", "slogan", "target_score"]

    fieldsets = (
        ("🎯 考试目标与关键日程", {
            "fields": (
                ("user", "title"),
                ("exam_date_start", "exam_date_end"),
                "first_week_start",
                "is_active",
            )
        }),
        ("🚩 备考预期与每日激励", {
            "fields": (
                "target_score",
                "slogan",
            )
        }),
    )

    def exam_dates_display(self, obj):
        return format_html(
            '<span class="badge tag-year"><i class="fas fa-flag-checkered"></i> {} 至 {}</span>',
            obj.exam_date_start.strftime("%m.%d"),
            obj.exam_date_end.strftime("%m.%d"),
        )
    exam_dates_display.short_description = "初试日期"

    def first_week_display(self, obj):
        return format_html(
            '<span class="badge tag-subject"><i class="fas fa-play"></i> 第1周: {}</span>',
            obj.first_week_start.strftime("%m.%d"),
        )
    first_week_display.short_description = "第1周起点"

    def current_week_display(self, obj):
        data = obj.calculate_countdown()
        if data["status"] == "upcoming":
            return format_html(
                '<span class="badge badge-warning">蓄力期 · 还有{}天开启第1周</span>',
                data["days_until_first_week"],
            )
        elif data["status"] == "in_progress":
            return format_html(
                '<span class="badge badge-info" style="font-weight:bold;">第 {}/{} 周 ({})</span>',
                data["current_week"],
                data["total_weeks"],
                data["current_week_day_name"],
            )
        elif data["status"] == "exam_day":
            return format_html('<span class="badge badge-danger">🔥 考试进行中</span>')
        else:
            return format_html('<span class="badge badge-success">已结束</span>')
    current_week_display.short_description = "当前所属周"

    def days_remaining_display(self, obj):
        data = obj.calculate_countdown()
        days = data["days_remaining"]
        if days > 0:
            return format_html('<b style="color:#d97706; font-size:1.1rem;">{}</b> <span style="font-size:11px;">天</span>', days)
        elif data["status"] == "exam_day":
            return format_html('<b style="color:#dc2626;">今天！</b>')
        else:
            return format_html('<span style="color:#16a34a;">已圆满考完</span>')
    days_remaining_display.short_description = "考研倒计"

    def is_active_badge(self, obj):
        if obj.is_active:
            return format_html('<span class="badge badge-success"><i class="fas fa-check"></i> 当前生效</span>')
        return format_html('<span class="badge badge-secondary">停用</span>')
    is_active_badge.short_description = "状态"

