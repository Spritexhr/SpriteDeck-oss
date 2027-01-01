# -*- coding: utf-8 -*-
"""通用后台管理：精简二元用户管理（取消 Group/细粒度权限双栏选择器）与只读回收站。"""
import json

from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.utils.html import format_html

from apps.common.models import MCPAccessToken, RecycleBatch, RecycleItem
from apps.common.services.recycle_service import RecycleError, restore_batch
from apps.common.services.single_user_service import (
    can_create_more_users,
    is_single_user_mode,
)

User = get_user_model()

# 取消 Django 默认 Group 入口（系统已精简为超级管理员 / 普通用户二元模型）
try:
    admin.site.unregister(Group)
except admin.sites.NotRegistered:
    pass

try:
    admin.site.unregister(User)
except admin.sites.NotRegistered:
    pass


@admin.register(User)
class SimpleUserAdmin(BaseUserAdmin):
    """精简版用户管理：去除繁琐的组与逐项权限双栏选择器，仅保留超级管理员/普通用户二元状态。"""

    list_display = ("username", "role_badge", "email", "is_active", "is_staff", "last_login", "date_joined")
    list_filter = ("is_superuser", "is_active", "is_staff")
    search_fields = ("username", "email")
    ordering = ("-is_superuser", "id")

    fieldsets = (
        ("账号信息", {"fields": ("username", "password", "email")}),
        (
            "角色与状态（二元模型：超级管理员 / 普通用户）",
            {
                "fields": ("is_active", "is_superuser", "is_staff"),
                "description": "普通用户无需配置用户组或权限清单，勾选「工作人员状态」即可登录 Admin 后台管理个人数据。",
            },
        ),
        ("重要时间", {"fields": ("last_login", "date_joined"), "classes": ("collapse",)}),
    )

    @admin.display(description="角色", ordering="is_superuser")
    def role_badge(self, obj):
        if obj.is_superuser:
            return format_html(
                '<span class="badge" style="background:#7c3aed; color:#fff; font-weight:600;">超级管理员</span>'
            )
        return format_html(
            '<span class="badge" style="background:#0284c7; color:#fff; font-weight:600;">普通用户</span>'
        )

    def has_module_permission(self, request):
        if is_single_user_mode():
            return False
        return super().has_module_permission(request)

    def has_add_permission(self, request):
        allowed, _ = can_create_more_users()
        if not allowed:
            return False
        return super().has_add_permission(request)

    def save_model(self, request, obj, form, change):
        if not change:
            allowed, reason = can_create_more_users()
            if not allowed:
                raise PermissionDenied(reason)
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        if is_single_user_mode() and User.objects.count() <= 1:
            return False
        return super().has_delete_permission(request, obj)


class RecycleItemInline(admin.TabularInline):
    """批次内的快照条目。不允许在后台改写快照。"""

    model = RecycleItem
    extra = 0
    can_delete = False
    fields = ("sort_order", "model_label", "object_pk", "summary", "payload_preview")
    readonly_fields = ("sort_order", "model_label", "object_pk", "summary", "payload_preview")

    @admin.display(description="快照预览")
    def payload_preview(self, obj):
        if not obj or not obj.pk:
            return ""
        text = json.dumps(obj.payload, ensure_ascii=False)
        if len(text) > 160:
            return text[:160] + "…"
        return text

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(RecycleBatch)
class RecycleBatchAdmin(admin.ModelAdmin):
    """回收批次只读列表。恢复走动作，不提供手工新建。"""

    list_display = (
        "id",
        "summary",
        "root_model",
        "root_pk",
        "source",
        "actor",
        "owner",
        "item_count",
        "created_at",
        "restored_at",
        "expires_at",
    )
    list_filter = ("source", "root_model")
    search_fields = ("summary", "root_model", "root_pk")
    list_select_related = ("actor", "owner")
    inlines = [RecycleItemInline]
    actions = ["action_restore"]

    @admin.display(description="条目数")
    def item_count(self, obj):
        return obj.items.count()

    def has_add_permission(self, request):
        return False

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields]

    def change_view(self, request, object_id, form_url="", extra_context=None):
        extra_context = extra_context or {}
        extra_context.update({
            "show_save": False,
            "show_save_and_continue": False,
            "show_save_and_add_another": False,
        })
        return super().change_view(request, object_id, form_url, extra_context)

    @admin.action(description="恢复所选回收批次")
    def action_restore(self, request, queryset):
        for batch in queryset:
            try:
                result = restore_batch(batch.pk, request.user)
                warning_text = ""
                if result.get("warnings"):
                    warning_text = "；" + "；".join(result["warnings"])
                self.message_user(
                    request,
                    f"已恢复批次 {batch.pk}：{result.get('summary') or batch.summary}{warning_text}",
                    messages.SUCCESS,
                )
            except RecycleError as exc:
                self.message_user(request, f"批次 {batch.pk} 恢复失败：{exc}", messages.ERROR)


@admin.register(MCPAccessToken)
class MCPAccessTokenAdmin(admin.ModelAdmin):
    """个人 MCP 访问令牌元信息（只读查看，允许管理员删除撤销，绝不存储或暴露明文）。"""

    list_display = ("user", "token_prefix", "created_at", "rotated_at", "last_used_at")
    search_fields = ("user__username", "token_prefix")
    list_select_related = ("user",)
    readonly_fields = ("user", "token_prefix", "token_hash", "created_at", "rotated_at", "last_used_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
