# -*- coding: utf-8 -*-
"""
MCP 思维导图与考点脉络树工具
提供导图调阅、生成、更新、删除及错题节点关联挂载
"""
import asyncio
from typing import Any, Dict, List, Optional
from django.db import close_old_connections
from mcp.server.mcpserver import MCPServer

from exams.models import MindMap, MistakeRecord
from exams.services.mindmap_service import (
    create_mindmap,
    delete_mindmap,
    get_mindmap_detail,
    get_mindmap_list,
    get_node_mistakes,
    link_mistake_to_kp,
    save_mindmap,
)
from mcp_server.auth import auth_manager
from mcp_server.protocol import MapIdParam, MindmapAction, TokenParam, tool_meta
from mcp_server.utils.responses import dumps, make_auth_error, make_perm_error


def register_mindmap_tools(server: MCPServer) -> None:
    @server.tool(
        name="django_mindmap_get",
        description=(
            "【思维导图调阅】调阅指定思维导图或全景考纲的知识脉络树结构。"
            "节点上的错题若关联真题，摘要带 paper_category 和 paper_sequence，用来区分这一张卷。"
            "不要用科目加年份把政治真题和模拟卷看成同一张卷。"
            "map_id 可以是数字，也可以是系统导图编号，例如 system-4。"
            "要求当前用户具备 MindMap 的查看权限。"
        ),
        **tool_meta("查看思维导图", read_only=True),
    )
    async def django_mindmap_get(
        map_id: MapIdParam = None,
        subject: Optional[str] = None,
        compact: bool = True,
        node_id: Optional[str] = None,
        token: TokenParam = None,
    ) -> str:
        def _sync():
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)

                allowed, perm_msg = auth_manager.check_model_perm(user, MindMap, "view")
                if not allowed:
                    return make_perm_error(perm_msg)

                if not map_id and not subject:
                    res = get_mindmap_list(user=user)
                    return dumps(res)

                res = get_mindmap_detail(
                    map_id=map_id,
                    subject=subject,
                    compact=compact,
                    node_id=node_id,
                    user=user,
                )
                return dumps(res)
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)

    @server.tool(
        name="django_mindmap_manage",
        description=(
            "【思维导图治理】对思维导图进行增删改查及错题关联绑定。"
            "update 的 map_id 接受 django_mindmap_get 返回的系统编号，例如 system-4。"
            "structure_data 用 text 或 data.text 写节点文字；文字为空或 children 不是数组时直接报错，不会存成空文字。"
            "node_mistakes 的 map_id 接受字符串 system-4。节点用导图里的 uid，例如 sch-484、kp-1789；"
            "也可以同时传 node_type。返回的错题与 django_mindmap_get 该节点上显示的是同一批，"
            "摘要包含 paper_category 和 paper_sequence。"
            "严格校验当前用户对 MindMap 与 MistakeRecord 的对应操作权限。"
        ),
        **tool_meta("修改思维导图", destructive=True),
    )
    async def django_mindmap_manage(
        action: MindmapAction,
        map_id: MapIdParam = None,
        title: Optional[str] = None,
        subject: Optional[str] = None,
        init_mode: Optional[str] = None,
        structure_data: Optional[Dict[str, Any]] = None,
        kp_id: Optional[int] = None,
        mistake_id: Optional[int] = None,
        link_action: str = "add",
        node_type: Optional[str] = None,
        node_id: Optional[str] = None,
        mistake_ids: Optional[List[int]] = None,
        token: TokenParam = None,
    ) -> str:
        def _sync():
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)

                act = action.strip().lower()

                # 权限校验
                if act == "create":
                    allowed, perm_msg = auth_manager.check_model_perm(user, MindMap, "add")
                    if not allowed:
                        return make_perm_error(perm_msg)
                elif act in ("save", "update", "link_mistake"):
                    allowed, perm_msg = auth_manager.check_model_perm(user, MindMap, "change")
                    if not allowed:
                        return make_perm_error(perm_msg)
                elif act == "delete":
                    allowed, perm_msg = auth_manager.check_model_perm(user, MindMap, "delete")
                    if not allowed:
                        return make_perm_error(perm_msg)
                elif act == "node_mistakes":
                    allowed_mm, perm_msg_mm = auth_manager.check_model_perm(user, MindMap, "view")
                    if not allowed_mm:
                        return make_perm_error(perm_msg_mm)
                    allowed_mr, perm_msg_mr = auth_manager.check_model_perm(user, MistakeRecord, "view")
                    if not allowed_mr:
                        return make_perm_error(perm_msg_mr)

                if act == "create":
                    if not title:
                        return dumps({"success": False, "error": "create 操作必须提供 title"})
                    res = create_mindmap(
                        title=title,
                        subject_name=subject,
                        init_mode=init_mode or "blank",
                        structure_data=structure_data,
                        user=user,
                    )
                    return dumps(res)

                elif act in ("save", "update"):
                    if not map_id:
                        return dumps({"success": False, "error": f"{act} 操作必须提供 map_id"})
                    res = save_mindmap(
                        map_id=map_id,
                        title=title,
                        structure_data=structure_data,
                        user=user,
                    )
                    return dumps(res)

                elif act == "delete":
                    if not map_id:
                        return dumps({"success": False, "error": "delete 操作必须提供 map_id"})
                    res = delete_mindmap(map_id=map_id, user=user)
                    return dumps(res)

                elif act == "link_mistake":
                    if not kp_id or not mistake_id:
                        return dumps({"success": False, "error": "link_mistake 操作必须提供 kp_id 和 mistake_id"})
                    res = link_mistake_to_kp(kp_id=kp_id, mistake_id=mistake_id, action=link_action)
                    return dumps(res)

                elif act == "node_mistakes":
                    try:
                        res = get_node_mistakes(
                            node_type=node_type or "custom_block",
                            node_id=node_id,
                            mistake_ids=mistake_ids,
                            user=user,
                            map_id=map_id,
                        )
                    except Exception as exc:
                        res = {
                            "success": False,
                            "error": f"节点错题查询失败: {type(exc).__name__}: {exc}",
                        }
                    return dumps(res)

                else:
                    return dumps(
                        {
                            "success": False,
                            "error": f"不支持的操作类型 '{action}'。支持操作: create, save, update, delete, link_mistake, node_mistakes",
                        },
                    )
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)
