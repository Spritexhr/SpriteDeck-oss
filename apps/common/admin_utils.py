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


class TenantIsolationAdminMixin:
    """
    SaaS 原生多用户 Admin 权限隔离通用 Mixin：
    1. get_queryset: 超级管理员查看全量；普通用户只能查看 user=request.user（若是 MindMap 兼容 user is None 的公共模板）
    2. save_model: 新建时若未指定 user，自动绑定当前登录用户 request.user
    3. get_list_filter: 超级管理员可按 user 筛选，普通用户隐藏 user 筛选器
    4. get_list_display: 超级管理员显示 user 归属列，普通用户隐藏
    5. get_readonly_fields: 普通用户禁止篡改 user 归属
    6. has_module_permission / has_view_permission: 登录员工 (is_staff) 自动拥有查看与进入模块权限
    7. has_add_permission: 登录员工默认可新增个人记录
    8. has_change_permission / has_delete_permission: 非超级管理员只能修改/删除属于自己的记录
    """
    user_field_name = "user"
    allow_public_null = False

    def has_module_permission(self, request):
        if not getattr(request, "user", None) or not request.user.is_authenticated:
            return False
        return request.user.is_staff or request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        if not self.has_module_permission(request):
            return False
        if request.user.is_superuser:
            return True
        if obj is None:
            return True
        owner = getattr(obj, self.user_field_name, None)
        if owner == request.user:
            return True
        if self.allow_public_null and owner is None:
            return True
        return False

    def has_add_permission(self, request):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        if not self.has_module_permission(request):
            return False
        if request.user.is_superuser:
            return True
        if obj is None:
            return True
        owner = getattr(obj, self.user_field_name, None)
        return owner == request.user

    def has_delete_permission(self, request, obj=None):
        if not self.has_module_permission(request):
            return False
        if request.user.is_superuser:
            return True
        if obj is None:
            return True
        owner = getattr(obj, self.user_field_name, None)
        return owner == request.user

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        if self.allow_public_null:
            return qs.filter(
                models.Q(**{self.user_field_name: request.user}) |
                models.Q(**{f"{self.user_field_name}__isnull": True})
            )
        return qs.filter(**{self.user_field_name: request.user})

    def save_model(self, request, obj, form, change):
        if not getattr(obj, f"{self.user_field_name}_id", None):
            setattr(obj, self.user_field_name, request.user)
        elif not request.user.is_superuser and getattr(obj, f"{self.user_field_name}_id") != request.user.id:
            setattr(obj, self.user_field_name, request.user)
        super().save_model(request, obj, form, change)

    def get_list_filter(self, request):
        filters = list(super().get_list_filter(request))
        if is_single_user_mode():
            return [f for f in filters if f != self.user_field_name]
        if request.user.is_superuser:
            if self.user_field_name not in filters:
                filters.insert(0, self.user_field_name)
        else:
            filters = [f for f in filters if f != self.user_field_name]
        return filters

    def get_list_display(self, request):
        displays = list(super().get_list_display(request))
        if is_single_user_mode():
            return [d for d in displays if d != "get_user_display"]
        if request.user.is_superuser:
            if "get_user_display" not in displays:
                displays.append("get_user_display")
        return displays

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        if not request.user.is_superuser and self.user_field_name not in readonly:
            readonly.append(self.user_field_name)
        return readonly

    def get_user_display(self, obj):
        u = getattr(obj, self.user_field_name, None)
        if not u:
            return format_html('<span class="badge" style="background:#64748b; color:#fff;">系统公共</span>')
        return format_html(
            '<span class="badge" style="background:#0284c7; color:#fff; font-weight:600;"><i class="fas fa-user"></i> {}</span>',
            u.username
        )
    get_user_display.short_description = "所属用户"


class PublicCurriculumAdminMixin:
    """
    公共课程与考点体系只读/管理 Mixin：
    - 超级管理员：拥有完整的增删改查权限；
    - 拥有编辑权限的用户（如学科教研组）：根据分配的 Model 权限正常新增与修改；
    - 普通后台员工与学员：只读浏览考纲与考点，禁止越权新增、修改与删除公共课程数据。
    """
    def has_module_permission(self, request):
        if not getattr(request, "user", None) or not request.user.is_authenticated:
            return False
        return request.user.is_staff or request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        if not self.has_module_permission(request):
            return False
        if request.user.is_superuser:
            return True
        opts = getattr(self, "opts", None)
        if opts:
            return request.user.has_perm(f"{opts.app_label}.add_{opts.model_name}")
        return super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        if not self.has_module_permission(request):
            return False
        if request.user.is_superuser:
            return True
        opts = getattr(self, "opts", None)
        if opts:
            return request.user.has_perm(f"{opts.app_label}.change_{opts.model_name}")
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if not self.has_module_permission(request):
            return False
        if request.user.is_superuser:
            return True
        opts = getattr(self, "opts", None)
        if opts:
            return request.user.has_perm(f"{opts.app_label}.delete_{opts.model_name}")
        return super().has_delete_permission(request, obj)

    def get_list_editable(self, request):
        if request.user.is_superuser:
            return getattr(self, "list_editable", ())
        opts = getattr(self, "opts", None)
        if opts and request.user.has_perm(f"{opts.app_label}.change_{opts.model_name}"):
            return getattr(self, "list_editable", ())
        return ()



