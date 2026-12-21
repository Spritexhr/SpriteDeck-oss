# -*- coding: utf-8 -*-
"""
MCP 回收站工具。

误删后用这两个工具查看和按原主键恢复，不要靠新建一条记录来补救。
不提供永久清除：避免同一次操作把回收站再清掉。过期批次在列表时自动清理。
"""
import asyncio

from django.db import close_old_connections
from mcp.server.mcpserver import MCPServer

from apps.common.services.recycle_service import RecycleError, list_recycle_batches, restore_batch
from mcp_server.auth import auth_manager
from mcp_server.protocol import TokenParam, tool_meta
from mcp_server.utils.responses import dumps, make_auth_error


def register_recycle_tools(server: MCPServer) -> None:
    @server.tool(
        name="django_recycle_list",
        description=(
            "【回收站列表】查看最近被物理删除、尚未过期的批次摘要。"
            "普通账号只能看到自己作为操作者删除的批次，看不到管理员或其他人删除的批次。"
            "只返回批次号、模型、原主键、摘要、操作者和时间，不返回快照正文。"
            "误删后先调用本工具找到 batch_id，再调用 django_recycle_restore 恢复。"
            "不要通过新建记录来补救误删。"
        ),
        **tool_meta("查看回收站", read_only=True),
    )
    async def django_recycle_list(
        limit: int = 10,
        offset: int = 0,
        token: TokenParam = None,
    ) -> str:
        def _sync():
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)
                payload = list_recycle_batches(user, limit=limit, offset=offset)
                return dumps(payload)
            except Exception as exc:
                return dumps(
                    {"success": False, "error": f"{type(exc).__name__}: {exc}"},
                )
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)

    @server.tool(
        name="django_recycle_restore",
        description=(
            "【回收站恢复】按 batch_id 把一整批误删数据按原主键插回去。"
            "可见范围与 django_recycle_list 相同：非超级管理员只能恢复自己删除的批次。"
            "别人删除的批次会返回明确错误，并且不会写入。"
            "原主键已被占用、外键目标已不存在或唯一约束冲突时，整批不会写入。"
            "恢复成功后再调用 django_get_detail 或 django_query 核对。"
            "不要通过新建记录来补救误删。本工具不能永久清除回收站。"
        ),
        **tool_meta("恢复误删记录", destructive=True),
    )
    async def django_recycle_restore(
        batch_id: int,
        token: TokenParam = None,
    ) -> str:
        def _sync():
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)
                try:
                    batch_pk = int(batch_id)
                except (TypeError, ValueError):
                    return dumps(
                        {"success": False, "error": "batch_id 必须是整数"},
                    )
                try:
                    payload = restore_batch(batch_pk, user)
                except RecycleError as exc:
                    return dumps(
                        {"success": False, "error": str(exc)},
                    )
                return dumps(payload)
            except Exception as exc:
                return dumps(
                    {"success": False, "error": f"{type(exc).__name__}: {exc}"},
                )
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)
