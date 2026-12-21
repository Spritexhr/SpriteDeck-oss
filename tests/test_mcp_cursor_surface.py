# -*- coding: utf-8 -*-
"""Cursor 可见的 MCP 工具面：注解、公开列表、失败标记与凭证不回显。"""
import asyncio
import json

from django.contrib.auth.models import User
from django.test import TransactionTestCase

from mcp_server import create_mcp_server


class CursorSurfaceTests(TransactionTestCase):
    def setUp(self):
        self.server = create_mcp_server()

    def test_public_list_hides_eval_and_marks_read_and_write(self):
        tools = asyncio.run(self.server.list_tools())
        names = [tool.name for tool in tools]
        self.assertNotIn("django_eval_orm", names)
        self.assertIsNotNone(self.server._tool_manager.get_tool("django_eval_orm"))

        query = next(tool for tool in tools if tool.name == "django_query")
        self.assertEqual(query.title, "查询记录")
        self.assertTrue(query.annotations.read_only_hint)
        self.assertFalse(query.annotations.destructive_hint)
        self.assertFalse(query.annotations.open_world_hint)

        mutate = next(tool for tool in tools if tool.name == "django_mutate")
        self.assertFalse(mutate.annotations.read_only_hint)
        self.assertTrue(mutate.annotations.destructive_hint)
        self.assertFalse(mutate.annotations.open_world_hint)

        answer = next(tool for tool in tools if tool.name == "django_set_question_answer")
        self.assertTrue(answer.annotations.idempotent_hint)
        self.assertFalse(answer.annotations.destructive_hint)

    def test_query_schema_describes_filters_limit_and_token(self):
        query = self.server._tool_manager.get_tool("django_query")
        props = query.parameters["properties"]
        self.assertIn("字段查找", props["filters"]["description"])
        self.assertIn("默认 5", props["limit"]["description"])
        self.assertIn("留空", props["token"]["description"])

        mutate = self.server._tool_manager.get_tool("django_mutate")
        action = mutate.parameters["properties"]["action"]
        self.assertEqual(set(action["enum"]), {"create", "update", "delete"})

        mindmap = self.server._tool_manager.get_tool("django_mindmap_manage")
        actions = set(mindmap.parameters["properties"]["action"]["enum"])
        self.assertEqual(
            actions,
            {"create", "save", "update", "delete", "link_mistake", "node_mistakes"},
        )

        intake = self.server._tool_manager.get_tool("django_intake_mistake")
        self.assertIn("data:image", intake.parameters["properties"]["image_path"]["description"])

    def test_auth_failure_is_protocol_error_and_compact(self):
        result = asyncio.run(self.server.call_tool("django_list_models", {}))
        self.assertTrue(result.is_error)
        text = result.content[0].text
        self.assertNotIn("\n", text)
        data = json.loads(text)
        self.assertEqual(data["error_type"], "AUTHENTICATION_REQUIRED")
        self.assertNotIn("?token=", data["hint"])
        self.assertNotIn("django_auth_login", data["hint"])

    def test_login_response_does_not_echo_token(self):
        User.objects.create_user("cursor_student", password="pw-cursor-1")
        result = asyncio.run(
            self.server.call_tool(
                "django_auth_login",
                {"username": "cursor_student", "password": "pw-cursor-1"},
            )
        )
        self.assertFalse(result.is_error)
        data = json.loads(result.content[0].text)
        self.assertTrue(data["success"])
        self.assertNotIn("token", data)
        self.assertEqual(data["user"]["username"], "cursor_student")
