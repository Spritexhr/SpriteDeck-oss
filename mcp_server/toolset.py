# -*- coding: utf-8 -*-
"""
Django MCP 声明式工具集 (Toolset) 核心架构模块
借鉴 django-mcp-server 的面向对象与声明式设计理念，结合 knowledge_db 现有的低 Token 与高安全特性。

核心特性：
1. BaseToolset 基类：支持声明式定义工具方法，统一权限守卫、数据库连接安全与异常隔离；
2. safe_db_context：自动管理 close_old_connections()，避免异步事件循环或长连接中的连接挂死；
3. ToolMetadata：结构化记录工具签名、参数模型、所需权限与说明，供 mcp_inspect 自动化探测。
"""
import asyncio
import functools
import inspect
import json
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Type, get_type_hints

from django.db import close_old_connections
from django.db.models import Model
from mcp.server.mcpserver import MCPServer

from mcp_server.auth import auth_manager
from mcp_server.utils.responses import make_auth_error, make_perm_error
from mcp_server.utils.serialization import CompactJSONEncoder, get_model_cls

logger = logging.getLogger("mcp_toolset")


@dataclass
class ToolArgumentSpec:
    """工具参数元数据定义"""
    name: str
    type_name: str
    required: bool
    default: Any = None
    description: str = ""


@dataclass
class ToolMetadata:
    """MCP 工具元数据结构（供管理命令 inspect 与安全审计使用）"""
    name: str
    description: str
    handler: Callable
    required_perm: Optional[str] = None
    target_model: Optional[str] = None
    arguments: List[ToolArgumentSpec] = field(default_factory=list)
    is_admin_only: bool = False
    tags: List[str] = field(default_factory=list)


# 全局工具元数据注册表
TOOL_REGISTRY: Dict[str, ToolMetadata] = {}


def mcp_tool(
    name: Optional[str] = None,
    description: str = "",
    required_perm: Optional[str] = None,
    target_model: Optional[str] = None,
    is_admin_only: bool = False,
    tags: Optional[List[str]] = None,
):
    """
    声明式 MCP 工具方法装饰器：
    标注方法的工具名称、描述、所需权限以及目标模型，用于自动生成元数据并在 Toolset 中批量导出。
    """
    def decorator(fn: Callable):
        tool_name = name or fn.__name__
        tool_desc = (description or fn.__doc__ or "").strip()
        setattr(fn, "_is_mcp_tool", True)
        setattr(fn, "_mcp_tool_name", tool_name)
        setattr(fn, "_mcp_tool_desc", tool_desc)
        setattr(fn, "_mcp_required_perm", required_perm)
        setattr(fn, "_mcp_target_model", target_model)
        setattr(fn, "_mcp_is_admin_only", is_admin_only)
        setattr(fn, "_mcp_tags", tags or [])
        return fn
    return decorator


class BaseToolset:
    """
    声明式 MCP 工具集抽象基类。
    继承此类并在子类中通过 @mcp_tool 装饰方法，即可自动归集、生成元数据并统一注入安全守卫。
    """

    def __init__(self, server: Optional[MCPServer] = None):
        self.server = server

    @classmethod
    def get_tool_methods(cls) -> List[Callable]:
        """获取当前 Toolset 类中所有声明为 MCP 工具的方法"""
        tools = []
        for attr_name in dir(cls):
            if attr_name.startswith("_"):
                continue
            val = getattr(cls, attr_name)
            if callable(val) and getattr(val, "_is_mcp_tool", False):
                tools.append(val)
        return tools

    def register(self, server: MCPServer) -> None:
        """将当前 Toolset 中声明的所有工具注册到指定的 MCPServer 实例上"""
        self.server = server
        for fn in self.get_tool_methods():
            tool_name = getattr(fn, "_mcp_tool_name")
            tool_desc = getattr(fn, "_mcp_tool_desc")
            bound_fn = getattr(self, fn.__name__)

            # 解析参数签名
            arg_specs = self._parse_arg_specs(bound_fn)

            # 记录到全局元数据表
            TOOL_REGISTRY[tool_name] = ToolMetadata(
                name=tool_name,
                description=tool_desc,
                handler=bound_fn,
                required_perm=getattr(fn, "_mcp_required_perm"),
                target_model=getattr(fn, "_mcp_target_model"),
                is_admin_only=getattr(fn, "_mcp_is_admin_only"),
                arguments=arg_specs,
                tags=getattr(fn, "_mcp_tags"),
            )

            # 注册到 MCPServer
            server.tool(name=tool_name, description=tool_desc)(bound_fn)
            logger.debug(f"已成功注册声明式 MCP 工具: {tool_name}")

    @staticmethod
    def _parse_arg_specs(fn: Callable) -> List[ToolArgumentSpec]:
        """提取可调用对象的参数列表及类型"""
        sig = inspect.signature(fn)
        specs = []
        for param_name, param in sig.parameters.items():
            if param_name in ("self", "cls"):
                continue
            is_req = param.default is inspect.Parameter.empty
            type_str = str(param.annotation) if param.annotation is not inspect.Parameter.empty else "Any"
            type_str = type_str.replace("typing.", "").replace("Optional[", "").rstrip("]")
            specs.append(
                ToolArgumentSpec(
                    name=param_name,
                    type_name=type_str,
                    required=is_req,
                    default=None if is_req else param.default,
                )
            )
        return specs


def execute_safely(
    sync_func: Callable,
    token: Optional[str] = None,
    require_user: bool = True,
    target_model: Optional[str] = None,
    required_action: Optional[str] = None,
    admin_only: bool = False,
) -> Any:
    """
    通用安全同步执行器：
    统一封装数据库连接保护、身份校验、模型级权限守卫与异常捕获。
    """
    close_old_connections()
    try:
        user = None
        if require_user or admin_only or target_model:
            user, err = auth_manager.get_current_user(token)
            if not user:
                return make_auth_error(err)

            if admin_only and not user.is_superuser:
                return make_perm_error(f"【越权拦截】操作仅限超级管理员 (is_superuser=True) 执行，当前用户: {user.username}")

            if target_model and required_action:
                model_cls = get_model_cls(target_model)
                if not model_cls:
                    return f"错误: 找不到模型 '{target_model}'"
                allowed, perm_msg = auth_manager.check_model_perm(user, model_cls, required_action)
                if not allowed:
                    return make_perm_error(perm_msg)

        # 执行业务逻辑
        return sync_func(user)
    except Exception as e:
        logger.exception(f"MCP 工具执行异常: {e}")
        return json.dumps(
            {"success": False, "error": f"系统内部异常: {str(e)}", "error_type": type(e).__name__},
            ensure_ascii=False,
            cls=CompactJSONEncoder,
        )
    finally:
        close_old_connections()


async def execute_safely_async(sync_func: Callable, **kwargs) -> Any:
    """在独立的后台线程中安全执行同步逻辑，避免阻塞 Uvicorn 异步事件循环"""
    return await asyncio.to_thread(functools.partial(execute_safely, sync_func, **kwargs))
