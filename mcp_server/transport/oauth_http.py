# -*- coding: utf-8 -*-
"""OAuth HTTP 端点：发现文档、授权页、换票、动态注册与撤销。"""

import asyncio
import json
import secrets
import urllib.parse
from html import escape
from typing import Any, Dict
from urllib.parse import unquote

from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response

from mcp_server.oauth_server import (
    OAuthError,
    content_security_policy,
    oauth_provider,
    parse_basic_authorization,
    public_base_url,
)

_MAX_BODY = 65536


def _json(payload: Dict[str, Any], status: int = 200) -> JSONResponse:
    response = JSONResponse(payload, status_code=status)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    response.headers["Access-Control-Allow-Origin"] = "*"
    return response


def _error_response(exc: OAuthError) -> JSONResponse:
    return _json({"error": exc.error, "error_description": exc.description}, status=exc.status)


async def _body_dict(request: Request) -> Dict[str, str]:
    raw = await request.body()
    if len(raw) > _MAX_BODY:
        raise OAuthError("invalid_request", "请求体过大", status=413)
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError as exc:
            raise OAuthError("invalid_request", "JSON 无法解析") from exc
        if not isinstance(data, dict):
            raise OAuthError("invalid_request", "JSON 正文必须是对象")
        return {str(key): "" if value is None else str(value) for key, value in data.items()}
    parsed = {}
    text = raw.decode("utf-8", errors="ignore")
    for key, values in urllib.parse.parse_qs(text, keep_blank_values=True).items():
        parsed[key] = values[0] if values else ""
    return parsed


def authorization_metadata(request: Request) -> JSONResponse:
    """授权服务器元数据。openid-configuration 返回同一份，避免发现时停在错误响应。"""
    return _json(oauth_provider.metadata(public_base_url(request.scope)))


def protected_resource_metadata(request: Request) -> Response:
    """受保护资源元数据。路径后缀只接受 mcp 与 sse。"""
    suffix = unquote(request.path_params.get("resource_path", ""))
    document = oauth_provider.protected_resource(public_base_url(request.scope), suffix)
    if document is None:
        return _error_response(OAuthError("not_found", "没有这份资源元数据", status=404))
    return _json(document)


async def register_client(request: Request) -> Response:
    """动态客户端注册。密钥只出现在这一次响应里。"""
    raw = await request.body()
    if len(raw) > _MAX_BODY:
        return _error_response(OAuthError("invalid_client_metadata", "请求体过大", status=413))
    try:
        payload = json.loads(raw.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        return _error_response(OAuthError("invalid_client_metadata", "JSON 无法解析"))
    if not isinstance(payload, dict):
        return _error_response(OAuthError("invalid_client_metadata", "JSON 正文必须是对象"))
    try:
        body = await asyncio.to_thread(oauth_provider.register_client, payload)
    except OAuthError as exc:
        return _error_response(exc)
    return _json(body, status=201)


async def authorize(request: Request) -> Response:
    """授权页。GET 打开发起，POST 提交账号密码或取消。"""
    base = public_base_url(request.scope)
    try:
        if request.method == "GET":
            if request.query_params.get("cancel") == "1":
                result = await asyncio.to_thread(
                    oauth_provider.submit_login,
                    request.query_params.get("txn", ""),
                    "",
                    "",
                    _client_ip(request),
                    True,
                    base,
                )
            else:
                result = await asyncio.to_thread(
                    oauth_provider.begin_authorization,
                    dict(request.query_params),
                    base,
                )
        else:
            form = await _body_dict(request)
            result = await asyncio.to_thread(
                oauth_provider.submit_login,
                form.get("txn", ""),
                form.get("username", ""),
                form.get("password", ""),
                _client_ip(request),
                form.get("cancel") == "1",
                base,
            )
    except OAuthError as exc:
        return _page(exc.description, status=exc.status)
    return _render_result(result)


async def token(request: Request) -> Response:
    """用授权码或刷新凭证换访问凭证。"""
    try:
        form = await _body_dict(request)
        basic = parse_basic_authorization(request.headers.get("authorization", ""))
        body = await asyncio.to_thread(
            oauth_provider.exchange,
            form,
            basic,
            public_base_url(request.scope),
        )
    except OAuthError as exc:
        response = _error_response(exc)
        if exc.status == 401:
            response.headers["WWW-Authenticate"] = 'Basic realm="mcp-oauth"'
        return response
    return _json(body)


async def revoke(request: Request) -> Response:
    """撤销刷新凭证或访问凭证。未知凭证也返回 200，避免探测。"""
    try:
        form = await _body_dict(request)
        basic = parse_basic_authorization(request.headers.get("authorization", ""))
        await asyncio.to_thread(oauth_provider.revoke, form, basic)
    except OAuthError as exc:
        return _error_response(exc)
    return Response(status_code=200, headers={"Cache-Control": "no-store"})


def _client_ip(request: Request) -> str:
    if request.client:
        return request.client.host
    return ""


def _render_result(result: Dict[str, Any]) -> Response:
    client_name = result.get("client_name") or "AI 客户端"
    if result.get("kind") == "redirect":
        # 不发空的 303。回调页带 X-Frame-Options，内嵌框架里的跳转会被丢掉，表单还停在原地。
        # 这里把地址交给浏览器自己打开，服务器不去连接第三方回调域名。
        return _bounce(result["location"], client_name=client_name)
    return _page(
        _login_html(
            txn=result.get("txn") or "",
            client_name=client_name,
            username=result.get("username") or "",
            error=result.get("error") or "",
        )
    )


def _bounce(location: str, client_name: str = "AI 客户端") -> HTMLResponse:
    """登录成功后的页面。顶层窗口打开客户端传来的回调，失败时页面上还有同一个链接。"""
    nonce = secrets.token_urlsafe(16)
    response = HTMLResponse(_bounce_html(location, nonce, client_name=client_name), status_code=200)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        content_security_policy() + f"; script-src 'nonce-{nonce}'"
    )
    response.headers["Refresh"] = f"0;url={location}"
    return response


def _bounce_html(location: str, nonce: str, client_name: str = "AI 客户端") -> str:
    href = escape(location, quote=True)
    safe_name = escape(client_name or "AI 客户端")
    script_url = json.dumps(location)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="refresh" content="0;url={href}">
  <title>正在返回 {safe_name}</title>
</head>
<body>
  <p>正在返回 {safe_name}…</p>
  <p><a id="continue" href="{href}" target="_top" rel="noopener">若页面没有跳走，请点这里继续</a></p>
  <script nonce="{escape(nonce)}">
    var url = {script_url};
    try {{
      if (window.top && window.top !== window) {{
        window.top.location.replace(url);
      }} else {{
        window.location.replace(url);
      }}
    }} catch (e) {{
      window.location.replace(url);
    }}
  </script>
</body>
</html>
"""


def _page(content: str, status: int = 200) -> HTMLResponse:
    if content.startswith("<!DOCTYPE html>"):
        html = content
    else:
        html = _shell(f"<p>{escape(content)}</p>")
    response = HTMLResponse(html, status_code=status)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = content_security_policy()
    return response


def _login_html(txn: str, client_name: str, username: str, error: str) -> str:
    error_html = f"<p class='error'>{escape(error)}</p>" if error else ""
    return _shell(
        f"""
        <h1>授权访问 轻灵题库 SpriteDeck</h1>
        <p>客户端：{escape(client_name)}</p>
        <p>登录后服务端会签发访问凭证，{escape(client_name)} 会在之后的每次调用里带上它。密码只用于这一次校验。</p>
        {error_html}
        <form method="post" action="/oauth/authorize" autocomplete="on">
          <input type="hidden" name="txn" value="{escape(txn)}">
          <label>用户名 <input name="username" autocomplete="username" required value="{escape(username)}"></label>
          <label>密码 <input type="password" name="password" autocomplete="current-password" required></label>
          <button type="submit">登录并授权</button>
          <button type="submit" name="cancel" value="1" formnovalidate>取消</button>
        </form>
        """
    )


def _shell(inner: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>授权访问 轻灵题库 SpriteDeck</title>
  <style>
    body {{ font-family: sans-serif; max-width: 32rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.5; }}
    label {{ display: block; margin: 0.75rem 0; }}
    input {{ width: 100%; box-sizing: border-box; padding: 0.4rem; }}
    button {{ margin-right: 0.5rem; }}
    .error {{ color: #9b1c1c; }}
  </style>
</head>
<body>
{inner}
</body>
</html>
"""
