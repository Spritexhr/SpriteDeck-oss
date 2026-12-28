# -*- coding: utf-8 -*-
"""
通用请求中间件：支持请求头 Bearer / X-Session-ID 提取 Django Session
让前后端分离/跨域/反代场景下，前端既可使用 Cookie 也可使用请求头 Header 认证
"""
import logging
import re
import threading
import time
import uuid
from importlib import import_module
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.utils.deprecation import MiddlewareMixin

from apps.common.logging_filters import _request_locals


class RequestLogMiddleware(MiddlewareMixin):
    """
    通用请求监控与排障中间件：
    1. 为每个 HTTP 请求分配或继承 trace_id；
    2. 计算请求执行毫秒级耗时；
    3. 在视图执行前刷新已验证的用户上下文；
    4. 记录核心请求与客户端/服务端报错；
    5. 捕获未处理的 500 异常堆栈。
    """
    def process_request(self, request):
        trace_id = request.headers.get("X-Trace-ID") or uuid.uuid4().hex[:8]
        request.trace_id = trace_id

        # 提取真实 IP (支持反代与 Nginx 转发头)
        client_ip = request.META.get("HTTP_X_FORWARDED_FOR")
        if client_ip:
            client_ip = client_ip.split(",")[0].strip()
        else:
            client_ip = request.META.get("REMOTE_ADDR") or "-"

        _request_locals.trace_id = trace_id
        _request_locals.client_ip = client_ip
        _request_locals.user = "anon"
        request._start_time = time.time()

    def process_view(self, request, view_func, view_args, view_kwargs):
        # 视图即将执行，此时前面的身份验证中间件已执行完毕，刷新当前真实用户
        try:
            user = getattr(request, "user", None)
            if user and user.is_authenticated:
                _request_locals.user = user.username
        except Exception:
            _request_locals.user = "anon"

    def process_response(self, request, response):
        try:
            duration = round((time.time() - getattr(request, "_start_time", time.time())) * 1000, 2)
            trace_id = getattr(request, "trace_id", "no_trace")
            response["X-Trace-ID"] = trace_id

            # 确认用户身份
            try:
                user = getattr(request, "user", None)
                if user and user.is_authenticated:
                    _request_locals.user = user.username
            except Exception:
                pass

            status_code = response.status_code
            logged_path = request.get_full_path()
            if request.path.rstrip("/") == "/admin/sso" and "ticket=" in logged_path:
                logged_path = re.sub(r"([?&]ticket=)[^&]*", r"\1***", logged_path)
            msg = f"{request.method} {logged_path} -> {status_code} ({duration}ms)"

            logger = logging.getLogger("apps.common.request")

            if status_code >= 500:
                logger.error(f"[SERVER_ERROR] {msg}")
            elif status_code >= 400:
                logger.warning(f"[CLIENT_ERROR] {msg}")
            else:
                path = request.path
                if path.startswith("/api/") or path.startswith("/admin/") or path == "/":
                    logger.info(f"[HTTP] {msg}")
        except Exception:
            pass  # 日志记录本身绝不阻断 HTTP 响应
        finally:
            try:
                _request_locals.__dict__.clear()
            except Exception:
                pass
        return response

    def process_exception(self, request, exception):
        """捕获未处理的视图异常并打印完整堆栈到 error 日志"""
        try:
            logger = logging.getLogger("apps.common.error")
            logger.exception(f"[UNHANDLED_EXCEPTION] 视图异常: {request.method} {request.get_full_path()} | 原因: {str(exception)}")
        except Exception:
            pass
        finally:
            try:
                _request_locals.__dict__.clear()
            except Exception:
                pass
        return None


SessionStore = import_module(settings.SESSION_ENGINE).SessionStore
User = get_user_model()


class HeaderSessionAuthMiddleware(MiddlewareMixin):
    """
    请求头 SessionID 自动鉴权中间件
    若标准 Cookie 未认证，尝试从 Header 中解析 session_key：
    - Authorization: Bearer <session_key>
    - Authorization: Token <session_key>
    - X-Session-ID: <session_key>
    """

    def process_request(self, request):
        # 如果标准 Cookie 已经成功认证了用户，直接跳过 (加固防御，避免 DB 故障时穿透抛出 500)
        try:
            user = getattr(request, 'user', None)
            if user and user.is_authenticated:
                return None
        except Exception:
            request.user = AnonymousUser()
            return None

        # 尝试从请求头中获取 session_key
        session_key = None
        auth_header = request.headers.get('Authorization') or request.META.get('HTTP_AUTHORIZATION')
        if auth_header:
            parts = auth_header.split()
            if len(parts) == 2 and parts[0].lower() in ('bearer', 'token'):
                session_key = parts[1].strip()

        if not session_key:
            session_key = request.headers.get('X-Session-ID') or request.META.get('HTTP_X_SESSION_ID')

        if not session_key:
            return None

        # 1. 尝试作为 MCP 专属 Token 校验鉴权
        if session_key.startswith('mcp_tok_'):
            try:
                from mcp_server.auth import auth_manager
                sess = auth_manager.validate_token(session_key)
                if sess:
                    user = sess.get_user()
                    if user:
                        request.user = user
                        return None
            except Exception:
                pass

        # 2. 尝试作为 Django 标准 Session 解析 (单次 load，避免 exists + load 重复查表)
        try:
            session = SessionStore(session_key=session_key)
            session_data = session.load()
            if session_data:
                user_id = session_data.get('_auth_user_id')
                if user_id:
                    user = User.objects.filter(pk=user_id, is_active=True).first()
                    if user:
                        request.user = user
                        request.session = session
        except Exception:
            request.user = AnonymousUser()

        return None


class ApiLoginRequiredMiddleware(MiddlewareMixin):
    """
    全局 API 权限保护中间件：
    对 /api/v1/ 下除白名单以外的敏感业务接口强制要求登录鉴权
    """
    EXEMPT_PATHS = [
        '/api/v1/auth/status/',
        '/api/v1/auth/setup/',
        '/api/v1/auth/login/',
        '/api/v1/auth/register/',
        '/api/v1/auth/logout/',
        '/api/v1/auth/me/',
        '/api/v1/health/',
        '/api/v1/countdown/',
    ]

    def process_request(self, request):
        path = request.path
        if not path.startswith('/api/v1/'):
            return None

        # 放行免认证白名单
        if any(path == p or path == p[:-1] for p in self.EXEMPT_PATHS):
            return None

        # 检查当前用户是否已登录
        user = getattr(request, 'user', None)
        if not user or not user.is_authenticated:
            from django.http import JsonResponse
            return JsonResponse(
                {
                    "success": False,
                    "code": "unauthorized",
                    "detail": "请先登录以访问系统核心数据",
                },
                status=401,
            )

        return None
