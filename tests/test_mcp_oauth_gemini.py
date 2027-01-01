# -*- coding: utf-8 -*-
"""Gemini 网页端 OAuth：无 cookie 的两次请求仍能用同一访问凭证查题库。"""
import asyncio
import base64
import json
import os
import re
import tempfile
import urllib.parse
from html import unescape

from django.contrib.auth.models import User
from django.test import TransactionTestCase

from mcp_server import create_mcp_server
from mcp_server.auth import auth_manager
from mcp_server.oauth_server import (
    content_security_policy,
    oauth_provider,
    pkce_s256,
    public_base_url,
    redirect_uri_allowed,
)
from mcp_server.transport.app import create_hybrid_mcp_app
from mcp_server.transport.middleware import MCPAuthASGIApp, _is_protected_mcp_path

PASSWORD = "oauth-test-pass-not-a-real-user"
WRONG_PASSWORD = "wrong-oauth-secret-value"
REDIRECT = "https://oauth-redirect.googleusercontent.com/r/gemini-test"
VERIFIER = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"


def _bounce_url(page: bytes) -> str:
    match = re.search(br'id="continue" href="([^"]+)"', page)
    if not match:
        raise AssertionError(page[:500])
    return unescape(match.group(1).decode())


def _form_action(policy: str) -> str:
    for part in policy.split(";"):
        text = part.strip()
        if text.startswith("form-action "):
            return text[len("form-action "):]
    return ""


def _request(app, method, path, *, query=b"", headers=None, body=b"", host=b"testserver"):
    status = {}
    response_headers = []
    payload = bytearray()
    sent = {"done": False}
    header_list = [(b"host", host)]
    for key, value in headers or []:
        header_list.append((key, value))

    async def receive():
        if sent["done"]:
            return {"type": "http.request", "body": b"", "more_body": False}
        sent["done"] = True
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message):
        if message["type"] == "http.response.start":
            status["code"] = message["status"]
            response_headers.extend(message.get("headers") or [])
        elif message["type"] == "http.response.body":
            payload.extend(message.get("body") or b"")

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("utf-8"),
        "query_string": query,
        "headers": header_list,
        "client": ("127.0.0.1", 4321),
        "server": ("testserver", 80),
        "root_path": "",
    }
    asyncio.run(app(scope, receive, send))
    mapped = {}
    cookies = []
    for key, value in response_headers:
        name = key.decode("latin1").lower()
        text = value.decode("latin1")
        if name == "set-cookie":
            cookies.append(text)
        else:
            mapped[name] = text
    return status.get("code"), mapped, bytes(payload), cookies


class GeminiOAuthTests(TransactionTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._saved_env = {}
        for key in (
            "MCP_OAUTH_FILE",
            "MCP_OAUTH_CLIENT_ID",
            "MCP_OAUTH_CLIENT_SECRET",
            "MCP_OAUTH_ALLOW_LOOPBACK",
            "MCP_PUBLIC_BASE_URL",
            "MCP_HTTPS_HOSTS",
            "MCP_OAUTH_ALLOWED_REDIRECTS",
            "MCP_OAUTH_REDIRECTS_FILE",
        ):
            self._saved_env[key] = os.environ.get(key)
            os.environ.pop(key, None)
        self.oauth_file = os.path.join(self.tmp.name, "oauth.json")
        self.redirects_file = os.path.join(self.tmp.name, "redirects.txt")
        os.environ["MCP_OAUTH_FILE"] = self.oauth_file
        os.environ["MCP_OAUTH_REDIRECTS_FILE"] = self.redirects_file
        oauth_provider.reset(self.oauth_file)
        self.server = create_mcp_server()
        self.app = create_hybrid_mcp_app(self.server)
        self.user = User.objects.create_superuser(
            "oauth_student", "oauth@example.com", PASSWORD
        )
        self.issued_tokens = []

    def tearDown(self):
        for token in self.issued_tokens:
            auth_manager.logout(token)
        for key, value in self._saved_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        oauth_provider.reset(None)
        self.tmp.cleanup()

    def test_pkce_s256_matches_rfc7636_vector(self):
        self.assertEqual(pkce_s256(VERIFIER), "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM")

    def test_public_host_in_discovery_is_https(self):
        os.environ["MCP_HTTPS_HOSTS"] = "mcp.example.test"
        scope = {"scheme": "http", "headers": [(b"host", b"mcp.example.test:48084")]}
        self.assertEqual(public_base_url(scope), "https://mcp.example.test")
        os.environ["MCP_PUBLIC_BASE_URL"] = "https://example.test/mcp-root"
        self.assertEqual(public_base_url(scope), "https://example.test/mcp-root")

    def test_discovery_and_unauthorized_mcp_advertise_oauth(self):
        status, _, body, _ = _request(self.app, "GET", "/.well-known/oauth-authorization-server")
        self.assertEqual(status, 200)
        meta = json.loads(body)
        self.assertEqual(meta["issuer"], "http://testserver")
        self.assertIn("code", meta["response_types_supported"])
        self.assertIn("authorization_code", meta["grant_types_supported"])
        self.assertIn("refresh_token", meta["grant_types_supported"])
        self.assertEqual(meta["code_challenge_methods_supported"], ["S256"])
        self.assertTrue(meta["authorization_endpoint"].endswith("/oauth/authorize"))
        self.assertTrue(meta["token_endpoint"].endswith("/oauth/token"))
        self.assertTrue(meta["registration_endpoint"].endswith("/oauth/register"))

        status, _, body, _ = _request(self.app, "GET", "/.well-known/openid-configuration")
        self.assertEqual(json.loads(body)["registration_endpoint"], meta["registration_endpoint"])

        status, _, body, _ = _request(self.app, "GET", "/.well-known/oauth-protected-resource/mcp")
        resource = json.loads(body)
        self.assertEqual(resource["resource"], "http://testserver/mcp")
        self.assertEqual(resource["authorization_servers"], ["http://testserver"])
        self.assertEqual(resource["scopes_supported"], ["mcp"])

        status, headers, body, _ = _request(self.app, "POST", "/mcp", body=b"{}")
        self.assertEqual(status, 401)
        self.assertIn("/.well-known/oauth-protected-resource", headers["www-authenticate"])
        self.assertIn('scope="mcp"', headers["www-authenticate"])
        self.assertNotIn(PASSWORD, body.decode())
        self.assertTrue(_is_protected_mcp_path("/mcp"))
        self.assertTrue(_is_protected_mcp_path("/sse"))
        self.assertFalse(_is_protected_mcp_path("/exports/abc/demo.spritedeck"))
        self.assertFalse(_is_protected_mcp_path("/oauth/token"))

    def test_rejects_redirect_outside_gemini_allowlist(self):
        status, _, body, _ = _request(
            self.app,
            "POST",
            "/oauth/register",
            headers=[(b"content-type", b"application/json")],
            body=json.dumps({"redirect_uris": ["https://evil.example/callback"]}).encode(),
        )
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body)["error"], "invalid_redirect_uri")

        client = self._register()
        status, headers, body, _ = _request(
            self.app,
            "GET",
            "/oauth/authorize",
            query=urllib.parse.urlencode(
                {
                    "response_type": "code",
                    "client_id": client["client_id"],
                    "redirect_uri": "https://evil.example/callback",
                    "code_challenge": pkce_s256(VERIFIER),
                    "code_challenge_method": "S256",
                    "state": "st",
                }
            ).encode(),
        )
        self.assertEqual(status, 400)
        self.assertNotIn("location", headers)
        self.assertNotIn("https://evil.example", headers.get("location", ""))

    def test_https_and_loopback_callbacks_are_allowed(self):
        gemini = "https://oauth-redirect.googleusercontent.com/r/user_bound_custom-mcp-abc"
        self.assertTrue(redirect_uri_allowed(gemini))
        self.assertTrue(redirect_uri_allowed("https://oauth-redirect.googleusercontent.com/a/gemini"))
        self.assertTrue(redirect_uri_allowed("https://vertexaisearch.cloud.google.com/oauth-redirect"))
        self.assertTrue(redirect_uri_allowed("http://127.0.0.1:53123/callback"))
        self.assertTrue(redirect_uri_allowed("http://localhost:3000/oauth/callback"))
        self.assertTrue(redirect_uri_allowed("https://localhost/cb"))
        self.assertTrue(redirect_uri_allowed("https://grok.com/connectors-oauth-exchange-code"))
        self.assertTrue(redirect_uri_allowed("https://grok.com/connectors-oauth-exchange-code/"))
        self.assertTrue(redirect_uri_allowed("https://chatgpt.com/connector_platform_oauth_redirect"))
        self.assertTrue(redirect_uri_allowed("https://chatgpt.com/connector_platform_oauth_redirect/"))
        self.assertTrue(redirect_uri_allowed("https://chatgpt.com/connector/oauth/abc123"))
        self.assertTrue(redirect_uri_allowed("https://claude.ai/api/mcp/auth_callback"))
        self.assertTrue(redirect_uri_allowed("https://claude.com/api/mcp/auth_callback/"))
        self.assertTrue(redirect_uri_allowed("https://vscode.dev/redirect"))
        self.assertTrue(redirect_uri_allowed("https://vscode.dev/redirect/"))
        self.assertTrue(redirect_uri_allowed("https://www.cursor.com/agents/mcp/oauth/callback"))
        self.assertTrue(redirect_uri_allowed("cursor://anysphere.cursor-mcp/oauth/callback"))
        self.assertTrue(redirect_uri_allowed("vscode://oauth/callback"))
        self.assertTrue(redirect_uri_allowed("trae://mcp/oauth/callback"))
        self.assertTrue(redirect_uri_allowed("windsurf://mcp/oauth/callback"))
        self.assertTrue(redirect_uri_allowed("claude://mcp/oauth/callback"))
        self.assertTrue(redirect_uri_allowed("cherrystudio://mcp/oauth/callback"))
        self.assertFalse(redirect_uri_allowed("https://grok.com/other"))
        self.assertFalse(redirect_uri_allowed("https://chatgpt.com/other"))
        self.assertFalse(redirect_uri_allowed("https://claude.ai/other"))
        self.assertFalse(redirect_uri_allowed("https://vscode.dev/other"))
        self.assertFalse(redirect_uri_allowed("https://www.cursor.com/other"))
        self.assertFalse(redirect_uri_allowed("cursor://anysphere.cursor-mcp/other"))
        self.assertFalse(redirect_uri_allowed("vscode://?a=1"))
        self.assertFalse(redirect_uri_allowed("https://evil.example/callback"))
        self.assertFalse(redirect_uri_allowed("http://127.0.0.1.evil.example/callback"))
        policy = content_security_policy()
        self.assertIn("form-action 'self' https://oauth-redirect.googleusercontent.com", policy)
        self.assertIn("https://grok.com", policy)
        self.assertIn("https://chatgpt.com", policy)
        self.assertIn("https://claude.ai", policy)
        self.assertIn("https://claude.com", policy)
        self.assertIn("https://vscode.dev", policy)
        self.assertIn("https://www.cursor.com", policy)
        self.assertIn("vscode:", policy)
        self.assertIn("trae:", policy)
        self.assertIn("cherrystudio:", policy)
        self.assertIn("http://localhost:*", policy)

        grok = self._register(redirect_uris=["https://grok.com/connectors-oauth-exchange-code/"])
        self.assertEqual(grok["redirect_uris"], ["https://grok.com/connectors-oauth-exchange-code/"])
        chatgpt = self._register(redirect_uris=["https://chatgpt.com/connector_platform_oauth_redirect"])
        self.assertEqual(chatgpt["redirect_uris"], ["https://chatgpt.com/connector_platform_oauth_redirect"])
        cursor = self._register(
            redirect_uris=[
                "cursor://anysphere.cursor-mcp/oauth/callback",
                "https://www.cursor.com/agents/mcp/oauth/callback",
                "http://localhost:8787/callback",
            ]
        )
        self.assertEqual(len(cursor["redirect_uris"]), 3)

    def test_redirect_file_adds_a_connector_without_code_change(self):
        partner = "https://partner.example/oauth/callback"
        self.assertFalse(redirect_uri_allowed(partner))
        with open(self.redirects_file, "w", encoding="utf-8") as handle:
            handle.write("# 新连接器\n")
            handle.write(partner + "\n")
            handle.write("https://*\n")
            handle.write("*\n")
        self.assertTrue(redirect_uri_allowed(partner))
        self.assertFalse(redirect_uri_allowed("https://partner.example/other"))
        self.assertFalse(redirect_uri_allowed("https://evil.example/callback"))
        self.assertIn("https://partner.example", content_security_policy())

        with open(self.redirects_file, "w", encoding="utf-8") as handle:
            handle.write("https://partner.example\n")
        self.assertTrue(redirect_uri_allowed("https://partner.example/any/path"))
        self.assertFalse(redirect_uri_allowed("https://partner.example.evil/any/path"))

        client = self._register(redirect_uris=["http://127.0.0.1:9/callback"])
        status, _, page, _ = _request(
            self.app,
            "GET",
            "/oauth/authorize",
            query=urllib.parse.urlencode(
                {
                    "response_type": "code",
                    "client_id": client["client_id"],
                    "redirect_uri": "http://127.0.0.1:9/callback",
                    "code_challenge": pkce_s256(VERIFIER),
                    "code_challenge_method": "S256",
                }
            ).encode(),
        )
        self.assertEqual(status, 200)
        self.assertIn("授权访问 轻灵题库 SpriteDeck", page.decode())

    def test_login_survives_two_cookieless_requests(self):
        client = self._register()
        challenge = pkce_s256(VERIFIER)
        status, headers, page, cookies = _request(
            self.app,
            "GET",
            "/oauth/authorize",
            query=urllib.parse.urlencode(
                {
                    "response_type": "code",
                    "client_id": client["client_id"],
                    "redirect_uri": REDIRECT,
                    "code_challenge": challenge,
                    "code_challenge_method": "S256",
                    "state": "gemini-state",
                    "resource": "http://testserver/mcp",
                    "scope": "mcp",
                }
            ).encode(),
        )
        self.assertEqual(status, 200)
        self.assertEqual(cookies, [])
        form_action = _form_action(headers["content-security-policy"])
        self.assertIn("'self'", form_action)
        self.assertIn("https://oauth-redirect.googleusercontent.com", form_action)
        self.assertIn("http://127.0.0.1:*", form_action)
        self.assertIn("https://localhost:*", form_action)
        self.assertNotEqual(form_action, "'self'")
        txn = re.search(r'name="txn" value="([^"]+)"', page.decode()).group(1)

        status, headers, page, cookies = _request(
            self.app,
            "POST",
            "/oauth/authorize",
            headers=[(b"content-type", b"application/x-www-form-urlencoded")],
            body=urllib.parse.urlencode(
                {"txn": txn, "username": "oauth_student", "password": WRONG_PASSWORD}
            ).encode(),
        )
        self.assertEqual(status, 200)
        self.assertNotIn("location", headers)
        self.assertIn("账号或密码不正确", page.decode())
        self.assertNotIn(WRONG_PASSWORD, page.decode())
        self.assertEqual(cookies, [])

        status, headers, page, cookies = _request(
            self.app,
            "POST",
            "/oauth/authorize",
            headers=[(b"content-type", b"application/x-www-form-urlencoded")],
            body=urllib.parse.urlencode(
                {"txn": txn, "username": "oauth_student", "password": PASSWORD}
            ).encode(),
        )
        self.assertEqual(status, 200)
        self.assertEqual(cookies, [])
        self.assertNotIn("location", headers)
        self.assertIn(b"window.top.location.replace", page)
        self.assertIn(b'target="_top"', page)
        self.assertIn("script-src 'nonce-", headers["content-security-policy"])
        self.assertTrue(headers["refresh"].startswith("0;url=" + REDIRECT))
        location = _bounce_url(page)
        self.assertTrue(location.startswith(REDIRECT))
        parsed = urllib.parse.urlsplit(location)
        query = dict(urllib.parse.parse_qsl(parsed.query))
        self.assertEqual(query["state"], "gemini-state")
        self.assertEqual(query["iss"], "http://testserver")
        self.assertNotIn(PASSWORD, location)
        self.assertNotIn(PASSWORD, page.decode())

        basic = base64.b64encode(f"{client['client_id']}:{client['client_secret']}".encode()).decode()
        status, _, body, cookies = _request(
            self.app,
            "POST",
            "/oauth/token",
            headers=[
                (b"content-type", b"application/x-www-form-urlencoded"),
                (b"authorization", f"Basic {basic}".encode()),
            ],
            body=urllib.parse.urlencode(
                {
                    "grant_type": "authorization_code",
                    "code": query["code"],
                    "redirect_uri": REDIRECT,
                    "code_verifier": VERIFIER,
                    "resource": "http://testserver/mcp",
                }
            ).encode(),
        )
        self.assertEqual(status, 200, body)
        self.assertEqual(cookies, [])
        token_body = json.loads(body)
        access = token_body["access_token"]
        refresh = token_body["refresh_token"]
        self.issued_tokens.append(access)
        self.assertTrue(access.startswith("mcp_tok_"))
        self.assertTrue(refresh.startswith("mcp_rt_"))
        self.assertEqual(token_body["token_type"], "Bearer")
        self.assertNotIn(PASSWORD, body.decode())
        self.assertNotIn(client["client_secret"], open(self.oauth_file, encoding="utf-8").read())
        self.assertNotIn(PASSWORD, open(self.oauth_file, encoding="utf-8").read())
        if os.path.isfile(auth_manager.storage_file):
            self.assertNotIn(PASSWORD, open(auth_manager.storage_file, encoding="utf-8").read())

        status, _, again, _ = _request(
            self.app,
            "POST",
            "/oauth/token",
            headers=[
                (b"content-type", b"application/x-www-form-urlencoded"),
                (b"authorization", f"Basic {basic}".encode()),
            ],
            body=urllib.parse.urlencode(
                {
                    "grant_type": "authorization_code",
                    "code": query["code"],
                    "redirect_uri": REDIRECT,
                    "code_verifier": VERIFIER,
                }
            ).encode(),
        )
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(again)["error"], "invalid_grant")

        gate = self._identity_gate()
        first = self._call_as(gate, access, "/mcp/status")
        second = self._call_as(gate, access, "/mcp/models")
        self.assertEqual(first["authenticated"], True)
        self.assertEqual(first["username"], "oauth_student")
        self.assertEqual(first["user_id"], self.user.id)
        self.assertIn("ExamQuestion", second)
        self.assertNotIn("AUTHENTICATION_REQUIRED", second)

        status, _, _, _ = _request(
            gate,
            "GET",
            "/mcp/status",
            headers=[(b"cookie", b"sessionid=not-a-login")],
        )
        self.assertEqual(status, 401)

        status, _, refreshed, cookies = _request(
            self.app,
            "POST",
            "/oauth/token",
            headers=[(b"content-type", b"application/x-www-form-urlencoded")],
            body=urllib.parse.urlencode(
                {
                    "grant_type": "refresh_token",
                    "refresh_token": refresh,
                    "client_id": client["client_id"],
                    "client_secret": client["client_secret"],
                }
            ).encode(),
        )
        self.assertEqual(status, 200)
        self.assertEqual(cookies, [])
        refreshed_body = json.loads(refreshed)
        self.assertEqual(refreshed_body["refresh_token"], refresh)
        self.assertNotEqual(refreshed_body["access_token"], access)
        self.issued_tokens.append(refreshed_body["access_token"])
        third = self._call_as(gate, refreshed_body["access_token"], "/mcp/status")
        self.assertEqual(third["username"], "oauth_student")

    def test_env_client_accepts_gemini_redirect(self):
        os.environ["MCP_OAUTH_CLIENT_ID"] = "gemini-pre-registered"
        os.environ["MCP_OAUTH_CLIENT_SECRET"] = "env-client-secret-for-test"
        oauth_provider.reset(self.oauth_file)
        status, _, page, _ = _request(
            self.app,
            "GET",
            "/oauth/authorize",
            query=urllib.parse.urlencode(
                {
                    "response_type": "code",
                    "client_id": "gemini-pre-registered",
                    "redirect_uri": REDIRECT,
                    "code_challenge": pkce_s256(VERIFIER),
                    "code_challenge_method": "S256",
                }
            ).encode(),
        )
        self.assertEqual(status, 200)
        self.assertIn("授权访问 轻灵题库 SpriteDeck", page.decode())
        stored = open(self.oauth_file, encoding="utf-8").read()
        self.assertNotIn("env-client-secret-for-test", stored)

    def _register(self, redirect_uris=None):
        status, _, body, _ = _request(
            self.app,
            "POST",
            "/oauth/register",
            headers=[(b"content-type", b"application/json")],
            body=json.dumps(
                {
                    "client_name": "Gemini",
                    "redirect_uris": redirect_uris or [REDIRECT],
                    "grant_types": ["authorization_code", "refresh_token"],
                    "response_types": ["code"],
                    "token_endpoint_auth_method": "client_secret_basic",
                }
            ).encode(),
        )
        self.assertEqual(status, 201, body)
        return json.loads(body)

    def _identity_gate(self):
        server = self.server

        async def inner(scope, receive, send):
            while True:
                message = await receive()
                if not message.get("more_body", False):
                    break
            if scope["path"].endswith("/models"):
                result = await server.call_tool("django_list_models", {})
                text = result.content[0].text
            else:
                result = await server.call_tool("django_auth_status", {})
                text = result.content[0].text
            payload = text.encode("utf-8")
            await send(
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [
                        (b"content-type", b"application/json; charset=utf-8"),
                        (b"content-length", str(len(payload)).encode()),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": payload, "more_body": False})

        return MCPAuthASGIApp(inner)

    def _call_as(self, app, token, path):
        status, headers, body, cookies = _request(
            app,
            "GET",
            path,
            headers=[(b"authorization", f"Bearer {token}".encode())],
        )
        self.assertEqual(status, 200, body)
        self.assertEqual(cookies, [])
        self.assertNotIn("set-cookie", headers)
        text = body.decode()
        if text.startswith("{") or text.startswith("["):
            return json.loads(text)
        return text
