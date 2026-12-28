# -*- coding: utf-8 -*-
"""
MCP Web 传输层：组装兼容 Streamable HTTP 与 SSE 的 Starlette 应用
"""
from starlette.applications import Starlette
from starlette.routing import Route, Mount
from starlette.responses import Response
from starlette.types import Scope, Receive, Send
from mcp.server.sse import SseServerTransport
from mcp.server.transport_security import TransportSecuritySettings
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager, StreamableHTTPASGIApp

from contextlib import asynccontextmanager
from mcp_server.auth import auth_manager, current_auth_token
from mcp_server.lecture_export import serve_lecture_export
from mcp_server.media_upload import handle_direct_upload, handle_ticket_upload, serve_upload_page
from mcp_server.transport.middleware import MCPAuthASGIApp
from mcp_server.transport.oauth_http import (
    authorization_metadata,
    authorize,
    protected_resource_metadata,
    register_client,
    revoke,
    token,
)


class AuthenticatedSseServerTransport(SseServerTransport):
    """支持凭证自动继承的 SSE Transport，确保通过 GET /sse 传入的凭据与生成的 session_id 紧密绑定"""

    @asynccontextmanager
    async def connect_sse(self, scope: Scope, receive: Receive, send: Send):
        async with super().connect_sse(scope, receive, send) as (read_stream, write_stream):
            curr_tok = current_auth_token.get()
            if curr_tok:
                for sid in list(self._read_stream_writers.keys()):
                    auth_manager.bind_session_token(sid.hex, curr_tok)
            yield (read_stream, write_stream)


def create_hybrid_mcp_app(server, host: str = "0.0.0.0"):
    """
    构建双模兼容且受安全认证守卫保护的 MCP Starlette 应用：
    1. /sse 同时支持 POST (现代 Streamable HTTP 握手) 与 GET (经典 SSE 连接)；
    2. /mcp 现代 MCP 官方标准端点 (全协议支持)；
    3. /messages/ 经典 SSE 消息接收路由；
    4. HTTP Basic / Bearer Auth 中间件无缝注入；
    5. OAuth 发现文档、授权页与换票，供 Gemini 等网页端在无状态调用里带上 Bearer；
    6. GET /exports/<export_id>/<filename> 凭短期票据下载 .spritedeck 离线卡带包。
    """
    transport_security = TransportSecuritySettings(
        enable_dns_rebinding_protection=False,
    )

    # 1. 经典 SSE 组件 (自动继承会话凭证，支持最大 50MB 请求体以适应大试卷批量入库)
    sse = AuthenticatedSseServerTransport(
        "/messages/",
        security_settings=transport_security,
        max_request_body_size=50 * 1024 * 1024,
    )

    async def handle_classic_sse(scope: Scope, receive: Receive, send: Send):
        async with sse.connect_sse(scope, receive, send) as streams:
            await server._lowlevel_server.run(
                streams[0], streams[1], server._lowlevel_server.create_initialization_options()
            )
        return Response()

    # 2. 现代 Streamable HTTP 组件 (支持最大 50MB 请求体)
    session_manager = StreamableHTTPSessionManager(
        app=server._lowlevel_server,
        security_settings=transport_security,
        max_request_body_size=50 * 1024 * 1024,
    )
    streamable_app = StreamableHTTPASGIApp(session_manager)


    # 3. 双模 /sse 端点
    class DualModeASGIApp:
        async def __call__(self, scope: Scope, receive: Receive, send: Send):
            if scope.get("type") == "http":
                method = scope.get("method", "GET")
                if method == "GET":
                    await handle_classic_sse(scope, receive, send)
                else:
                    await streamable_app(scope, receive, send)
            else:
                await streamable_app(scope, receive, send)

    dual_mode_app = DualModeASGIApp()

    routes = [
        Route("/exports/{export_id}/{filename}", endpoint=serve_lecture_export, methods=["GET"]),
        Route("/uploads", endpoint=handle_direct_upload, methods=["POST"]),
        Route("/uploads/{ticket_id}", endpoint=serve_upload_page, methods=["GET"]),
        Route("/uploads/{ticket_id}", endpoint=handle_ticket_upload, methods=["POST"]),
        Route("/.well-known/oauth-authorization-server", endpoint=authorization_metadata, methods=["GET"]),
        Route("/.well-known/openid-configuration", endpoint=authorization_metadata, methods=["GET"]),
        Route(
            "/.well-known/oauth-protected-resource",
            endpoint=protected_resource_metadata,
            methods=["GET"],
        ),
        Route(
            "/.well-known/oauth-protected-resource/{resource_path:path}",
            endpoint=protected_resource_metadata,
            methods=["GET"],
        ),
        Route("/oauth/register", endpoint=register_client, methods=["POST"]),
        Route("/oauth/authorize", endpoint=authorize, methods=["GET", "POST"]),
        Route("/oauth/token", endpoint=token, methods=["POST"]),
        Route("/oauth/revoke", endpoint=revoke, methods=["POST"]),
        Route("/sse", endpoint=dual_mode_app, methods=["GET", "POST", "DELETE", "HEAD", "OPTIONS"]),
        Route("/mcp", endpoint=streamable_app, methods=["GET", "POST", "DELETE", "HEAD", "OPTIONS"]),
        Mount("/messages", app=sse.handle_post_message),
    ]

    base_app = Starlette(
        debug=False,
        routes=routes,
        lifespan=lambda app: session_manager.run(),
    )

    return MCPAuthASGIApp(base_app)
