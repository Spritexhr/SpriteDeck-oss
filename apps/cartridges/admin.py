# -*- coding: utf-8 -*-
"""
卡带系统 Django Admin 注册（精简版）

只暴露 5 个核心管理入口：卡带列表、卡带版本历史、卡带分享口令、用户卡带槽位、卡带媒体仓。
底层 6 张不可变快照表不在侧边栏刷屏展示。
"""
from django.contrib import admin
from django.utils.html import format_html

from apps.common.admin_utils import TenantIsolationAdminMixin
from apps.common.services.single_user_service import is_single_user_mode
from .models import (
    Cartridge,
    CartridgeRecipeItem,
    CartridgeRelease,
    CartridgeShareCode,
    MediaBlob,
    UserCartridgeInstall,
)


class CartridgeRecipeItemInline(admin.TabularInline):
    model = CartridgeRecipeItem
    extra = 0


@admin.register(MediaBlob)
class MediaBlobAdmin(admin.ModelAdmin):
    list_display = ("sha256", "ext", "size_bytes", "width", "height", "file_path", "created_at")
    search_fields = ("sha256", "file_path")
    readonly_fields = ("created_at",)


@admin.register(Cartridge)
class CartridgeAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    user_field_name = "owner"
    list_display = ("title", "subject_tag", "origin_type", "visibility", "allow_fork", "latest_release", "install_count", "is_archived", "updated_at")
    list_filter = ("origin_type", "visibility", "allow_fork", "is_archived", "subject_tag")
    search_fields = ("title", "summary", "subject_tag", "owner__username")
    inlines = [CartridgeRecipeItemInline]

    def get_list_display(self, request):
        displays = list(super().get_list_display(request))
        if is_single_user_mode():
            displays = [d for d in displays if d not in ("visibility", "allow_fork", "install_count")]
        return displays

    def get_list_filter(self, request):
        filters = list(super().get_list_filter(request))
        if is_single_user_mode():
            filters = [f for f in filters if f not in ("visibility", "allow_fork")]
        return filters


@admin.register(CartridgeRelease)
class CartridgeReleaseAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    owner_lookup = "cartridge__owner"
    list_select_related = ("cartridge", "cartridge__owner")
    list_display = ("cartridge", "version", "stats_summary", "schema_version", "created_at")
    list_filter = ("schema_version",)
    search_fields = ("cartridge__title", "version", "checksum_sha256")

    @admin.display(description="内容统计")
    def stats_summary(self, obj):
        s = obj.stats_json or {}
        return format_html(
            '<span style="font-size:12px;">卷 {} / 题 {} / 笔记 {} / 导图 {}</span>',
            s.get("papers_count", 0),
            s.get("questions_count", 0),
            s.get("notes_count", 0),
            s.get("mindmaps_count", 0),
        )


@admin.register(CartridgeShareCode)
class CartridgeShareCodeAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    owner_lookup = "cartridge__owner"
    list_select_related = ("cartridge", "cartridge__owner", "created_by")
    list_display = ("code", "cartridge", "label", "used_count", "max_uses", "expires_at", "is_revoked")
    list_filter = ("is_revoked",)
    search_fields = ("code", "cartridge__title", "label")

    def has_module_permission(self, request):
        if is_single_user_mode():
            return False
        return super().has_module_permission(request)


@admin.register(UserCartridgeInstall)
class UserCartridgeInstallAdmin(TenantIsolationAdminMixin, admin.ModelAdmin):
    user_field_name = "user"
    list_select_related = ("user", "cartridge", "installed_release")
    list_display = ("cartridge", "installed_release", "is_mounted", "installed_at", "updated_at")
    list_filter = ("is_mounted",)
    search_fields = ("user__username", "cartridge__title")
