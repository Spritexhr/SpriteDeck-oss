# -*- coding: utf-8 -*-
"""
统一 MCP 响应与错误消息生成器
"""
import json
from typing import Any

from mcp_server.utils.serialization import CompactJSONEncoder


def dumps(payload: Any) -> str:
    """工具结果使用紧凑 JSON，避免缩进把题干和导图撑进上下文。"""
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"), cls=CompactJSONEncoder)


def make_auth_error(message: str) -> str:
    """统一未认证错误格式输出"""
    return dumps(
        {
            "success": False,
            "error_type": "AUTHENTICATION_REQUIRED",
            "message": message,
            "hint": "在 Cursor 的 mcp.json 里为该服务器配置 headers.Authorization（Bearer 凭证）。不要把 token 或密码放进工具参数或 URL。",
        }
    )


def make_perm_error(message: str) -> str:
    """统一权限拒绝错误格式输出"""
    return dumps(
        {
            "success": False,
            "error_type": "PERMISSION_DENIED",
            "message": message,
            "hint": "当前登录用户没有执行该操作所需的权限，请联系管理员升级权限或切换具备权限的账号。",
        }
    )
