import asyncio
import base64
import json
import logging
import time
import urllib.parse
from mcp_server.auth import (
    auth_manager,
    current_auth_token,
    current_client_ip,
    current_public_base_url,
    current_session_id,
)
from mcp_server.oauth_server import public_base_url, www_authenticate

logger = logging.getLogger("mcp_server.transport")

_PROTECTED_PREFIXES = ("/mcp", "/sse", "/messages")
_PROTECTED_EXACT_PATHS = ("/uploads", "/uploads/")


def _is_protected_mcp_path(path: str) -> bool:
    """
    MCP 传输路径与 Bearer 直传端点（/uploads）要求访问凭证。
    发现文档、OAuth 授权页、短期票据下载（/exports/<id>/...）和短期票据上传（/uploads/<ticket>）不走这里。
    """
    normalized = path or "/"
    if not normalized.startswith("/"):
        normalized = "/" + normalized
    if normalized in _PROTECTED_EXACT_PATHS:
        return True
    return any(normalized == prefix or normalized.startswith(prefix + "/") for prefix in _PROTECTED_PREFIXES)


def _is_oauth_path(path: str) -> bool:
    return path.startswith("/oauth/") or path.startswith("/.well-known/")


async def _unauthorized(send, scope, *, invalid_token: bool) -> None:
    """缺少或无效的访问凭证。Gemini 靠 WWW-Authenticate 启动 OAuth，而不是靠会话。"""
    description = "请先完成 OAuth，并在后续请求的 Authorization 头携带 Bearer 凭证。"
    body = json.dumps(
        {"error": "invalid_token" if invalid_token else "unauthorized", "error_description": description},
        ensure_ascii=False,
    ).encode("utf-8")
    challenge = www_authenticate(public_base_url(scope), invalid_token=invalid_token)
    await send(
        {
            "type": "http.response.start",
            "status": 401,
            "headers": [
                (b"www-authenticate", challenge.encode("utf-8")),
                (b"content-type", b"application/json; charset=utf-8"),
                (b"cache-control", b"no-store"),
                (b"content-length", str(len(body)).encode("ascii")),
                (b"x-accel-buffering", b"no"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body, "more_body": False})


async def _oauth_preflight(send) -> None:
    await send(
        {
            "type": "http.response.start",
            "status": 204,
            "headers": [
                (b"access-control-allow-origin", b"*"),
                (b"access-control-allow-headers", b"Authorization, Content-Type"),
                (b"access-control-allow-methods", b"GET, POST, OPTIONS"),
                (b"access-control-max-age", b"600"),
                (b"content-length", b"0"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": b"", "more_body": False})


def _header_value(raw_headers, name: bytes) -> str:
    """从 ASGI 头列表中取出指定头的文本值（名字大小写不敏感）。"""
    target = name.lower()
    for key, value in raw_headers:
        if key.lower() == target:
            return value.decode("utf-8", errors="ignore").strip()
    return ""


class MCPAuthASGIApp:
    """
    Starlette / ASGI 身份认证拦截包装层：
    从 HTTP Authorization Header (Basic / Bearer)、X-MCP-Token 及 Query 参数中
    自动提取凭证并绑定至当前协程请求上下文 (ContextVar)。
    支持与 SSE/Streamable HTTP session_id 双向绑定，实现同一会话内认证状态透明继承。
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") == "http":
            path = scope.get("path", "") or ""
            method = scope.get("method", "GET")
            if method == "OPTIONS" and _is_oauth_path(path):
                await _oauth_preflight(send)
                return

            headers = dict(scope.get("headers", []))
            auth_header = headers.get(b"authorization", b"").decode("utf-8", errors="ignore").strip()
            token = None
            session_id = None
            # 授权端点上的 Basic 是 OAuth 客户端密钥，不能拿去试 Django 账号。
            oauth_route = _is_oauth_path(path)

            # 1. Bearer Token（方案名大小写不敏感）
            scheme, _, rest = auth_header.partition(" ")
            if scheme.lower() == "bearer":
                token = rest.strip()
            # 2. Basic Auth（仅 MCP 传输路径；换票请求由 OAuth 端点自己解析）
            elif scheme.lower() == "basic" and not oauth_route:
                try:
                    decoded = base64.b64decode(auth_header[6:].strip()).decode("utf-8")
                    if ":" in decoded:
                        u, p = decoded.split(":", 1)
                        ok, _, tok, _ = await asyncio.to_thread(auth_manager.authenticate_credentials, u, p)
                        if ok:
                            token = tok
                except Exception:
                    pass

            # 3. 自定义 Header
            if not token:
                custom_hdr = headers.get(b"x-mcp-token", b"").decode("utf-8", errors="ignore").strip()
                if custom_hdr:
                    token = custom_hdr

            # 4. URL 查询参数 (供不支持 Header 的轻量客户端与 SSE 连接)
            if scope.get("query_string"):
                try:
                    qs = urllib.parse.parse_qs(scope["query_string"].decode("utf-8", errors="ignore"))
                    if "session_id" in qs:
                        session_id = qs["session_id"][0]
                    if not token:
                        if "token" in qs:
                            token = qs["token"][0]
                        elif "auth_token" in qs:
                            token = qs["auth_token"][0]
                    if "username" in qs or "password" in qs:
                        logger.warning("已忽略查询字符串中的账号或口令，请改用 Authorization 头")
                except Exception:
                    pass

            # 5. Header 中的 Session ID (如 Streamable HTTP 的 mcp-session-id)
            if not session_id:
                hdr_sid = headers.get(b"mcp-session-id", b"").decode("utf-8", errors="ignore").strip()
                if hdr_sid:
                    session_id = hdr_sid

            # 6. Session 绑定与继承
            presented = bool(token)
            if session_id and token:
                auth_manager.bind_session_token(session_id, token)
            elif session_id and not token:
                bound_tok = auth_manager.get_session_token(session_id)
                if bound_tok:
                    token = bound_tok

            # Gemini 每次调用都是新连接，没有会话可继承。没带上有效 Bearer 就明确 401，让它走 OAuth。
            if _is_protected_mcp_path(path) and method != "OPTIONS":
                if not token or auth_manager.validate_token(token) is None:
                    await _unauthorized(send, scope, invalid_token=presented)
                    return

            t_token = current_auth_token.set(token)
            t_sid = current_session_id.set(session_id)
            client = scope.get("client")
            c_ip = client[0] if client else None
            t_ip = current_client_ip.set(c_ip)
            t_base = current_public_base_url.set(public_base_url(scope))

            t0 = time.time()

            # 只累加请求体字节数，不缓存也不记录正文，避免大图片/ZIP 产生额外内存拷贝与日志泄露
            total_body_bytes = 0
            async def logging_receive():
                nonlocal total_body_bytes
                msg = await receive()
                if msg.get("type") == "http.request":
                    chunk = msg.get("body", b"")
                    if chunk:
                        total_body_bytes += len(chunk)
                    if not msg.get("more_body", False):
                        logger.info(
                            f"==> [REQ] {method} {path} "
                            f"(size={total_body_bytes}B, sid={session_id[:8] if session_id else 'none'})"
                        )
                return msg

            # 监听响应并注入防 Nginx 缓冲响应头
            async def logging_send(message):
                if message.get("type") == "http.response.start":
                    raw_headers = list(message.get("headers", []))
                    if not any(h[0].lower() == b"x-accel-buffering" for h in raw_headers):
                        raw_headers.append((b"x-accel-buffering", b"no"))
                    if not any(h[0].lower() == b"keep-alive" for h in raw_headers):
                        raw_headers.append((b"keep-alive", b"timeout=300, max=1000"))
                    message["headers"] = raw_headers
                    # Streamable HTTP 的 mcp-session-id 在 initialize 响应头里才出现。
                    # 请求进入时还没有这个 id，这里补绑，后续只带会话号的调用才能继承 token。
                    resp_sid = _header_value(raw_headers, b"mcp-session-id")
                    if resp_sid and token and auth_manager.get_session_token(resp_sid) != token:
                        auth_manager.bind_session_token(resp_sid, token)
                    status = message.get("status")
                    elapsed = time.time() - t0
                    logger.info(f"<== [RESP] {method} {path} status={status} (elapsed={elapsed:.3f}s)")

                await send(message)

            try:
                await self.app(scope, logging_receive, logging_send)
            except Exception as e:
                elapsed = time.time() - t0
                logger.error(f"<== [ERR] {method} {path} failed after {elapsed:.3f}s: {e}", exc_info=True)
                raise
            finally:
                current_auth_token.reset(t_token)
                current_session_id.reset(t_sid)
                current_client_ip.reset(t_ip)
                current_public_base_url.reset(t_base)
        else:
            await self.app(scope, receive, send)

