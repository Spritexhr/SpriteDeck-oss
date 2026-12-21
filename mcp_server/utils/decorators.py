# -*- coding: utf-8 -*-
"""
统一 MCP 异步工具执行器与数据库连接生命周期管理器
提供自动鉴权、线程隔离与安全的 close_old_connections 生命周期托管
"""
import asyncio
import functools
import inspect
import logging
from typing import Any, Callable, Optional
from django.db import close_old_connections

from mcp_server.auth import auth_manager
from mcp_server.utils.responses import dumps, make_auth_error, make_perm_error
from mcp_server.utils.serialization import get_model_cls

logger = logging.getLogger("mcp_server.tools")


def db_sync_tool(
    action: Optional[str] = None,        # 'add', 'change', 'delete', 'view'
    target_model: Optional[str] = None,  # 目标模型类名
    admin_only: bool = False,            # 仅限超级管理员
    require_user: bool = True,           # 是否强制要求合法身份
):
    """
    统一的 Django MCP 异步工具执行器：
    1. 自动派发至工作线程池 (asyncio.to_thread)；
    2. 严格在同一个工作线程内执行完整的 close_old_connections 生命周期；
    3. 自动化装配 Token 校验、超级管理员限制与模型级权限拦截；
    4. 消除各工具中的内联 _sync 样板代码与重复异常处理。
    """
    def decorator(fn: Callable) -> Callable:
        sig = inspect.signature(fn)
        accepts_user = "user" in sig.parameters

        @functools.wraps(fn)
        async def wrapper(*args, **kwargs) -> Any:
            token = kwargs.get("token")

            def _sync_worker():
                close_old_connections()
                try:
                    user = None
                    if require_user or admin_only or target_model:
                        user, err = auth_manager.get_current_user(token)
                        if not user:
                            return make_auth_error(err)
                        if admin_only and not user.is_superuser:
                            return make_perm_error(
                                f"【权限拒绝】此操作具备全库敏感权限，仅限系统超级管理员使用，当前用户: '{user.username}'"
                            )
                        if target_model and action:
                            model_cls = get_model_cls(target_model)
                            if not model_cls:
                                return dumps(
                                    {"success": False, "error": f"未找到指定模型 '{target_model}'"},
                                )
                            allowed, perm_msg = auth_manager.check_model_perm(user, model_cls, action)
                            if not allowed:
                                return make_perm_error(perm_msg)

                    call_kwargs = dict(kwargs)
                    if accepts_user:
                        call_kwargs["user"] = user

                    return fn(*args, **call_kwargs)
                except Exception as e:
                    logger.exception(f"MCP 工具 [{fn.__name__}] 执行异常: {e}")
                    return dumps(
                        {
                            "success": False,
                            "error": f"系统内部异常: {str(e)}",
                            "error_type": type(e).__name__,
                        },
                    )
                finally:
                    close_old_connections()

            return await asyncio.to_thread(_sync_worker)

        return wrapper

    return decorator
