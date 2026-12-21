# -*- coding: utf-8 -*-
"""
MCP 媒体上传会话工具：
- django_create_upload_session：签发短期免密网页/HTTP 上传票据（支持多图与 ZIP 切图包）
- django_inspect_upload_session：查询已上传文件清单并获取轻量 upload://<ticket>/<file_id> 引用
"""

import asyncio
import logging
import os
from typing import Optional

from django.db import close_old_connections
from mcp.server.mcpserver import MCPServer

from mcp_server.auth import auth_manager, current_public_base_url
from mcp_server.media_upload import (
    MAX_FILES_PER_SESSION,
    MAX_TOTAL_BYTES_PER_SESSION,
    MAX_TTL_MINUTES,
    MIN_TTL_MINUTES,
    format_session_summary,
    upload_store,
    user_can_upload_media,
)
from mcp_server.protocol import TokenParam, UploadTicketParam, tool_meta
from mcp_server.utils.responses import dumps, make_auth_error, make_perm_error
from apps.common.services.media_service import get_max_single_image_bytes

logger = logging.getLogger("mcp_server.upload_tools")


def register_upload_tools(server: MCPServer) -> None:
    @server.tool(
        name="django_create_upload_session",
        description=(
            "【创建图片上传会话（零 Token 推荐方案）】签发一个短期上传票据，返回可直接在浏览器打开的 upload_url 与相对路径 upload_path。"
            "适用于高清原图、批量真题切图、或 Gemini 网页端打包好的 .zip 切图包（远优于传输超长 Base64）。"
            "用户点开 upload_url 即可拖拽多张图片或 .zip 压缩包自动分批上传；本地 IDE/脚本也可直接向 upload_url 或 POST /uploads 发送 multipart/form-data。"
            "上传完成后调用 django_inspect_upload_session 获取极短的 upload://<ticket>/<file_id> 引用，"
            "再将该引用传入 django_intake_mistake、django_intake_exam_paper、django_set_question_answer 或 django_mutate 即可原子绑定落盘。"
            "票据仅归当前用户消费，不暴露长期凭证。"
        ),
        **tool_meta("创建图片上传会话"),
    )
    async def django_create_upload_session(
        purpose: str = "general",
        note: Optional[str] = None,
        ttl_minutes: int = 30,
        token: TokenParam = None,
    ) -> str:
        base_url = (
            current_public_base_url.get()
            or os.environ.get("MCP_PUBLIC_BASE_URL", "")
            or ""
        ).strip().rstrip("/")

        def _sync():
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)

                allowed, perm_msg = user_can_upload_media(user)
                if not allowed:
                    return make_perm_error(perm_msg)

                clamped_min = max(MIN_TTL_MINUTES, min(MAX_TTL_MINUTES, int(ttl_minutes or 30)))
                session = upload_store.create_session(
                    user_id=user.id,
                    username=user.username,
                    purpose=purpose,
                    note=note or "",
                    ttl_seconds=clamped_min * 60,
                )
                upload_path = f"/uploads/{session.ticket_id}"
                upload_url = f"{base_url}{upload_path}" if base_url else upload_path
                logger.info(
                    "创建图片上传会话 user=%s ticket=%s purpose=%s ttl=%sm",
                    user.username,
                    session.ticket_id[:8],
                    session.purpose,
                    clamped_min,
                )
                return dumps(
                    {
                        "success": True,
                        "ticket_id": session.ticket_id,
                        "upload_path": upload_path,
                        "upload_url": upload_url,
                        "expires_in_seconds": clamped_min * 60,
                        "limits": {
                            "max_files": MAX_FILES_PER_SESSION,
                            "max_single_mb": round(get_max_single_image_bytes() / (1024 * 1024), 1),
                            "max_total_mb": round(MAX_TOTAL_BYTES_PER_SESSION / (1024 * 1024), 1),
                            "supports_zip": True,
                        },
                        "usage_hint": (
                            "请把 upload_url 发给用户，让其拖拽图片或 .zip 切图包上传；"
                            "用户确认传完后调用 django_inspect_upload_session(ticket_id) 获取每张图的 media_ref (upload://...)，"
                            "再传入录题或修改工具完成绑定。"
                        ),
                    }
                )
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)

    @server.tool(
        name="django_inspect_upload_session",
        description=(
            "【查询已上传图片清单】根据 ticket_id 查看当前上传会话中已成功接收的所有图片，"
            "返回每张图片的原始文件名 (filename)、宽高、大小及短引用 media_ref（形如 upload://<ticket_id>/<file_id>）。"
            "仅票据创建者本人或超级管理员可查看。拿到 media_ref 后可直接传给录错题、录真题、写答案或 django_mutate 工具。"
        ),
        **tool_meta("查询已上传图片清单", read_only=True),
    )
    async def django_inspect_upload_session(
        ticket_id: UploadTicketParam,
        token: TokenParam = None,
    ) -> str:
        def _sync():
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)

                session = upload_store.get_session(ticket_id, allow_expired=True)
                if session is None:
                    return dumps(
                        {
                            "success": False,
                            "error": f"上传票据 '{ticket_id}' 不存在或已被清理，请重新调用 django_create_upload_session。",
                        }
                    )

                if not user.is_superuser and session.user_id != user.id:
                    return make_perm_error(
                        f"【安全越权拦截】用户 '{user.username}' 无权查看属于其他用户的上传会话。"
                    )

                return dumps(format_session_summary(session))
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)
