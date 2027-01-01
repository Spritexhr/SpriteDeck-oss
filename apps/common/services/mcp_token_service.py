# -*- coding: utf-8 -*-
"""
个人持久化 MCP Bearer Token 服务（单用户单把长期令牌，仅存 SHA-256 哈希）。

明文令牌仅在生成或重置瞬间返回一次，数据库只保留 SHA-256 哈希与展示前缀；
MCP 服务端每次校验均直查数据库（不缓存在会话池），确保重置与撤销秒级生效。
"""
import hashlib
import os
import secrets
from typing import Optional, Tuple

from django.conf import settings
from django.db import close_old_connections
from django.utils import timezone

from apps.common.models import MCPAccessToken

PERSONAL_TOKEN_PREFIX = "mcp_pat_"
_LAST_USED_UPDATE_INTERVAL_SECONDS = 60


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()


def get_public_mcp_url() -> str:
    """获取对外展示的 MCP Streamable HTTP 入口地址。"""
    base = (
        os.environ.get("MCP_PUBLIC_BASE_URL", "")
        or getattr(settings, "MCP_PUBLIC_BASE_URL", "")
        or ""
    ).strip().rstrip("/")
    if base:
        if base.endswith("/mcp"):
            return base
        return f"{base}/mcp"
    return "http://127.0.0.1:48084/mcp"


def is_guest_or_ineligible_user(user, request=None) -> bool:
    """判断用户是否为匿名或禁用账号。"""
    if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", False):
        return True
    return False


def get_mcp_token_status(user) -> dict:
    """返回用户当前 MCP 接入地址与令牌元信息（不含任何明文）。"""
    record = MCPAccessToken.objects.filter(user=user).first()
    if record is None:
        return {
            "success": True,
            "mcp_url": get_public_mcp_url(),
            "has_token": False,
            "token_prefix": "",
            "created_at": None,
            "rotated_at": None,
            "last_used_at": None,
        }
    return {
        "success": True,
        "mcp_url": get_public_mcp_url(),
        "has_token": True,
        "token_prefix": record.token_prefix,
        "created_at": record.created_at.isoformat() if record.created_at else None,
        "rotated_at": record.rotated_at.isoformat() if record.rotated_at else None,
        "last_used_at": record.last_used_at.isoformat() if record.last_used_at else None,
    }


def rotate_mcp_token(user) -> Tuple[str, MCPAccessToken]:
    """生成或重置该用户的唯一长期 MCP Token，返回 (一次性明文, 数据库记录)。"""
    raw = f"{PERSONAL_TOKEN_PREFIX}{secrets.token_urlsafe(32)}"
    token_hash = _hash_token(raw)
    token_prefix = f"{raw[:14]}..."
    now = timezone.now()
    record, created = MCPAccessToken.objects.update_or_create(
        user=user,
        defaults={
            "token_hash": token_hash,
            "token_prefix": token_prefix,
            "rotated_at": now,
            "last_used_at": None,
        },
    )
    if not created:
        record.refresh_from_db()
    return raw, record


def revoke_mcp_token(user) -> bool:
    """撤销并删除用户的个人 MCP Token。"""
    deleted, _ = MCPAccessToken.objects.filter(user=user).delete()
    return deleted > 0


def resolve_user_by_mcp_token(raw_token: str):
    """按个人 MCP Token 解析活跃用户；无效、已撤销或禁用账号一律返回 None。"""
    if not raw_token or not raw_token.startswith(PERSONAL_TOKEN_PREFIX):
        return None
    digest = _hash_token(raw_token)
    close_old_connections()
    try:
        record = (
            MCPAccessToken.objects.select_related("user")
            .filter(token_hash=digest, user__is_active=True)
            .first()
        )
        if record is None or record.user is None:
            return None
        now = timezone.now()
        if (
            record.last_used_at is None
            or (now - record.last_used_at).total_seconds() > _LAST_USED_UPDATE_INTERVAL_SECONDS
        ):
            MCPAccessToken.objects.filter(pk=record.pk).update(last_used_at=now)
        return record.user
    finally:
        close_old_connections()
