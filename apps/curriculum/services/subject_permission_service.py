# -*- coding: utf-8 -*-
"""
学科权限统一校验服务 (Subject Authorization Guard)
严格执行：
1. 只有超级管理员 (is_superuser) 拥有添加学科和管理全量学科的权限；
2. 教研人员 (Staff/Group) 只能录入和维护其在 Subject.managed_by 中被授权的学科题库；
3. 未被授权的学科一律物理阻断，彻底消除硬编码，实现 Django 原生 RBAC 统一管理。

【性能优化】添加进程级学科授权缓存 (120 秒 TTL)，
避免每次 MCP 工具调用都触发 managed_by M2M 关联表查询导致偶发超时。
"""
import time
from typing import Dict, Tuple
from django.contrib.auth import get_user_model
from apps.curriculum.models import Subject

User = get_user_model()

# 进程级学科授权缓存: {(user_id, subject_id): (is_allowed, err_msg, timestamp)}
_subject_perm_cache: Dict[Tuple[int, int], Tuple[bool, str, float]] = {}
_SUBJECT_PERM_CACHE_TTL = 120.0  # 缓存有效期 120 秒


def check_user_subject_permission(user, subject: Subject) -> Tuple[bool, str]:
    """
    统一校验用户对指定学科的录入与维护权限（带进程级热缓存）
    :param user: 当前操作的 User 实例
    :param subject: 目标 Subject 实例
    :return: (is_allowed: bool, err_msg: str)
    """
    if not user or not user.is_authenticated:
        return False, "用户未登录或身份凭证无效"

    # 超级管理员具备全局管辖权，放行
    if user.is_superuser:
        return True, ""

    if not subject:
        return False, "未指定目标学科"

    # 检查缓存
    cache_key = (user.id, subject.id)
    now = time.monotonic()
    cached = _subject_perm_cache.get(cache_key)
    if cached is not None:
        is_allowed, err_msg, cached_ts = cached
        if (now - cached_ts) < _SUBJECT_PERM_CACHE_TTL:
            return is_allowed, err_msg

    # 缓存未命中或已过期，查询数据库
    is_authorized = subject.managed_by.filter(id=user.id).exists()
    if is_authorized:
        _subject_perm_cache[cache_key] = (True, "", now)
        return True, ""

    # 查出当前用户已被授权的所有学科列表，给出友好且明确的报错
    allowed_subjects = list(user.managed_subjects.values_list("name", flat=True))
    if allowed_subjects:
        allowed_desc = "、".join(f"《{name}》" for name in allowed_subjects)
    else:
        allowed_desc = "【暂无任何学科授权】"

    err_msg = (
        f"【学科越权拦截】教研人员 '{user.username}' 未被授权维护学科《{subject.name}》！\n"
        f"您当前被授权的学科管辖范围仅限：{allowed_desc}。\n"
        f"根据系统安全准则，严禁跨学科或跨院校录入考题。如需开通本科目录入权限，请联系超级管理员在后台进行学科授权配置。"
    )
    _subject_perm_cache[cache_key] = (False, err_msg, now)
    return False, err_msg
