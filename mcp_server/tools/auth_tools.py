# -*- coding: utf-8 -*-
"""
MCP 认证与会话管理工具
提供登录、会话检查、退出登录能力
"""
import asyncio

from django.db import close_old_connections
from mcp.server.mcpserver import MCPServer

from mcp_server.auth import (
    auth_manager,
    current_client_ip,
    current_session_id,
)
from mcp_server.config import CORE_MODELS
from mcp_server.protocol import TokenParam, tool_meta
from mcp_server.utils.responses import dumps


def register_auth_tools(server: MCPServer) -> None:
    @server.tool(
        name="django_auth_login",
        description=(
            "给无法在连接头里带 Authorization、且能保持同一条 MCP 会话的客户端登录。"
            "Gemini 每次调用都是新连接，会话登录不会保留；请走服务端 OAuth，让客户端在 Authorization 头里带 Bearer。"
            "Cursor 应在 mcp.json 的 headers 里配置 Authorization，不要调用本工具，也不要把账号密码写进参数。"
            "登录成功后凭证只留在会话里，返回结果不含 token。"
        ),
        **tool_meta("登录"),
    )
    async def django_auth_login(username: str, password: str) -> str:
        def _sync():
            close_old_connections()
            try:
                client_ip = current_client_ip.get()
                session_id = current_session_id.get()
                success, msg, token, user_info = auth_manager.authenticate_credentials(
                    username=username, password=password, client_ip=client_ip
                )
                if not success:
                    return dumps(
                        {"success": False, "error": "AUTH_FAILED", "message": msg}
                    )

                if token and session_id:
                    auth_manager.bind_session_token(session_id, token)

                return dumps(
                    {
                        "success": True,
                        "message": msg,
                        "user": user_info,
                        "session_bound": bool(token and session_id),
                    }
                )
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)

    @server.tool(
        name="django_auth_status",
        description="检查当前连接的登录状态、用户身份及可访问模型。不返回 token。",
        **tool_meta("查看登录状态", read_only=True),
    )
    async def django_auth_status(token: TokenParam = None) -> str:
        def _sync():
            close_old_connections()
            try:
                session = auth_manager.get_current_session(token)
                if not session:
                    return dumps(
                        {
                            "authenticated": False,
                            "message": "当前未登录。请在 mcp.json 的 headers 里配置 Authorization，不要把 token 放进工具参数。",
                        }
                    )

                user = session.get_user()
                if not user:
                    return dumps(
                        {"authenticated": False, "message": "关联用户已被禁用或删除。"}
                    )

                accessible = list(
                    auth_manager.get_user_accessible_models(user, CORE_MODELS).keys()
                )
                return dumps(
                    {
                        "authenticated": True,
                        "username": user.username,
                        "user_id": user.id,
                        "is_superuser": user.is_superuser,
                        "is_staff": user.is_staff,
                        "created_at": session.created_at.isoformat(),
                        "last_activity": session.last_activity.isoformat(),
                        "accessible_models": accessible,
                        "permissions_count": len(user.get_all_permissions()),
                    }
                )
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)

    @server.tool(
        name="django_auth_logout",
        description="使当前 MCP 会话失效。Cursor 若使用 Authorization 头，退出后需要换掉该头里的凭证。",
        **tool_meta("退出登录", destructive=True),
    )
    async def django_auth_logout(token: TokenParam = None) -> str:
        def _sync():
            close_old_connections()
            try:
                session = auth_manager.get_current_session(token)
                tok = session.token if session else token
                if tok and auth_manager.logout(tok):
                    return dumps(
                        {"success": True, "message": "已成功退出登录，MCP 会话已安全终止。"}
                    )
                return dumps(
                    {"success": False, "message": "未找到有效会话或已处于退出状态。"}
                )
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)
