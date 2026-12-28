# -*- coding: utf-8 -*-
"""
Django Admin 通用排版与筛选组件
"""
import re
from django.contrib import admin
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.db import models
from apps.common.services.single_user_service import is_single_user_mode


def safe_math_preview_html(text, max_chars=85):
    """
    智能安全的 LaTeX 题干/公式预览截断函数：
    杜绝粗暴字符截断切断 $...$ 定界符或 \\begin{...} 环境引发 MathJax 报错/红字。
    在保证公式定界符闭合的同时，配合 CSS .table-latex-cell 优雅展示。
    """
    if not text:
        return format_html('<span class="text-muted" style="font-size:12px;">-</span>')
    
    clean_text = " ".join(text.strip().split())
    if len(clean_text) <= max_chars:
        return format_html(
            '<span class="table-latex-cell tex2jax_process" title="{}">{}</span>',
            clean_text,
            clean_text
        )
    
    cut_pos = max_chars
    # 检查 cut_pos 是否落在一个未闭合的 $ 内
    dollars_before = [m.start() for m in re.finditer(r'(?<!\\)\$', clean_text[:cut_pos])]
    if len(dollars_before) % 2 != 0:
        # 处于某个行内公式中，尝试向后延伸寻找配对的 $
        next_dollar = clean_text.find('$', cut_pos)
        if next_dollar != -1 and (next_dollar - cut_pos) <= 45:
            cut_pos = next_dollar + 1
        else:
            # 否则退到该公式起始 $ 之前
            cut_pos = dollars_before[-1]
            
    # 检查是否有未闭合的 \\begin{...}
    sub_text = clean_text[:cut_pos]
    begins = re.findall(r'\\begin\{([a-zA-Z0-9*]+)\}', sub_text)
    ends = re.findall(r'\\end\{([a-zA-Z0-9*]+)\}', sub_text)
    if len(begins) > len(ends):
        last_begin = sub_text.rfind(r'\begin{')
        if last_begin > 0:
            dollar_before = sub_text[:last_begin].rfind('$')
            if dollar_before != -1 and (last_begin - dollar_before) <= 3:
                cut_pos = dollar_before
            else:
                cut_pos = last_begin

    result_text = clean_text[:cut_pos].rstrip()
    if len(clean_text) > cut_pos:
        result_text += " ..."

    return format_html(
        '<span class="table-latex-cell tex2jax_process" title="{}">{}</span>',
        clean_text,
        result_text
    )


def __getattr__(name):
    if name == "ChapterCascadeListFilter":
        from apps.curriculum.filters import ChapterCascadeListFilter
        return ChapterCascadeListFilter
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")


def _resolve_owner_by_lookup(obj, lookup: str):
    """按双下划线路径（如 subject__owner、chapter__subject__owner）安全解析所属用户。"""
    current = obj
    for part in lookup.split("__"):
        if current is None:
            return None
        current = getattr(current, part, None)
    return current


class TenantIsolationAdminMixin:
    """
    二元用户模型（超级管理员 / 普通用户）Admin 隔离通用 Mixin：
    1. 超级管理员：查看和管理全量数据；
    2. 普通用户 (is_staff=True)：只看和管理归属自己的记录，无需任何 Group 或逐模型权限勾选；
    3. 支持直接字段 (user_field_name="user"/"owner") 或嵌套归属路径 (owner_lookup="subject__owner")。
    """
    user_field_name = "user"
    owner_lookup = None
    allow_public_null = False

    def _effective_lookup(self) -> str:
        return self.owner_lookup or self.user_field_name

    def _get_obj_owner(self, obj):
        return _resolve_owner_by_lookup(obj, self._effective_lookup())

    def has_module_permission(self, request):
        if not getattr(request, "user", None) or not request.user.is_authenticated:
            return False
        return bool(request.user.is_active and (request.user.is_staff or request.user.is_superuser))

    def has_view_permission(self, request, obj=None):
        if not self.has_module_permission(request):
            return False
        if request.user.is_superuser or obj is None:
            return True
        owner = self._get_obj_owner(obj)
        if owner == request.user:
            return True
        return bool(self.allow_public_null and owner is None)

    def has_add_permission(self, request):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        if not self.has_module_permission(request):
            return False
        if request.user.is_superuser or obj is None:
            return True
        return self._get_obj_owner(obj) == request.user

    def has_delete_permission(self, request, obj=None):
        if not self.has_module_permission(request):
            return False
        if request.user.is_superuser or obj is None:
            return True
        return self._get_obj_owner(obj) == request.user

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        lookup = self._effective_lookup()
        if self.allow_public_null:
            return qs.filter(
                models.Q(**{lookup: request.user}) |
                models.Q(**{f"{lookup}__isnull": True})
            )
        return qs.filter(**{lookup: request.user})

    def save_model(self, request, obj, form, change):
        if not self.owner_lookup:
            fk_attname = f"{self.user_field_name}_id"
            if hasattr(obj, fk_attname):
                current_id = getattr(obj, fk_attname)
                if not current_id or (not request.user.is_superuser and current_id != request.user.id):
                    setattr(obj, self.user_field_name, request.user)
        super().save_model(request, obj, form, change)

    def get_list_filter(self, request):
        filters = list(super().get_list_filter(request))
        lookup = self._effective_lookup()
        if is_single_user_mode():
            return [f for f in filters if f != lookup and f != self.user_field_name]
        if request.user.is_superuser:
            if lookup not in filters:
                filters.insert(0, lookup)
        else:
            filters = [f for f in filters if f != lookup and f != self.user_field_name]
        return filters

    def get_list_display(self, request):
        displays = list(super().get_list_display(request))
        if is_single_user_mode():
            return [d for d in displays if d != "get_user_display"]
        if request.user.is_superuser and "get_user_display" not in displays:
            displays.append("get_user_display")
        return displays

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        if not request.user.is_superuser and not self.owner_lookup and self.user_field_name not in readonly:
            readonly.append(self.user_field_name)
        return readonly

    def get_user_display(self, obj):
        u = self._get_obj_owner(obj)
        if not u:
            return format_html('<span class="badge" style="background:#64748b; color:#fff;">未归属</span>')
        return format_html(
            '<span class="badge" style="background:#0284c7; color:#fff; font-weight:600;"><i class="fas fa-user"></i> {}</span>',
            u.username
        )
    get_user_display.short_description = "所属用户"



