# -*- coding: utf-8 -*-
"""OSS 单用户版个人持久化 MCP Bearer Token 接口、哈希存储与秒级撤销测试。"""
import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from apps.common.models import MCPAccessToken
from mcp_server.auth import auth_manager

User = get_user_model()


class MCPPersonalTokenOSSTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser(
            username="owner",
            email="owner@example.com",
            password="OwnerStrongPass!2026",
        )
        self.anon = Client()
        self.authed = Client()
        self.authed.force_login(self.owner)

    def test_anonymous_is_blocked(self):
        for method in ("get", "post", "delete"):
            resp = getattr(self.anon, method)("/api/v1/auth/mcp-token/")
            self.assertEqual(resp.status_code, 401)

    def test_lifecycle_hash_only_rotate_and_revoke(self):
        with patch.dict(os.environ, {"MCP_PUBLIC_BASE_URL": "https://mcp.example.com"}):
            st = self.authed.get("/api/v1/auth/mcp-token/").json()
            self.assertEqual(st["mcp_url"], "https://mcp.example.com/mcp")
            self.assertFalse(st["has_token"])

            created = self.authed.post("/api/v1/auth/mcp-token/")
            self.assertEqual(created.status_code, 201)
            tok1 = created.json()["token"]
            self.assertTrue(tok1.startswith("mcp_pat_"))

            rec = MCPAccessToken.objects.get(user=self.owner)
            self.assertNotEqual(rec.token_hash, tok1)
            self.assertEqual(len(rec.token_hash), 64)

            st2 = self.authed.get("/api/v1/auth/mcp-token/").json()
            self.assertTrue(st2["has_token"])
            self.assertNotIn("token", st2)

            sess = auth_manager.validate_token(tok1)
            self.assertIsNotNone(sess)
            self.assertEqual(sess.username, "owner")
            self.assertNotIn(tok1, auth_manager._sessions)

            tok2 = self.authed.post("/api/v1/auth/mcp-token/").json()["token"]
            self.assertIsNone(auth_manager.validate_token(tok1))
            self.assertIsNotNone(auth_manager.validate_token(tok2))

            deleted = self.authed.delete("/api/v1/auth/mcp-token/").json()
            self.assertTrue(deleted["revoked"])
            self.assertIsNone(auth_manager.validate_token(tok2))
