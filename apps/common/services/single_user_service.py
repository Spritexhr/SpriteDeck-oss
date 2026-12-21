# -*- coding: utf-8 -*-
"""
单用户模式核心策略服务 (Single-User Mode Service)

保留原有 Django 模型中的 user / created_by / managed_by 外键（零表结构改造），
通过配置与入口层约束实现 SINGLE_USER_MODE 与 MAX_USERS=1。
"""
import os
from typing import Optional, Tuple

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction


def is_single_user_mode() -> bool:
    """是否启用单用户模式（默认 True）"""
    return bool(getattr(settings, "SINGLE_USER_MODE", True))


def get_max_users() -> int:
    """获取允许的最大账号数（单用户模式默认 1，非单用户模式 0 表示不限制）"""
    default_max = 1 if is_single_user_mode() else 0
    try:
        return int(getattr(settings, "MAX_USERS", default_max))
    except (TypeError, ValueError):
        return default_max


def get_default_owner_username() -> str:
    """读取环境变量/配置中指定的默认归属用户名"""
    val = getattr(settings, "DEFAULT_OWNER_USERNAME", None)
    if val is None:
        val = os.environ.get("DEFAULT_OWNER_USERNAME", "")
    return str(val).strip()


def get_owner_user():
    """
    解析系统默认所有者账号（零硬编码个人用户名）：
    1. 若配置了 DEFAULT_OWNER_USERNAME，优先匹配该活跃用户；
    2. 否则返回首个活跃超级管理员；
    3. 再回退至首个活跃用户或首个用户。
    """
    User = get_user_model()
    default_name = get_default_owner_username()
    if default_name:
        user = User.objects.filter(username=default_name, is_active=True).first()
        if user is not None:
            return user

    user = User.objects.filter(is_superuser=True, is_active=True).order_by("id").first()
    if user is not None:
        return user

    return (
        User.objects.filter(is_active=True).order_by("id").first()
        or User.objects.order_by("id").first()
    )


def resolve_default_user(explicit_user=None):
    """若调用方未显式传入用户，则回退至默认所有者账号"""
    if explicit_user is not None:
        return explicit_user
    return get_owner_user()


def can_create_more_users() -> Tuple[bool, str]:
    """检查入口层是否允许继续创建新账号"""
    User = get_user_model()
    max_users = get_max_users()
    if max_users > 0 and (is_single_user_mode() or max_users > 0):
        current = User.objects.count()
        if current >= max_users:
            if is_single_user_mode():
                return False, f"单用户模式已启用，系统最多允许 {max_users} 个账号。"
            return False, f"已达到系统最大账号数限制（{max_users}）。"
    return True, ""


def needs_initial_setup() -> bool:
    """判断系统是否尚未初始化任何用户账号"""
    User = get_user_model()
    return User.objects.count() == 0


def create_initial_owner(username: str, password: str, email: str = ""):
    """
    在数据库事务内原子化创建唯一所有者账号（超级管理员 + Staff）。
    仅当数据库为空（0 用户）时允许调用。
    """
    User = get_user_model()
    clean_username = (username or "").strip()
    clean_email = (email or "").strip()

    if not clean_username:
        raise ValueError("用户名不能为空。")
    if len(clean_username) > 150:
        raise ValueError("用户名长度不能超过 150 个字符。")
    if not password:
        raise ValueError("密码不能为空。")

    validate_password(password)

    with transaction.atomic():
        if User.objects.count() > 0:
            allowed, reason = can_create_more_users()
            if not allowed:
                raise ValueError(reason)
            raise ValueError("系统已完成初始化，不能重复执行首次建号。")

        owner = User.objects.create_superuser(
            username=clean_username,
            email=clean_email,
            password=password,
        )
    return owner
