# -*- coding: utf-8 -*-
"""
MCP 数据查询与详情提取工具
提供安全分页投影查询、单条完整详情拉取，以及借鉴 django-mcp-server 设计的安全聚合与全文检索增强功能。

【P0 特性】
1. 异步安全执行 (asyncio.to_thread)，避免同步 Django ORM 操作阻塞 uvicorn 异步事件循环；
2. 支持安全聚合语法 aggregates={"avg_score": "avg:score", "total": "count:id"}，无需超级管理员 eval 权限；
3. 支持多文本字段模糊全文检索 (search="...")；
4. 严格行级多租户数据隔离（非超管只能查询属于自己的错题/打卡记录）。
"""
import asyncio
import logging
from typing import Any, Dict, List, Optional
from django.db import close_old_connections
from django.db.models import Avg, CharField, Count, Max, Min, Q, Sum, TextField
from mcp.server.mcpserver import MCPServer

from mcp_server.auth import auth_manager
from mcp_server.protocol import QueryFilters, QueryLimit, TokenParam, tool_meta
from mcp_server.toolset import TOOL_REGISTRY, ToolArgumentSpec, ToolMetadata
from mcp_server.utils.responses import dumps, make_auth_error, make_perm_error
from mcp_server.utils.serialization import (
    get_model_cls,
    serialize_model_instance,
)
from apps.questions.paper_assignment import normalize_exam_question_filters

logger = logging.getLogger("mcp_query")


def parse_safe_aggregations(model_cls, aggregates_spec: Dict[str, str]) -> Dict[str, Any]:
    """
    安全解析聚合表达式，防止任意代码执行或非法字段注入。
    语法格式: {"alias": "operator:field"}
    支持的操作符: count, sum, avg, min, max
    """
    valid_ops = {
        "count": Count,
        "sum": Sum,
        "avg": Avg,
        "min": Min,
        "max": Max,
    }
    model_field_names = {f.name for f in model_cls._meta.get_fields() if hasattr(f, "name")}
    django_aggregations = {}

    for alias, expr in aggregates_spec.items():
        if not isinstance(expr, str) or ":" not in expr:
            continue
        op_name, field_name = expr.split(":", 1)
        op_name = op_name.strip().lower()
        field_name = field_name.strip()

        if op_name not in valid_ops:
            continue

        # 检查字段合法性
        if field_name != "*" and field_name not in model_field_names:
            continue

        agg_class = valid_ops[op_name]
        if field_name == "*":
            django_aggregations[alias] = Count("pk")
        else:
            django_aggregations[alias] = agg_class(field_name)

    return django_aggregations


def register_query_tools(server: MCPServer) -> None:
    """注册查询工具至 MCPServer 并录入全局工具元数据中心"""

    @server.tool(
        name="django_query",
        description=(
            "对指定模型做过滤、全文搜索和轻量聚合。日常查题用本工具。"
            "真题认一张卷时，filters 传 paper_category 与 paper_sequence，"
            "例如 {\"subject__name\": \"考研政治\", \"paper_category\": \"政治真题\", \"paper_sequence\": \"2026\"}。"
            "科目加 year 会被拒绝。其他模型仍可用 mastery_level__lte 这类字段查找。"
            "search 跨文本字段模糊检索；"
            "aggregates 形如 {'avg_mastery': 'avg:mastery_level', 'total': 'count:id'}；"
            "默认 limit=5，最大 20；长文本截成摘要。需要全文时再调 django_get_detail。"
        ),
        **tool_meta("查询记录", read_only=True),
    )
    async def django_query(
        model_name: str,
        filters: QueryFilters = None,
        search: Optional[str] = None,
        aggregates: Optional[Dict[str, str]] = None,
        fields: Optional[List[str]] = None,
        order_by: Optional[List[str]] = None,
        limit: QueryLimit = 5,
        offset: int = 0,
        truncate_len: int = 80,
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

                _limit = min(max(1, limit), 20)
                _offset = max(0, offset)

                qs = model.objects.all()

                # 租户行级数据隔离：非超管用户只允许查看属于自己的私有数据（或公开卡带 / 公共系统模板）
                if not user.is_superuser:
                    opts = model._meta
                    field_names = [f.name for f in opts.fields]
                    if model.__name__ == "Cartridge":
                        qs = qs.filter(Q(owner=user) | Q(visibility="PUBLIC"))
                    elif model.__name__ == "CartridgeShareCode":
                        qs = qs.filter(cartridge__owner=user)
                    elif model.__name__ == "CartridgeRelease":
                        qs = qs.filter(Q(cartridge__owner=user) | Q(cartridge__visibility="PUBLIC"))
                    elif model.__name__ == "UserCartridgeInstall":
                        qs = qs.filter(user=user)
                    elif "owner" in field_names:
                        qs = qs.filter(owner=user)
                    elif "user" in field_names:
                        if model.__name__ in ("MindMap", "MistakeSource"):
                            qs = qs.filter(Q(user=user) | Q(user__isnull=True))
                        else:
                            qs = qs.filter(user=user)
                    elif "subject" in field_names:
                        qs = qs.filter(subject__owner=user)
                    elif "chapter" in field_names:
                        qs = qs.filter(chapter__subject__owner=user)

                # 全文检索增强（类似 django-mcp-server $text 搜索）
                if search and isinstance(search, str) and search.strip():
                    search_kw = search.strip()
                    search_fields = [
                        f.name for f in model._meta.get_fields()
                        if isinstance(f, (CharField, TextField)) and f.concrete and not f.is_relation
                    ]
                    if search_fields:
                        search_q = Q()
                        for sf in search_fields:
                            search_q |= Q(**{f"{sf}__icontains": search_kw})
                        qs = qs.filter(search_q)

                # 过滤结果用新变量承接。原地赋值会把 filters 变成局部变量，
                # 未传 filters 时在判断处触发 UnboundLocalError，客户端只能看到笼统的工具失败。
                active_filters = filters
                if active_filters:
                    try:
                        active_filters, paper_error = normalize_exam_question_filters(model, active_filters)
                        if paper_error:
                            return paper_error
                        # 若非超管在 filters 中企图跨用户过滤，强制覆盖为当前用户
                        if not user.is_superuser and "user" in active_filters:
                            active_filters["user"] = user
                        if not user.is_superuser and "user_id" in active_filters:
                            active_filters["user_id"] = user.id
                        if not user.is_superuser and model.__name__ != "Cartridge":
                            field_names_filter = {f.name for f in model._meta.fields}
                            if "owner" in field_names_filter and "owner" in active_filters:
                                active_filters["owner"] = user
                            if "owner" in field_names_filter and "owner_id" in active_filters:
                                active_filters["owner_id"] = user.id
                        qs = qs.filter(**active_filters)
                    except Exception as e:
                        return f"过滤参数错误: {e}"

                total_count = qs.count()

                # 处理安全聚合计算 (借鉴 django-mcp-server pipeline 统计思想)
                agg_results = None
                if aggregates and isinstance(aggregates, dict):
                    django_aggs = parse_safe_aggregations(model, aggregates)
                    if django_aggs:
                        try:
                            agg_results = qs.aggregate(**django_aggs)
                        except Exception as e:
                            logger.warning(f"聚合执行异常: {e}")
                            agg_results = {"error": str(e)}

                if order_by:
                    try:
                        qs = qs.order_by(*order_by)
                    except Exception:
                        pass

                items = list(qs[_offset : _offset + _limit])
                serialized = [
                    serialize_model_instance(
                        item, fields=fields, truncate_len=truncate_len, full=False
                    )
                    for item in items
                ]

                payload = {
                    "model": model.__name__,
                    "total": total_count,
                    "offset": _offset,
                    "limit": _limit,
                    "returned": len(serialized),
                    "records": serialized,
                }
                if agg_results is not None:
                    payload["aggregates"] = agg_results

                return dumps(payload)
            except Exception as exc:
                logger.exception("django_query 执行失败 model=%s", model_name)
                return f"错误: 查询失败: {type(exc).__name__}: {exc}"
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)

    @server.tool(
        name="django_get_detail",
        description=(
            "按主键读取一条记录的完整字段，包含题干、公式、解析和图片路径，不做摘要截断。"
            "只在已经确定要看哪一道题时调用。"
        ),
        **tool_meta("读取单条记录", read_only=True),
    )
    async def django_get_detail(
        model_name: str,
        id: int,
        fields: Optional[List[str]] = None,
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
                    item = model.objects.get(pk=id)
                except model.DoesNotExist:
                    return f"错误: 模型 '{model.__name__}' 中不存在 ID 为 {id} 的记录"

                # 租户行级安全防线：非超级管理员严禁提取属于他人的私有数据（公开卡带允许查看）
                if not user.is_superuser:
                    opts = model._meta
                    field_names = [f.name for f in opts.fields]
                    if model.__name__ == "Cartridge":
                        if item.owner_id != user.id and item.visibility != "PUBLIC":
                            return f"【安全越权拦截】用户 '{user.username}' 无权查看属于其他用户的 {opts.verbose_name} (ID: {id})"
                    elif model.__name__ == "CartridgeShareCode":
                        if item.cartridge.owner_id != user.id:
                            return f"【安全越权拦截】用户 '{user.username}' 无权查看属于其他用户的 {opts.verbose_name} (ID: {id})"
                    elif model.__name__ == "CartridgeRelease":
                        if item.cartridge.owner_id != user.id and item.cartridge.visibility != "PUBLIC":
                            return f"【安全越权拦截】用户 '{user.username}' 无权查看属于其他用户的 {opts.verbose_name} (ID: {id})"
                    elif "owner" in field_names:
                        if getattr(item, "owner_id", None) != user.id:
                            return f"【安全越权拦截】用户 '{user.username}' 无权查看不属于您的 {opts.verbose_name} (ID: {id})"
                    elif "user" in field_names:
                        owner = getattr(item, "user", None)
                        if model.__name__ in ("MindMap", "MistakeSource"):
                            if owner is not None and owner.id != user.id:
                                return f"【安全越权拦截】用户 '{user.username}' 无权查看属于其他用户的 {opts.verbose_name} (ID: {id})"
                        else:
                            if owner is None or owner.id != user.id:
                                return f"【安全越权拦截】用户 '{user.username}' 无权查看不属于您的 {opts.verbose_name} (ID: {id})"
                    elif "subject" in field_names:
                        subj_obj = getattr(item, "subject", None)
                        if subj_obj is None or getattr(subj_obj, "owner_id", None) != user.id:
                            return f"【安全越权拦截】用户 '{user.username}' 无权查看不属于您的 {opts.verbose_name} (ID: {id})"
                    elif "chapter" in field_names:
                        chap_obj = getattr(item, "chapter", None)
                        subj_obj = getattr(chap_obj, "subject", None) if chap_obj is not None else None
                        if subj_obj is None or getattr(subj_obj, "owner_id", None) != user.id:
                            return f"【安全越权拦截】用户 '{user.username}' 无权查看不属于您的 {opts.verbose_name} (ID: {id})"
                    elif "created_by" in field_names and model.__name__ != "ExamQuestion":
                        owner = getattr(item, "created_by", None)
                        if owner is not None and owner.id != user.id:
                            return f"【安全越权拦截】用户 '{user.username}' 无权查看属于其他用户的 {opts.verbose_name} (ID: {id})"

                res = serialize_model_instance(item, fields=fields, full=True)
                return dumps(res)
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)

    # 注册到全局元数据中心
    TOOL_REGISTRY["django_query"] = ToolMetadata(
        name="django_query",
        description="【低Token安全分页查询与聚合】安全过滤、字段投影、全文检索与安全统计聚合",
        handler=django_query,
        required_perm="<app>.view_<model>",
        arguments=[
            ToolArgumentSpec("model_name", "str", True, description="目标模型名称"),
            ToolArgumentSpec("filters", "Dict[str, Any]", False, None, description="Django ORM 过滤条件"),
            ToolArgumentSpec("search", "str", False, None, description="文本字段跨字段全文检索关键词"),
            ToolArgumentSpec("aggregates", "Dict[str, str]", False, None, description="安全统计聚合字典"),
            ToolArgumentSpec("fields", "List[str]", False, None, description="投影字段白名单"),
            ToolArgumentSpec("order_by", "List[str]", False, None, description="排序字段"),
            ToolArgumentSpec("limit", "int", False, 5, description="分页条数 (1-20)"),
            ToolArgumentSpec("offset", "int", False, 0, description="分页偏移量"),
            ToolArgumentSpec("truncate_len", "int", False, 80, description="长文本截断长度"),
            ToolArgumentSpec("token", "str", False, None, description="留空。凭证已在连接的 Authorization 头里。"),
        ],
        tags=["query", "read", "aggregate", "search"],
    )

    TOOL_REGISTRY["django_get_detail"] = ToolMetadata(
        name="django_get_detail",
        description="【单题全量提取】获取单条记录的完整字段内容（无截断）",
        handler=django_get_detail,
        required_perm="<app>.view_<model>",
        arguments=[
            ToolArgumentSpec("model_name", "str", True, description="目标模型名称"),
            ToolArgumentSpec("id", "int", True, description="记录主键 ID"),
            ToolArgumentSpec("fields", "List[str]", False, None, description="指定提取字段（可选）"),
            ToolArgumentSpec("token", "str", False, None, description="留空。凭证已在连接的 Authorization 头里。"),
        ],
        tags=["query", "read", "detail"],
    )
