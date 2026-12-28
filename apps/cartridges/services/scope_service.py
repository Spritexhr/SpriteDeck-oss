# -*- coding: utf-8 -*-
"""
卡带多视角作用域与来源元信息服务 (Scope Service)

供题库、笔记、思维导图、仪表盘等聚合视图统一解析个人库 / 已插卡带 / 指定卡带视角，
并构造标准化的来源只读元信息。
"""
from typing import Optional

from apps.cartridges.models import CartridgeRelease, UserCartridgeInstall

# 标准化学科聚合标签清单
STANDARD_SUBJECT_TAGS = [
    {"code": "math1", "name": "考研数学一", "icon": "📐"},
    {"code": "math2", "name": "考研数学二", "icon": "∑"},
    {"code": "math3", "name": "考研数学三", "icon": "📊"},
    {"code": "english1", "name": "考研英语一", "icon": "🇬🇧"},
    {"code": "english2", "name": "考研英语二", "icon": "📘"},
    {"code": "politics", "name": "思想政治", "icon": "📕"},
    {"code": "cs408", "name": "408计算机综合", "icon": "💻"},
    {"code": "chem803", "name": "化工原理", "icon": "⚗️"},
    {"code": "custom", "name": "自定义学科", "icon": "🎴"},
]

_ALLOWED_SCOPES = {"all", "personal", "cartridge"}


def normalize_subject_tag(raw: Optional[str]) -> str:
    """将学科聚合标签规范化为去空白的小写代号"""
    if not raw:
        return ""
    return str(raw).strip().lower()


def parse_scope(request) -> tuple[str, Optional[int]]:
    """
    从请求 GET 参数解析多视角作用域：
      - scope: 'all' | 'personal' | 'cartridge'
      - cartridge_id: 正整数 ID
    若仅传了 cartridge_id 且未传 scope，则自动识别为 ('cartridge', int_id)；
    非法参数值安全回退为 ('all', None)。
    """
    params = getattr(request, "GET", {}) or {}
    raw_scope = (params.get("scope") or "").strip().lower()
    raw_cid = (params.get("cartridge_id") or "").strip()

    cid: Optional[int] = None
    if raw_cid:
        try:
            parsed = int(raw_cid)
            if parsed > 0:
                cid = parsed
        except (ValueError, TypeError):
            cid = None

    if not raw_scope:
        if cid is not None:
            return "cartridge", cid
        return "all", None

    if raw_scope not in _ALLOWED_SCOPES:
        return "all", None

    if raw_scope == "cartridge":
        if cid is None:
            return "all", None
        return "cartridge", cid

    return raw_scope, None


def get_user_mounted_installs(user, *, cartridge_id: Optional[int] = None):
    """查询用户当前已插卡生效的卡槽记录；匿名用户返回空查询集"""
    if user is None or not getattr(user, "is_authenticated", False):
        return UserCartridgeInstall.objects.none()

    qs = (
        UserCartridgeInstall.objects.filter(user=user, is_mounted=True)
        .select_related("cartridge", "cartridge__owner", "installed_release")
        .order_by("-updated_at", "-id")
    )
    if cartridge_id is not None:
        qs = qs.filter(cartridge_id=cartridge_id)
    return qs


def get_visible_releases(
    user,
    *,
    scope_mode: str = "all",
    cartridge_id: Optional[int] = None,
) -> list[CartridgeRelease]:
    """根据当前作用域返回用户可见的卡带快照版本列表"""
    if scope_mode == "personal":
        return []
    if scope_mode == "cartridge" and cartridge_id is None:
        return []

    target_cid = cartridge_id if scope_mode == "cartridge" else None
    installs = get_user_mounted_installs(user, cartridge_id=target_cid)
    return [inst.installed_release for inst in installs if inst.installed_release_id]


def get_personal_uid_set(user, model_cls, owner_field: str = "owner") -> set:
    """获取当前用户个人库某模型的全部 uid 集合，供聚合视图按 source_uid 去重"""
    if user is None or not getattr(user, "is_authenticated", False):
        return set()
    return set(model_cls.objects.filter(**{owner_field: user}).values_list("uid", flat=True))


def build_source_meta_personal(owner=None) -> dict:
    """构造个人私有记录的标准来源元信息"""
    return {
        "kind": "personal",
        "is_readonly": False,
        "cartridge_id": None,
        "cartridge_title": "",
        "release_id": None,
        "version": "",
        "subject_tag": "",
        "allow_fork": False,
    }


def build_source_meta_cartridge(release: CartridgeRelease, *, allow_fork: Optional[bool] = None) -> dict:
    """构造卡带快照记录的标准只读来源元信息"""
    cartridge = release.cartridge
    effective_allow_fork = bool(cartridge.allow_fork) if allow_fork is None else bool(allow_fork)
    return {
        "kind": "cartridge",
        "is_readonly": True,
        "cartridge_id": cartridge.id,
        "cartridge_uid": str(cartridge.uid),
        "cartridge_title": cartridge.title,
        "cover_icon": cartridge.cover_icon,
        "cover_color": cartridge.cover_color,
        "release_id": release.id,
        "version": release.version,
        "subject_tag": cartridge.subject_tag,
        "author_username": cartridge.owner.username if cartridge.owner_id else "",
        "allow_fork": effective_allow_fork,
    }
