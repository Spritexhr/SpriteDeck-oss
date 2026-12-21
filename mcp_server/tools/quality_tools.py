# -*- coding: utf-8 -*-
"""
MCP 排版与公式质量检测工具
提供针对题目/错题长文本与 LaTeX 语法的静态合规性扫描

【P0 修复】所有工具函数均已包装为异步执行 (asyncio.to_thread)，
避免同步 Django ORM 操作阻塞 uvicorn 异步事件循环导致 SSE 超时。
"""
import asyncio
from django.db import close_old_connections
from mcp.server.mcpserver import MCPServer

from mcp_server.auth import auth_manager
from mcp_server.protocol import TokenParam, tool_meta
from mcp_server.utils.responses import dumps, make_auth_error, make_perm_error
from mcp_server.utils.serialization import get_model_cls
from mcp_server.utils.validators import inspect_latex_quality, inspect_mindmap_latex_quality


def register_quality_tools(server: MCPServer) -> None:
    @server.tool(
        name="django_check_quality",
        description=(
            "【排版质量检测】检测指定题目、错题或思维导图（MindMap）的 LaTeX 公式、裸公式、括号与下划线排版规范，输出待修复项。"
            "要求当前用户具备目标模型的查看权限。"
        ),
        **tool_meta("检查排版", read_only=True),
    )
    async def django_check_quality(
        model_name: str,
        id: int,
        token: TokenParam = None,
    ) -> str:
        def _sync():
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)

                model = get_model_cls(model_name)
                if not model:
                    return f"错误: 未找到模型 '{model_name}'"

                allowed, perm_msg = auth_manager.check_model_perm(user, model, "view")
                if not allowed:
                    return make_perm_error(perm_msg)

                try:
                    instance = model.objects.get(pk=id)
                except model.DoesNotExist:
                    return f"错误: 未找到 ID 为 {id} 的 {model.__name__} 记录"

                # 思维导图专属全树公式与裸写伪 LaTeX 质检
                if model.__name__ == "MindMap":
                    if not getattr(user, "is_superuser", False):
                        owner_id = getattr(instance, "user_id", None)
                        if owner_id is not None and owner_id != getattr(user, "id", None):
                            return make_perm_error(f"无权查看属于其他用户的思维导图 (ID={id})")

                    node_findings = inspect_mindmap_latex_quality(getattr(instance, "structure_data", None))
                    if not node_findings:
                        return dumps(
                            {
                                "status": "PASS",
                                "model": model.__name__,
                                "id": id,
                                "message": "思维导图全树 LaTeX 公式排版规范检查通过，无裸公式或语法缺陷。",
                            },
                        )
                    return dumps(
                        {
                            "status": "WARN",
                            "model": model.__name__,
                            "id": id,
                            "issues_count": sum(len(item["issues"]) for item in node_findings),
                            "nodes_affected": len(node_findings),
                            "node_issues": node_findings,
                            "suggestion": "请将裸公式改写为规范 $...$ / 居中块级 $$...$$，再调用 django_mindmap_manage(action='update') 原地自愈。",
                        },
                    )

                all_issues = {}
                fields_to_check = [
                    "content",
                    "answer",
                    "analysis",
                    "trap_analysis",
                    "solution_breakthrough",
                    "pitfall_warning",
                    "reason",
                ]
                for f in fields_to_check:
                    if hasattr(instance, f):
                        val = getattr(instance, f)
                        if isinstance(val, str) and val.strip():
                            field_issues = inspect_latex_quality(val)
                            if field_issues:
                                all_issues[f] = field_issues

                if not all_issues:
                    return dumps(
                        {"status": "PASS", "model": model.__name__, "id": id, "message": "排版规范检查通过，无语法缺陷。"},
                    )

                return dumps(
                    {
                        "status": "WARN",
                        "model": model.__name__,
                        "id": id,
                        "issues_count": sum(len(v) for v in all_issues.values()),
                        "issues": all_issues,
                        "suggestion": "请调用 django_mutate 原地自愈修复这些字段后再继续流程。",
                    },
                )
            finally:
                close_old_connections()
        return await asyncio.to_thread(_sync)
