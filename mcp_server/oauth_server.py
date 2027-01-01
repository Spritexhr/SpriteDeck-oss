# -*- coding: utf-8 -*-
"""
Gemini 网页端可用的 OAuth 2.1 授权服务。

Gemini 自定义连接器没有自定义请求头，每次工具调用又是一条新连接。
这里提供发现文档、动态注册、授权码 + PKCE、换票与刷新。
换到的 access_token 就是现有 MCP 会话凭证，后续请求仍用 Authorization: Bearer。
用户密码只在授权页当场校验，不写入代码、仓库、发现文档或运行状态文件。
"""

import hashlib
import hmac
import json
import logging
import os
import secrets
import threading
import time
import urllib.parse
from typing import Any, Dict, Optional, Tuple

import django
from django.apps import apps

if not apps.ready:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "knowledge_db.settings")
    django.setup()

from mcp_server.auth import DEFAULT_SESSION_TIMEOUT_SECONDS, auth_manager

logger = logging.getLogger("mcp_oauth")

SCOPE = "mcp"
CODE_TTL_SECONDS = 120
TXN_TTL_SECONDS = 600
REFRESH_TTL_SECONDS = 90 * 24 * 3600
MAX_LOGIN_ATTEMPTS = 8
MAX_CLIENTS = 1000
MAX_REFRESH = 2000

# 国际/主流网页端与桌面客户端官方 OAuth 回调。只匹配主机名和路径，避免被伪造域名绕过。
_GOOGLE_REDIRECT_PATHS = {
    "oauth-redirect.googleusercontent.com": ("/r/", "/a/"),
    "oauth-redirect-sandbox.googleusercontent.com": ("/r/", "/a/"),
    "oauth-redirect-test.googleusercontent.com": ("/r/", "/a/"),
}
_VERTEX_REDIRECT_HOST = "vertexaisearch.cloud.google.com"
_VERTEX_REDIRECT_PATH = "/oauth-redirect"
# Grok 网页连接器的官方回调。只认这一条路径，尾部斜杠可有可无。
_GROK_REDIRECT_HOST = "grok.com"
_GROK_REDIRECT_PATH = "/connectors-oauth-exchange-code"
# ChatGPT 连接器的官方回调（含平台路径与兼容前缀）。
_CHATGPT_REDIRECT_HOST = "chatgpt.com"
_CHATGPT_REDIRECT_PATH = "/connector_platform_oauth_redirect"
_CHATGPT_REDIRECT_PREFIX = "/connector/oauth/"
# Claude 官方网页 / Desktop / Mobile 连接器回调。
_CLAUDE_REDIRECT_HOSTS = frozenset({"claude.ai", "claude.com"})
_CLAUDE_REDIRECT_PATH = "/api/mcp/auth_callback"
# VS Code Web 回调。
_VSCODE_WEB_REDIRECT_HOST = "vscode.dev"
_VSCODE_WEB_REDIRECT_PATH = "/redirect"
# Cursor 云端代理与桌面协议。
_CURSOR_REDIRECT_HOST = "www.cursor.com"
_CURSOR_REDIRECT_PATH = "/agents/mcp/oauth/callback"
_CURSOR_NATIVE_REDIRECT = "cursor://anysphere.cursor-mcp/oauth/callback"
# 主流桌面客户端自定义 URI Scheme（无 fragment / userinfo / query，且必须有 host 或 path）。
_DESKTOP_CUSTOM_SCHEMES = frozenset({
    "vscode",
    "vscode-insiders",
    "trae",
    "windsurf",
    "claude",
    "cherrystudio",
})
def _known_https_hosts() -> frozenset[str]:
    """从 MCP_HTTPS_HOSTS 读取反代后需要对外强制为 https 的主机名（逗号分隔）。"""
    raw = os.environ.get("MCP_HTTPS_HOSTS", "")
    return frozenset(h.strip().lower() for h in raw.split(",") if h.strip())


def public_base_url(scope: Optional[dict] = None) -> str:
    """对外展示的签发者根地址。优先环境变量，避免容器内 http 地址写进发现文档。"""
    configured = os.environ.get("MCP_PUBLIC_BASE_URL", "").strip().rstrip("/")
    if configured:
        return configured

    headers: Dict[bytes, bytes] = {}
    if scope:
        for key, value in scope.get("headers") or []:
            headers[key.lower()] = value
    host = headers.get(b"host", b"").decode("latin1", errors="ignore").strip()
    forwarded = headers.get(b"x-forwarded-proto", b"").decode("latin1", errors="ignore")
    scheme = forwarded.split(",")[0].strip().lower() if forwarded else ""
    if not scheme and scope:
        scheme = str(scope.get("scheme") or "")
    if not scheme:
        scheme = "http"
    if not host and scope:
        server = scope.get("server") or ("127.0.0.1", 80)
        host = f"{server[0]}:{server[1]}"
    hostname = host.split(":")[0].lower()
    if hostname in _known_https_hosts():
        return f"https://{hostname}"
    return f"{scheme}://{host}".rstrip("/")


def www_authenticate(base_url: str, *, invalid_token: bool) -> str:
    """401 挑战。Gemini 从 resource_metadata 找到授权服务器。"""
    metadata = f'{base_url}/.well-known/oauth-protected-resource'
    parts = [f'Bearer resource_metadata="{metadata}"', 'scope="mcp"']
    if invalid_token:
        parts.append('error="invalid_token"')
    return ", ".join(parts)


def pkce_s256(verifier: str) -> str:
    """RFC 7636：BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))，去掉填充。"""
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return _b64url(digest)


def _b64url(raw: bytes) -> str:
    import base64

    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _hash_secret(secret: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{secret}".encode("utf-8")).hexdigest()


def _token_key(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _loopback_enabled() -> bool:
    """本机回环默认放行。Gemini 与本地调试都会用 http(s)://127.0.0.1 或 localhost。"""
    raw = os.environ.get("MCP_OAUTH_ALLOW_LOOPBACK", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def _redirects_file_path() -> str:
    """额外回调名单。默认放在日志目录，改完下一笔注册就生效，不用重新构建。"""
    explicit = os.environ.get("MCP_OAUTH_REDIRECTS_FILE", "").strip()
    if explicit:
        return explicit
    auth_file = os.environ.get("MCP_AUTH_FILE", "").strip()
    if auth_file:
        return os.path.join(os.path.dirname(auth_file), "mcp_oauth_redirects.txt")
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_dir, "logs", "mcp_oauth_redirects.txt")


def _read_redirect_file() -> list:
    """每次都读。名单很短，这样改文件后下一笔注册就能用，不必重启。"""
    path = _redirects_file_path()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            lines = handle.readlines()
    except OSError:
        return []
    patterns = []
    for line in lines:
        text = line.split("#", 1)[0].strip()
        if text:
            patterns.append(text)
    return patterns


def _extra_redirect_patterns() -> list:
    """环境变量和日志目录里的名单。两者都是运行配置，不进代码。"""
    raw = os.environ.get("MCP_OAUTH_ALLOWED_REDIRECTS", "")
    patterns = [item.strip() for item in raw.split(",") if item.strip()]
    patterns.extend(_read_redirect_file())
    return patterns


def _pattern_allows(pattern: str, uri: str) -> bool:
    """单条名单。星号只能接在路径后面，单独写主机则放行该主机的任意路径。"""
    pattern = pattern.strip()
    if not pattern or any(char.isspace() for char in pattern):
        return False
    if pattern.endswith("*"):
        prefix = pattern[:-1]
        parts = urllib.parse.urlsplit(prefix)
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            return False
        if "*" in parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
            return False
        if not parts.path.startswith("/"):
            return False
        return uri.startswith(prefix)
    parts = urllib.parse.urlsplit(pattern)
    target = urllib.parse.urlsplit(uri)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        return uri == pattern
    if "*" in parts.hostname or parts.username or parts.password or parts.fragment:
        return False
    if parts.path in {"", "/"} and not parts.query:
        return (
            target.scheme == parts.scheme
            and (target.hostname or "").lower() == parts.hostname.lower()
            and not target.username
            and not target.password
            and not target.fragment
        )
    return uri == pattern


# 登录页 CSP 的 form-action。Chrome 会把表单 POST 之后的 303 也算进这条策略。
_REDIRECT_FORM_SOURCES = (
    "https://oauth-redirect.googleusercontent.com",
    "https://oauth-redirect-sandbox.googleusercontent.com",
    "https://oauth-redirect-test.googleusercontent.com",
    "https://vertexaisearch.cloud.google.com",
    "https://grok.com",
    "https://chatgpt.com",
    "https://claude.ai",
    "https://claude.com",
    "https://vscode.dev",
    "https://www.cursor.com",
    "cursor:",
    "vscode:",
    "vscode-insiders:",
    "trae:",
    "windsurf:",
    "claude:",
    "cherrystudio:",
    "http://127.0.0.1:*",
    "https://127.0.0.1:*",
    "http://localhost:*",
    "https://localhost:*",
    "http://[::1]:*",
    "https://[::1]:*",
)


def _split_uri(uri: str):
    parts = urllib.parse.urlsplit(uri.strip())
    return parts


def _redirect_label(uri: str) -> str:
    """日志里只留协议、主机和路径，避免把查询串里的 state 打出来。"""
    parts = _split_uri(uri)
    host = (parts.hostname or "").lower()
    return f"{parts.scheme}://{host}{parts.path or ''}"


def redirect_uri_allowed(uri: str) -> bool:
    """回调只接受已知主流客户端固定地址、桌面自定义协议，或 RFC 8252 本机回环 http/https。"""
    parts = _split_uri(uri)
    if parts.fragment or parts.username or parts.password:
        return False
    scheme = (parts.scheme or "").lower()
    if not scheme:
        return False
    host = (parts.hostname or "").lower()
    path = parts.path or ""
    if not parts.query:
        if uri.strip() == _CURSOR_NATIVE_REDIRECT:
            return True
        if scheme in _DESKTOP_CUSTOM_SCHEMES and (host or (path and path != "/")):
            return True
        if scheme == "https" and host:
            prefixes = _GOOGLE_REDIRECT_PATHS.get(host)
            if prefixes and any(path.startswith(prefix) for prefix in prefixes):
                return True
            if host == _VERTEX_REDIRECT_HOST and path.rstrip("/") == _VERTEX_REDIRECT_PATH:
                return True
            if host == _GROK_REDIRECT_HOST and path.rstrip("/") == _GROK_REDIRECT_PATH:
                return True
            if host == _CHATGPT_REDIRECT_HOST and (
                path.rstrip("/") == _CHATGPT_REDIRECT_PATH
                or path.startswith(_CHATGPT_REDIRECT_PREFIX)
            ):
                return True
            if host in _CLAUDE_REDIRECT_HOSTS and path.rstrip("/") == _CLAUDE_REDIRECT_PATH:
                return True
            if host == _VSCODE_WEB_REDIRECT_HOST and path.rstrip("/") == _VSCODE_WEB_REDIRECT_PATH:
                return True
            if host == _CURSOR_REDIRECT_HOST and path.rstrip("/") == _CURSOR_REDIRECT_PATH:
                return True
        if _loopback_enabled() and host in {"127.0.0.1", "localhost", "::1"} and scheme in {"http", "https"}:
            return True
    for pattern in _extra_redirect_patterns():
        if _pattern_allows(pattern, uri):
            return True
    return False


def content_security_policy() -> str:
    """授权页策略。form-action 必须包含回调主机，否则浏览器会停在登录页，不跟随 303。"""
    sources = ["'self'", *_REDIRECT_FORM_SOURCES]
    for pattern in _extra_redirect_patterns():
        source = _csp_source(pattern)
        if source and source not in sources:
            sources.append(source)
    return "default-src 'none'; style-src 'unsafe-inline'; form-action " + " ".join(sources)


def _csp_source(pattern: str) -> str:
    """把额外回调前缀收成 CSP 主机源或自定义协议源，供 form-action 放行跳转。"""
    import re

    text = pattern[:-1] if pattern.endswith("*") else pattern
    parts = urllib.parse.urlsplit(text.strip())
    scheme = (parts.scheme or "").lower()
    if not scheme:
        return ""
    if scheme in {"http", "https"}:
        if not parts.hostname:
            return ""
        host = parts.hostname.lower()
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        port = f":{parts.port}" if parts.port else (":*" if pattern.endswith("*") else "")
        return f"{scheme}://{host}{port}"
    if re.fullmatch(r"[a-z][a-z0-9+.-]*", scheme):
        return f"{scheme}:"
    return ""


def _canonical_resource(url: str) -> str:
    parts = urllib.parse.urlsplit(url.strip())
    if parts.scheme not in {"http", "https"} or not parts.hostname or parts.fragment or parts.query:
        return ""
    host = parts.hostname.lower()
    port = parts.port
    netloc = host
    if port and not ((parts.scheme == "https" and port == 443) or (parts.scheme == "http" and port == 80)):
        netloc = f"{host}:{port}"
    path = parts.path.rstrip("/")
    return urllib.parse.urlunsplit((parts.scheme.lower(), netloc, path, "", ""))


def resource_matches(resource: str, base_url: str) -> bool:
    """未提供 resource 时放行；提供了就必须指向本服务的 MCP 或 SSE 入口。"""
    if not resource:
        return True
    canon = _canonical_resource(resource)
    base = _canonical_resource(base_url)
    if not canon or not base:
        return False
    return canon in {base, f"{base}/mcp", f"{base}/sse"}


def _append_query(uri: str, params: Dict[str, str]) -> str:
    parts = urllib.parse.urlsplit(uri)
    query = dict(urllib.parse.parse_qsl(parts.query, keep_blank_values=True))
    for key, value in params.items():
        if value is not None and value != "":
            query[key] = value
    return urllib.parse.urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(query), "")
    )


class OAuthError(Exception):
    def __init__(self, error: str, description: str, status: int = 400):
        super().__init__(description)
        self.error = error
        self.description = description
        self.status = status


class OAuthProvider:
    """授权码、客户端与刷新凭证。访问凭证本身仍放在 MCPAuthManager。"""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._ready = False
        self._override_path: Optional[str] = None
        self.storage_file: Optional[str] = None
        self._clients: Dict[str, Dict[str, Any]] = {}
        self._refresh: Dict[str, Dict[str, Any]] = {}
        self._codes: Dict[str, Dict[str, Any]] = {}
        self._txns: Dict[str, Dict[str, Any]] = {}

    def reset(self, storage_file: Optional[str] = None) -> None:
        """测试隔离运行状态。传入 None 时回到环境变量决定的路径。"""
        with self._lock:
            self._override_path = storage_file
            self._ready = False
            self._clients = {}
            self._refresh = {}
            self._codes = {}
            self._txns = {}
        self._ensure()

    def _path_from_env(self) -> str:
        if self._override_path:
            return self._override_path
        explicit = os.environ.get("MCP_OAUTH_FILE", "").strip()
        if explicit:
            return explicit
        auth_file = os.environ.get("MCP_AUTH_FILE", "").strip()
        if auth_file:
            return os.path.join(os.path.dirname(auth_file), "mcp_oauth_state.json")
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(base_dir, "logs", "mcp_oauth_state.json")

    def _ensure(self) -> None:
        path = self._path_from_env()
        with self._lock:
            if self._ready and self.storage_file == path:
                self._ensure_env_client()
                return
            self.storage_file = path
            self._clients = {}
            self._refresh = {}
            self._codes = {}
            self._txns = {}
            self._load()
            self._ready = True
            self._ensure_env_client()

    def _load(self) -> None:
        if not self.storage_file or not os.path.isfile(self.storage_file):
            return
        try:
            with open(self.storage_file, "r", encoding="utf-8") as handle:
                raw = json.load(handle)
        except Exception as exc:
            logger.warning("读取 OAuth 状态失败 (%s)，将从空状态继续", exc)
            return
        self._clients = raw.get("clients") or {}
        self._refresh = raw.get("refresh_tokens") or {}

    def _save(self) -> None:
        if not self.storage_file:
            return
        directory = os.path.dirname(os.path.abspath(self.storage_file))
        os.makedirs(directory, exist_ok=True)
        payload = {"clients": self._clients, "refresh_tokens": self._refresh}
        tmp_file = f"{self.storage_file}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
            os.fchmod(handle.fileno(), 0o600)
        os.replace(tmp_file, self.storage_file)
        os.chmod(self.storage_file, 0o600)

    def _ensure_env_client(self) -> None:
        client_id = os.environ.get("MCP_OAUTH_CLIENT_ID", "").strip()
        secret = os.environ.get("MCP_OAUTH_CLIENT_SECRET", "").strip()
        if not client_id or not secret:
            return
        current = self._clients.get(client_id) or {}
        salt = current.get("salt") or secrets.token_hex(16)
        updated = {
            "salt": salt,
            "secret_hash": _hash_secret(secret, salt),
            "auth_method": "client_secret_basic",
            "redirect_mode": "allowlist",
            "redirect_uris": [],
            "client_name": current.get("client_name") or "Gemini",
            "created_at": current.get("created_at") or int(time.time()),
            "source": "env",
        }
        if current != updated:
            self._clients[client_id] = updated
            self._save()
            logger.info("已登记环境变量中的 OAuth 客户端 %s", client_id)

    def metadata(self, base_url: str) -> Dict[str, Any]:
        root = base_url.rstrip("/")
        return {
            "issuer": root,
            "authorization_endpoint": f"{root}/oauth/authorize",
            "token_endpoint": f"{root}/oauth/token",
            "registration_endpoint": f"{root}/oauth/register",
            "revocation_endpoint": f"{root}/oauth/revoke",
            "response_types_supported": ["code"],
            "grant_types_supported": ["authorization_code", "refresh_token"],
            "code_challenge_methods_supported": ["S256"],
            "token_endpoint_auth_methods_supported": [
                "client_secret_basic",
                "client_secret_post",
                "none",
            ],
            "scopes_supported": [SCOPE],
            "authorization_response_iss_parameter_supported": True,
        }

    def protected_resource(self, base_url: str, resource_path: str = "") -> Optional[Dict[str, Any]]:
        root = base_url.rstrip("/")
        suffix = (resource_path or "").strip("/")
        if suffix and suffix not in {"mcp", "sse"}:
            return None
        resource = f"{root}/{suffix}" if suffix else f"{root}/mcp"
        return {
            "resource": resource,
            "authorization_servers": [root],
            "scopes_supported": [SCOPE],
            "bearer_methods_supported": ["header"],
            "resource_name": "轻灵题库 SpriteDeck",
        }

    def register_client(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        self._ensure()
        redirect_uris = payload.get("redirect_uris") or []
        if not isinstance(redirect_uris, list) or not redirect_uris:
            raise OAuthError("invalid_client_metadata", "redirect_uris 不能为空")
        cleaned = []
        for uri in redirect_uris:
            text = str(uri).strip()
            if not redirect_uri_allowed(text):
                logger.info("OAuth 回调不在允许列表中: %s", _redirect_label(text))
                raise OAuthError("invalid_redirect_uri", "回调地址不在允许列表中")
            cleaned.append(text)
        response_types = payload.get("response_types") or ["code"]
        if "code" not in response_types:
            raise OAuthError("invalid_client_metadata", "只支持 response_type=code")
        method = str(payload.get("token_endpoint_auth_method") or "client_secret_basic")
        if method not in {"client_secret_basic", "client_secret_post", "none"}:
            raise OAuthError("invalid_client_metadata", "不支持的 token 端点认证方式")
        with self._lock:
            self._evict_oldest_dynamic_clients()
            client_id = f"mcp_client_{secrets.token_urlsafe(18)}"
            secret = ""
            salt = secrets.token_hex(16)
            record: Dict[str, Any] = {
                "salt": salt,
                "secret_hash": "",
                "auth_method": method,
                "redirect_mode": "exact",
                "redirect_uris": cleaned,
                "client_name": str(payload.get("client_name") or "AI 客户端")[:80],
                "created_at": int(time.time()),
                "source": "dcr",
            }
            if method != "none":
                secret = secrets.token_urlsafe(32)
                record["secret_hash"] = _hash_secret(secret, salt)
            self._clients[client_id] = record
            self._save()
        logger.info("动态注册 OAuth 客户端 %s", client_id)
        body = {
            "client_id": client_id,
            "client_id_issued_at": record["created_at"],
            "client_secret_expires_at": 0,
            "redirect_uris": cleaned,
            "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"],
            "token_endpoint_auth_method": method,
            "client_name": record["client_name"],
            "scope": SCOPE,
        }
        if secret:
            body["client_secret"] = secret
        return body

    def begin_authorization(self, params: Dict[str, str], base_url: str) -> Dict[str, Any]:
        self._ensure()
        client_id = (params.get("client_id") or "").strip()
        redirect_uri = (params.get("redirect_uri") or "").strip()
        client = self._clients.get(client_id)
        if not client or not self._redirect_ok(client, redirect_uri):
            raise OAuthError("invalid_request", "客户端或回调地址无效")
        if (params.get("response_type") or "") != "code":
            return self._redirect_error(redirect_uri, "unsupported_response_type", "只支持授权码", params, base_url)
        if (params.get("code_challenge_method") or "") != "S256" or not params.get("code_challenge"):
            return self._redirect_error(redirect_uri, "invalid_request", "需要 PKCE S256", params, base_url)
        resource = (params.get("resource") or "").strip()
        if not resource_matches(resource, base_url):
            return self._redirect_error(redirect_uri, "invalid_target", "resource 不是本 MCP 服务", params, base_url)
        txn = secrets.token_urlsafe(24)
        with self._lock:
            self._txns[txn] = {
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "state": params.get("state") or "",
                "code_challenge": params.get("code_challenge") or "",
                "scope": SCOPE,
                "resource": resource,
                "expires_at": time.time() + TXN_TTL_SECONDS,
                "attempts": 0,
            }
        return {
            "kind": "form",
            "txn": txn,
            "client_name": client.get("client_name") or client_id,
            "username": "",
            "error": "",
        }

    def submit_login(
        self,
        txn: str,
        username: str,
        password: str,
        client_ip: Optional[str],
        cancel: bool,
        base_url: str,
    ) -> Dict[str, Any]:
        self._ensure()
        record = self._txns.get(txn or "")
        if not record or record["expires_at"] < time.time():
            self._txns.pop(txn, None)
            raise OAuthError("invalid_request", "授权请求已过期，请从 AI 客户端重新发起")
        client = self._clients.get(record["client_id"]) or {}
        if cancel:
            self._txns.pop(txn, None)
            return self._redirect_error(
                record["redirect_uri"],
                "access_denied",
                "用户取消授权",
                {"state": record.get("state") or ""},
                base_url,
            )
        if record["attempts"] >= MAX_LOGIN_ATTEMPTS:
            self._txns.pop(txn, None)
            raise OAuthError("access_denied", "尝试次数过多，请从 AI 客户端重新发起")

        from django.contrib.auth import authenticate
        from django.db import close_old_connections

        close_old_connections()
        try:
            user = authenticate(username=username.strip(), password=password)
        finally:
            close_old_connections()
        if user is None or not user.is_active:
            record["attempts"] += 1
            logger.info("OAuth 授权页登录未通过")
            return {
                "kind": "form",
                "txn": txn,
                "client_name": client.get("client_name") or record["client_id"],
                "username": username.strip()[:150],
                "error": "账号或密码不正确。",
            }

        code = secrets.token_urlsafe(32)
        with self._lock:
            self._codes[code] = {
                "client_id": record["client_id"],
                "redirect_uri": record["redirect_uri"],
                "user_id": user.id,
                "code_challenge": record["code_challenge"],
                "scope": SCOPE,
                "resource": record.get("resource") or "",
                "client_ip": client_ip,
                "expires_at": time.time() + CODE_TTL_SECONDS,
            }
            self._txns.pop(txn, None)
        logger.info("OAuth 授权码已签发，用户 id=%s", user.id)
        return {
            "kind": "redirect",
            "client_name": client.get("client_name") or "AI 客户端",
            "location": _append_query(
                record["redirect_uri"],
                {
                    "code": code,
                    "state": record.get("state") or "",
                    "iss": base_url.rstrip("/"),
                },
            ),
        }

    def exchange(self, form: Dict[str, str], basic: Optional[Tuple[str, str]], base_url: str) -> Dict[str, Any]:
        self._ensure()
        client_id, client_secret = self._client_credentials(form, basic)
        client = self._require_client(client_id, client_secret)
        grant = form.get("grant_type") or ""
        resource = (form.get("resource") or "").strip()
        if not resource_matches(resource, base_url):
            raise OAuthError("invalid_target", "resource 不是本 MCP 服务")
        if grant == "authorization_code":
            return self._exchange_code(form, client_id, resource)
        if grant == "refresh_token":
            return self._exchange_refresh(form, client_id, resource)
        raise OAuthError("unsupported_grant_type", "只支持授权码和刷新凭证")

    def revoke(self, form: Dict[str, str], basic: Optional[Tuple[str, str]]) -> None:
        self._ensure()
        token = form.get("token") or ""
        if not token:
            return
        client_id, client_secret = self._client_credentials(form, basic)
        if client_id:
            self._require_client(client_id, client_secret)
        if token.startswith("mcp_rt_"):
            self._drop_refresh(token, client_id or None)
            return
        auth_manager.logout(token)

    def _exchange_code(self, form: Dict[str, str], client_id: str, resource: str) -> Dict[str, Any]:
        code = form.get("code") or ""
        with self._lock:
            record = self._codes.pop(code, None)
        if not record or record["expires_at"] < time.time():
            raise OAuthError("invalid_grant", "授权码无效或已使用")
        if record["client_id"] != client_id or (form.get("redirect_uri") or "") != record["redirect_uri"]:
            raise OAuthError("invalid_grant", "授权码与客户端或回调不匹配")
        verifier = form.get("code_verifier") or ""
        if not self._pkce_ok(verifier, record["code_challenge"]):
            raise OAuthError("invalid_grant", "PKCE 校验失败")
        if record.get("resource") and resource and resource != record["resource"]:
            raise OAuthError("invalid_target", "resource 与授权时不一致")
        return self._issue_tokens(record["user_id"], client_id, record.get("client_ip"))

    def _exchange_refresh(self, form: Dict[str, str], client_id: str, resource: str) -> Dict[str, Any]:
        presented = form.get("refresh_token") or ""
        key = _token_key(presented) if presented.startswith("mcp_rt_") else ""
        with self._lock:
            record = self._refresh.get(key)
        if not record or record.get("client_id") != client_id:
            raise OAuthError("invalid_grant", "刷新凭证无效")
        if record.get("expires_at", 0) < time.time():
            self._drop_refresh(presented, client_id)
            raise OAuthError("invalid_grant", "刷新凭证已过期")
        return self._issue_tokens(record["user_id"], client_id, None, refresh_token=presented)

    def _issue_tokens(
        self,
        user_id: int,
        client_id: str,
        client_ip: Optional[str],
        refresh_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        from django.contrib.auth.models import User
        from django.db import close_old_connections

        close_old_connections()
        try:
            user = User.objects.get(pk=user_id, is_active=True)
        except User.DoesNotExist as exc:
            raise OAuthError("invalid_grant", "用户已失效") from exc
        finally:
            close_old_connections()
        access = auth_manager.issue_session(user, client_ip=client_ip)
        if refresh_token is None:
            refresh_token = f"mcp_rt_{secrets.token_urlsafe(32)}"
        expires_at = time.time() + REFRESH_TTL_SECONDS
        with self._lock:
            self._prune_refresh()
            self._refresh[_token_key(refresh_token)] = {
                "user_id": user.id,
                "client_id": client_id,
                "scope": SCOPE,
                "expires_at": expires_at,
                "access_token": access,
            }
            self._save()
        return {
            "access_token": access,
            "token_type": "Bearer",
            "expires_in": DEFAULT_SESSION_TIMEOUT_SECONDS,
            "refresh_token": refresh_token,
            "scope": SCOPE,
        }

    def _drop_refresh(self, token: str, client_id: Optional[str]) -> None:
        key = _token_key(token) if token.startswith("mcp_rt_") else ""
        with self._lock:
            record = self._refresh.get(key)
            if not record:
                return
            if client_id and record.get("client_id") != client_id:
                return
            access = record.get("access_token")
            self._refresh.pop(key, None)
            self._save()
        if access:
            auth_manager.logout(access)

    def _evict_oldest_dynamic_clients(self) -> None:
        """动态客户端达到上限时按创建时间自动淘汰最旧记录，避免多端用户把名额打满。"""
        dynamic_items = [
            (cid, item) for cid, item in self._clients.items() if item.get("source") != "env"
        ]
        overflow = len(dynamic_items) - MAX_CLIENTS + 1
        if overflow <= 0:
            return
        dynamic_items.sort(key=lambda pair: (pair[1].get("created_at", 0), pair[0]))
        evicted_ids = {cid for cid, _ in dynamic_items[:overflow]}
        for cid in evicted_ids:
            self._clients.pop(cid, None)
        now = time.time()
        stale_refresh = [
            key
            for key, rec in self._refresh.items()
            if rec.get("client_id") in evicted_ids or rec.get("expires_at", 0) < now
        ]
        for key in stale_refresh:
            self._refresh.pop(key, None)

    def _prune_refresh(self) -> None:
        now = time.time()
        expired = [key for key, item in self._refresh.items() if item.get("expires_at", 0) < now]
        for key in expired:
            self._refresh.pop(key, None)
        if len(self._refresh) > MAX_REFRESH:
            ordered = sorted(self._refresh.items(), key=lambda item: item[1].get("expires_at", 0))
            for key, _item in ordered[: len(self._refresh) - MAX_REFRESH]:
                self._refresh.pop(key, None)

    def _pkce_ok(self, verifier: str, challenge: str) -> bool:
        if not verifier or not challenge or not (43 <= len(verifier) <= 128):
            return False
        try:
            verifier.encode("ascii")
            computed = pkce_s256(verifier)
        except Exception:
            return False
        return hmac.compare_digest(computed, challenge)

    def _redirect_ok(self, client: Dict[str, Any], redirect_uri: str) -> bool:
        if not redirect_uri or not redirect_uri_allowed(redirect_uri):
            return False
        if client.get("redirect_mode") == "exact":
            return redirect_uri in (client.get("redirect_uris") or [])
        return True

    def _redirect_error(
        self,
        redirect_uri: str,
        error: str,
        description: str,
        params: Dict[str, str],
        base_url: str,
    ) -> Dict[str, Any]:
        return {
            "kind": "redirect",
            "location": _append_query(
                redirect_uri,
                {
                    "error": error,
                    "error_description": description,
                    "state": params.get("state") or "",
                    "iss": base_url.rstrip("/"),
                },
            ),
        }

    def _client_credentials(
        self, form: Dict[str, str], basic: Optional[Tuple[str, str]]
    ) -> Tuple[str, str]:
        if basic:
            posted = (form.get("client_id") or "").strip()
            if posted and posted != basic[0]:
                raise OAuthError("invalid_client", "客户端不一致", status=401)
            return basic[0], basic[1]
        return (form.get("client_id") or "").strip(), form.get("client_secret") or ""

    def _require_client(self, client_id: str, client_secret: str) -> Dict[str, Any]:
        client = self._clients.get(client_id)
        if not client:
            raise OAuthError("invalid_client", "客户端不存在", status=401)
        if client.get("auth_method") == "none":
            return client
        digest = _hash_secret(client_secret, client.get("salt") or "")
        if not client_secret or not hmac.compare_digest(digest, client.get("secret_hash") or ""):
            raise OAuthError("invalid_client", "客户端密钥不正确", status=401)
        return client


oauth_provider = OAuthProvider()


def parse_basic_authorization(header: str) -> Optional[Tuple[str, str]]:
    """解析客户端的 Basic 凭证。不会把它当成 Django 用户密码。"""
    import base64

    if not header.startswith("Basic "):
        return None
    try:
        raw = header[6:].strip()
        raw += "=" * ((4 - len(raw) % 4) % 4)
        decoded = base64.b64decode(raw).decode("utf-8")
    except Exception:
        return None
    if ":" not in decoded:
        return None
    client_id, secret = decoded.split(":", 1)
    return urllib.parse.unquote(client_id), urllib.parse.unquote(secret)
