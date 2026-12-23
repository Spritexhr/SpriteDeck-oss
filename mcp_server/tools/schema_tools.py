# -*- coding: utf-8 -*-
"""
MCP 数据模型元数据工具
提供模型清单列举与字段结构探查功能
"""
import asyncio

from django.db import close_old_connections
from mcp.server.mcpserver import MCPServer

from mcp_server.auth import auth_manager
from mcp_server.config import CORE_MODELS
from mcp_server.protocol import TokenParam, tool_meta
from mcp_server.utils.responses import make_auth_error, make_perm_error
from mcp_server.utils.serialization import get_model_cls


def register_schema_tools(server: MCPServer) -> None:
    @server.tool(
        name="django_list_models",
        description=(
            "列出当前用户有权访问的核心业务模型、中文名称和记录条数。"
            "无权访问的模型不出现。凭证来自连接头。"
        ),
        **tool_meta("列出数据模型", read_only=True),
    )
    async def django_list_models(token: TokenParam = None) -> str:
        def _sync():
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)

                accessible_models = auth_manager.get_user_accessible_models(user, CORE_MODELS)
                if not accessible_models:
                    return f"【轻灵题库 SpriteDeck 模型清单】当前用户 '{user.username}' 暂无任何核心模型的访问权限，请联系管理员分配角色。"

                lines = [f"【轻灵题库 SpriteDeck 核心业务模型清单 (用户: {user.username})】"]
                for name, model in accessible_models.items():
                    try:
                        if not user.is_superuser:
                            if name in ("MistakeRecord", "StudyDailyLog", "SubjectSpark"):
                                count = model.objects.filter(user=user).count()
                            elif name in ("MindMap", "MistakeSource"):
                                from django.db.models import Q
                                count = model.objects.filter(Q(user=user) | Q(user__isnull=True)).count()
                            else:
                                # 真题库与公共课程体系按全量计数，created_by 只标记录入人
                                count = model.objects.count()
                        else:
                            count = model.objects.count()

                        verbose = getattr(model._meta, "verbose_name", name)
                        lines.append(f"- {name} ({verbose}): {count} 条记录")
                    except Exception as e:
                        lines.append(f"- {name}: 统计异常 ({e})")
                return "\n".join(lines)
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)

    @server.tool(
        name="django_describe_model",
        description=(
            "查看某个模型的字段名、类型、是否必填、关联和枚举取值。"
            "在过滤、查询或修改该模型之前调用。"
        ),
        **tool_meta("查看模型字段", read_only=True),
    )
    async def django_describe_model(model_name: str, token: TokenParam = None) -> str:
        def _sync():
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)

                model = get_model_cls(model_name)
                if not model:
                    return f"错误: 未找到模型 '{model_name}'。可先调用 django_list_models 查看可用模型。"

                accessible = auth_manager.get_user_accessible_models(user, {model.__name__: model})
                if not accessible:
                    return make_perm_error(
                        f"【权限拒绝】用户 '{user.username}' 缺少对模型 '{model.__name__}' 的访问权限。"
                    )

                opts = model._meta
                fields_desc = []
                for f in opts.fields:
                    extra = []
                    if f.primary_key:
                        extra.append("PK")
                    if f.null or f.blank:
                        extra.append("可选")
                    if f.is_relation and f.related_model:
                        extra.append(f"关联->{f.related_model.__name__}")
                    if f.choices:
                        choice_keys = [str(c[0]) for c in f.choices[:6]]
                        extra.append(f"选项:[{','.join(choice_keys)}]")

                    extra_str = f" ({'; '.join(extra)})" if extra else ""
                    verbose = f.verbose_name if f.verbose_name else f.name
                    fields_desc.append(
                        f"  * {f.name} [{f.get_internal_type()}]: {verbose}{extra_str}"
                    )

                for f in opts.many_to_many:
                    rel = f.related_model.__name__ if f.related_model else "Unknown"
                    fields_desc.append(
                        f"  * {f.name} [ManyToManyField]: {f.verbose_name} (多对多关联->{rel})"
                    )

                return f"模型: {model.__name__} ({opts.verbose_name})\n" + "\n".join(fields_desc)
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)
