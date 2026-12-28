# -*- coding: utf-8 -*-
"""
单用户模式 (SINGLE_USER_MODE=true / MAX_USERS=1) 全入口约束回归测试。
"""
import json
import os
from io import StringIO
from unittest.mock import patch

from django.contrib import admin as django_admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.core.management import CommandError, call_command
from django.test import Client, RequestFactory, TestCase, override_settings

from apps.cartridges.models import CartridgeShareCode
from apps.common.services.single_user_service import (
    can_create_more_users,
    get_owner_user,
    resolve_default_user,
)
from apps.curriculum.models import Subject
from mcp_server.auth import MCPAuthManager

User = get_user_model()


@override_settings(SINGLE_USER_MODE=True, MAX_USERS=1, DEFAULT_OWNER_USERNAME="")
class SingleUserModeTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.rf = RequestFactory()

    def test_auth_status_and_first_run_setup_then_lock(self):
        # 1. 未初始化状态
        resp = self.client.get("/api/v1/auth/status/")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["single_user_mode"])
        self.assertEqual(data["max_users"], 1)
        self.assertFalse(data["initialized"])
        self.assertTrue(data["allow_setup"])
        self.assertNotIn("username", data)

        # 2. 首次初始化创建唯一所有者
        setup_resp = self.client.post(
            "/api/v1/auth/setup/",
            data=json.dumps({
                "username": "solo_owner",
                "password": "StrongPassword!987",
                "confirm_password": "StrongPassword!987",
                "email": "owner@example.com",
            }),
            content_type="application/json",
        )
        self.assertEqual(setup_resp.status_code, 201, setup_resp.content.decode())
        setup_data = setup_resp.json()
        self.assertTrue(setup_data["success"])
        self.assertEqual(setup_data["user"]["username"], "solo_owner")
        self.assertTrue(setup_data["user"]["is_superuser"])
        self.assertTrue(setup_data["session_id"])
        self.assertEqual(User.objects.count(), 1)

        # 3. 再次查询状态已锁定
        status_after = self.client.get("/api/v1/auth/status/").json()
        self.assertTrue(status_after["initialized"])
        self.assertFalse(status_after["allow_setup"])
        self.assertNotIn("username", status_after)

        # 4. 二次调用 setup 与 register 均返回 403
        second_setup = self.client.post(
            "/api/v1/auth/setup/",
            data=json.dumps({
                "username": "second_user",
                "password": "AnotherPassword!987",
                "confirm_password": "AnotherPassword!987",
            }),
            content_type="application/json",
        )
        self.assertEqual(second_setup.status_code, 403)
        self.assertEqual(User.objects.count(), 1)

        reg_resp = self.client.post(
            "/api/v1/auth/register/",
            data=json.dumps({"username": "third_user", "password": "ThirdPassword!987"}),
            content_type="application/json",
        )
        self.assertEqual(reg_resp.status_code, 403)
        self.assertEqual(User.objects.count(), 1)

    def test_admin_guards_user_creation_deletion_and_subject_matrix(self):
        user_admin = django_admin.site._registry[User]
        req = self.rf.get("/admin/auth/user/")

        # 0 用户时允许新增（unsaved superuser 模拟已登录超管检查）
        req.user = User(username="temp_super", is_superuser=True, is_staff=True)
        self.assertTrue(user_admin.has_add_permission(req))

        owner = User.objects.create_superuser(
            username="solo_owner",
            email="owner@example.com",
            password="StrongPassword!987",
        )
        req.user = owner

        # 1 用户时：隐藏模块、禁止新增、禁止删除唯一账号、save_model 拦截
        self.assertFalse(user_admin.has_module_permission(req))
        self.assertFalse(user_admin.has_add_permission(req))
        self.assertFalse(user_admin.has_delete_permission(req, owner))
        with self.assertRaises(PermissionDenied):
            user_admin.save_model(req, User(username="extra"), form=None, change=False)

        # 二元模型下 Group 已取消注册，用户管理采用 SimpleUserAdmin 并遵守单用户守卫
        self.assertNotIn(Group, django_admin.site._registry)

        # 学科表单在单用户模式下自动隐藏 owner（保存时自动归属当前用户），列表隐藏 get_user_display
        subject_admin = django_admin.site._registry[Subject]
        subject_req = self.rf.get("/admin/curriculum/subject/")
        subject_req.user = owner
        self.assertNotIn("get_user_display", subject_admin.get_list_display(subject_req))
        fieldset_fields = [f for _, opts in subject_admin.get_fieldsets(subject_req) for f in opts["fields"]]
        self.assertNotIn("owner", fieldset_fields)

        # 单用户模式下卡带分享口令后台入口隐藏
        share_code_admin = django_admin.site._registry[CartridgeShareCode]
        self.assertFalse(share_code_admin.has_module_permission(subject_req))

    def test_cli_init_single_user_and_createsuperuser_guards(self):
        # 环境变量缺失时不创建默认弱口令账号
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("INIT_ADMIN_USERNAME", None)
            os.environ.pop("INIT_ADMIN_PASSWORD", None)
            out = StringIO()
            call_command("init_single_user", "--from-env", stdout=out)
            self.assertEqual(User.objects.count(), 0)

        # 环境变量完整时创建唯一账号
        with patch.dict(
            os.environ,
            {
                "INIT_ADMIN_USERNAME": "env_owner",
                "INIT_ADMIN_PASSWORD": "StrongEnvPassword!987",
                "INIT_ADMIN_EMAIL": "env@example.com",
            },
            clear=False,
        ):
            call_command("init_single_user", "--from-env", stdout=StringIO())
            self.assertEqual(User.objects.count(), 1)
            # 再次执行保持幂等
            call_command("init_single_user", "--from-env", stdout=StringIO())
            self.assertEqual(User.objects.count(), 1)

        # 显式创建第二个账号被拒绝
        with self.assertRaises(CommandError):
            call_command(
                "init_single_user",
                "--username",
                "second_owner",
                "--password",
                "AnotherStrongPassword!987",
                stdout=StringIO(),
            )

        # createsuperuser 也被拦截
        with self.assertRaises(CommandError):
            call_command(
                "createsuperuser",
                "--noinput",
                "--username",
                "second_super",
                "--email",
                "s@example.com",
                stdout=StringIO(),
            )

        allowed, _ = can_create_more_users()
        self.assertFalse(allowed)

    def test_resolve_default_user_respects_setting_and_fallback(self):
        first = User.objects.create_superuser("first_owner", "f@example.com", "Pass!123456")
        second = User.objects.create_user("second_owner", "s@example.com", "Pass!123456")

        self.assertEqual(get_owner_user(), first)
        self.assertEqual(resolve_default_user(), first)
        self.assertEqual(resolve_default_user(second), second)

        with override_settings(DEFAULT_OWNER_USERNAME="second_owner"):
            self.assertEqual(get_owner_user(), second)

    def test_mcp_static_token_lazy_activation_after_first_boot(self):
        import tempfile

        static_tok = "mcp_tok_test_lazy_activation_123456"
        with tempfile.TemporaryDirectory() as tmpdir:
            auth_file = os.path.join(tmpdir, "auth.json")
            with patch.dict(
                os.environ,
                {"MCP_AUTH_FILE": auth_file, "MCP_STATIC_ADMIN_TOKEN": static_tok},
                clear=False,
            ):
                # MCP 先启动（此时 0 用户）
                manager = MCPAuthManager()
                self.assertIsNone(manager.validate_token(static_tok))

                # 随后通过 Web 向导创建唯一所有者
                owner = User.objects.create_superuser(
                    "late_owner", "late@example.com", "LateStrongPassword!987"
                )

                # 无需重启 MCP，静态 Token 自动惰性激活
                sess = manager.validate_token(static_tok)
                self.assertIsNotNone(sess)
                self.assertEqual(sess.user_id, owner.id)
                self.assertTrue(sess.is_permanent)
