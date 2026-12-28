# -*- coding: utf-8 -*-
"""
用户角色管理工具（二元简化版：超级管理员 / 普通用户）

系统已移除历史三角色用户组（学科教研组、教务观察员组、备考学员组）及繁琐的逐模型权限绑定：
- 超级管理员 (is_superuser=True)：拥有全站系统管理与数据审计权限；
- 普通用户 (is_superuser=False, is_active=True)：零 Group 配置即可开箱使用全部个人业务与卡带功能，
  数据隔离完全由行级 owner=user / user=user 守卫保障。

保留 setup_all_groups / assign_user_to_group / get_groups_summary / normalize_group_key
等函数签名以确保既有调用方与历史测试平稳过渡。
"""
from typing import Dict, List, Optional, Tuple

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

User = get_user_model()

LEGACY_GROUP_NAMES = ("学科教研组", "教务观察员组", "备考学员组")

# 保留最小别名映射以向后兼容历史调用
GROUP_ALIAS_MAP = {
    "curriculum_editors": "user",
    "editors": "user",
    "教研组": "user",
    "学科教研组": "user",
    "students": "user",
    "student": "user",
    "学员组": "user",
    "备考学员组": "user",
    "observers": "user",
    "observer": "user",
    "观察员组": "user",
    "教务观察员组": "user",
    "user": "user",
    "普通用户": "user",
}


def normalize_group_key(name_or_code: str) -> Optional[str]:
    """标准化角色标识：历史三角色统一映射为普通用户 ('user')。"""
    cleaned = (name_or_code or "").strip().lower()
    if cleaned in GROUP_ALIAS_MAP:
        return GROUP_ALIAS_MAP[cleaned]
    raw = (name_or_code or "").strip()
    return GROUP_ALIAS_MAP.get(raw)


def cleanup_legacy_groups() -> Dict[str, int]:
    """幂等清理历史废弃的 Django 用户组，不影响任何 User 账号。"""
    qs = Group.objects.filter(name__in=LEGACY_GROUP_NAMES)
    found = qs.count()
    deleted_names = list(qs.values_list("name", flat=True))
    if found:
        qs.delete()
    return {
        "removed_count": found,
        "removed_names": deleted_names,
    }


def get_binary_role_stats() -> Dict[str, int]:
    """统计当前系统的二元角色分布（超级管理员 vs 普通用户）。"""
    total = User.objects.count()
    superusers = User.objects.filter(is_superuser=True).count()
    normal_users = User.objects.filter(is_superuser=False).count()
    active_users = User.objects.filter(is_active=True).count()
    return {
        "total_users": total,
        "superusers": superusers,
        "normal_users": normal_users,
        "active_users": active_users,
    }


def setup_all_groups() -> List[Dict]:
    """
    向后兼容入口：不再创建三角色用户组，而是幂等清理历史废弃用户组，
    并返回二元用户模型（超级管理员 / 普通用户）的当前统计概要。
    """
    cleanup_legacy_groups()
    stats = get_binary_role_stats()
    return [
        {
            "code": "superuser",
            "name": "超级管理员",
            "description": "拥有全站系统管理、账号启停与全局数据审计权限 (is_superuser=True)",
            "created": False,
            "assigned_permissions_count": 0,
            "missing_permissions": [],
            "member_count": stats["superusers"],
        },
        {
            "code": "user",
            "name": "普通用户",
            "description": "零用户组配置即可自主管理个人学科、题库、错题、日记、笔记、导图与卡带（行级 owner 隔离）",
            "created": False,
            "assigned_permissions_count": 0,
            "missing_permissions": [],
            "member_count": stats["normal_users"],
        },
    ]


def assign_user_to_group(username: str, group_key: str, set_staff: bool = True) -> Tuple[bool, str]:
    """
    向后兼容入口：系统已简化为管理员/普通用户二元模型，不再分配用户组；
    仅在 set_staff=True 时按需开启 is_staff（便于用户登录 Django Admin 管理个人数据）。
    """
    role_code = normalize_group_key(group_key)
    if not role_code:
        return False, f"未知的角色标识: '{group_key}'。系统现已简化为「超级管理员 / 普通用户」二元模型。"

    try:
        user = User.objects.get(username=username)
    except User.DoesNotExist:
        return False, f"用户 '{username}' 不存在"

    if set_staff and not user.is_staff:
        user.is_staff = True
        user.save(update_fields=["is_staff"])

    return True, (
        f"系统已简化为管理员/普通用户二元模型，无需分配用户组；"
        f"已确认用户 '{username}' 状态 (is_active={user.is_active}, is_staff={user.is_staff}, is_superuser={user.is_superuser})"
    )


def get_groups_summary() -> List[Dict]:
    """向后兼容入口：返回剩余自定义用户组（通常为空）或二元角色概要。"""
    remaining = []
    for group in Group.objects.all().order_by("id"):
        members = list(group.user_set.values_list("username", flat=True))
        remaining.append({
            "id": group.id,
            "name": group.name,
            "member_count": len(members),
            "members": members,
            "permission_count": group.permissions.count(),
            "permissions": list(group.permissions.values_list("codename", flat=True)),
        })
    return remaining
