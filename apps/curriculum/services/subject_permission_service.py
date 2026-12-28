# -*- coding: utf-8 -*-
"""
学科归属权限统一校验服务 (Binary Owner Guard)

系统已精简为二元角色模型：
1. 超级管理员 (is_superuser=True) 拥有全量学科管辖权；
2. 普通用户仅可操作归属自己 (subject.owner_id == user.id) 的私有学科；
3. 未登录、已禁用或跨用户操作一律拦截。
"""
from typing import Tuple

from apps.curriculum.models import Subject


def check_user_subject_permission(user, subject: Subject) -> Tuple[bool, str]:
    """
    校验用户对指定学科的写入与维护权限。
    :param user: 当前操作的 User 实例
    :param subject: 目标 Subject 实例
    :return: (is_allowed: bool, err_msg: str)
    """
    if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
        return False, "用户未登录或账号已被禁用"

    if user.is_superuser:
        return True, ""

    if not subject:
        return False, "未指定目标学科"

    if subject.owner_id == user.id:
        return True, ""

    return False, (
        f"【安全越权拦截】用户 '{user.username}' 无权操作不属于自己的学科《{subject.name}》。"
    )
