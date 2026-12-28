# -*- coding: utf-8 -*-
"""
二元用户模型（超级管理员 / 普通用户）与历史废弃用户组清理单元测试
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase

from apps.common.services.group_service import (
    LEGACY_GROUP_NAMES,
    assign_user_to_group,
    cleanup_legacy_groups,
    get_groups_summary,
    normalize_group_key,
    setup_all_groups,
)

User = get_user_model()


class BinaryUserRoleTestCase(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(username="test_admin", password="password123")
        self.user = User.objects.create_user(username="test_user", password="password123")

    def test_cleanup_legacy_groups_and_setup_idempotent(self):
        """历史三角色用户组应被彻底清理，且 setup_all_groups 保持幂等"""
        for name in LEGACY_GROUP_NAMES:
            g, _ = Group.objects.get_or_create(name=name)
            self.user.groups.add(g)

        results = setup_all_groups()
        self.assertEqual([r["code"] for r in results], ["superuser", "user"])
        self.assertEqual(Group.objects.filter(name__in=LEGACY_GROUP_NAMES).count(), 0)
        self.assertEqual(self.user.groups.count(), 0)

        # 再次执行应保持幂等
        cleaned = cleanup_legacy_groups()
        self.assertEqual(cleaned["removed_count"], 0)
        self.assertEqual(get_groups_summary(), [])

    def test_assign_user_compat_without_creating_groups(self):
        """兼容入口不再创建任何 Django Group，仅按需开启 is_staff"""
        ok, msg = assign_user_to_group("test_user", "备考学员组")
        self.assertTrue(ok)
        self.assertIn("二元模型", msg)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_staff)
        self.assertEqual(self.user.groups.count(), 0)

    def test_normalize_group_key(self):
        """历史三角色别名统一归一化为普通用户 ('user')"""
        self.assertEqual(normalize_group_key("students"), "user")
        self.assertEqual(normalize_group_key("备考学员组"), "user")
        self.assertEqual(normalize_group_key("教研组"), "user")
        self.assertEqual(normalize_group_key("observers"), "user")
        self.assertEqual(normalize_group_key("user"), "user")
        self.assertIsNone(normalize_group_key("non_existent_role"))


class MCPBinaryAuthTestCase(TestCase):
    """MCP 二元权限守卫与行级学科归属测试"""

    def setUp(self):
        self.admin = User.objects.create_superuser(username="mcp_admin", password="password123")
        self.user_a = User.objects.create_user(username="mcp_user_a", password="password123")
        self.user_b = User.objects.create_user(username="mcp_user_b", password="password123")
        self.inactive = User.objects.create_user(
            username="mcp_inactive", password="password123", is_active=False
        )

    def test_binary_model_and_subject_owner_guard(self):
        from exams.models import Cartridge, ExamQuestion, MistakeRecord, Subject
        from mcp_server.auth import auth_manager

        # 普通用户零 Group 即可访问/维护全部业务与卡带模型
        for cls in (ExamQuestion, MistakeRecord, Subject, Cartridge):
            for act in ("view", "add", "change", "delete"):
                ok, _ = auth_manager.check_model_perm(self.user_a, cls, act)
                self.assertTrue(ok, f"{cls.__name__}.{act} 应该对普通用户放行")

        # 普通用户不能操作 User / Group 等系统模型
        ok_user_model, _ = auth_manager.check_model_perm(self.user_a, User, "change")
        self.assertFalse(ok_user_model)
        ok_group_model, _ = auth_manager.check_model_perm(self.user_a, Group, "delete")
        self.assertFalse(ok_group_model)

        # 已禁用账号一律拒绝
        ok_inactive, _ = auth_manager.check_model_perm(self.inactive, MistakeRecord, "add")
        self.assertFalse(ok_inactive)

        # 学科归属校验：本人放行、他人拦截、超管全放行
        sub_a = Subject.objects.create(name="高数A", code="math2", owner=self.user_a)
        self.assertTrue(auth_manager.check_subject_access(self.user_a, sub_a)[0])
        self.assertFalse(auth_manager.check_subject_access(self.user_b, sub_a)[0])
        self.assertTrue(auth_manager.check_subject_access(self.admin, sub_a)[0])

        # 超管可操作任意系统模型
        self.assertTrue(auth_manager.check_model_perm(self.admin, User, "change")[0])


class AdminLoginCsrfRecoveryTestCase(TestCase):
    """Django Admin 登录页重复提交/过期 CSRF 令牌的优雅恢复与安全边界测试"""

    def setUp(self):
        self.admin = User.objects.create_superuser(username="csrf_admin", password="password123")
        self.normal_non_staff = User.objects.create_user(
            username="csrf_non_staff", password="password123", is_staff=False
        )

    @staticmethod
    def _extract_csrf_token(html: str) -> str:
        import re
        match = re.search(r'name=["\']csrfmiddlewaretoken["\']\s+value=["\']([^"\']+)["\']', html)
        assert match is not None, "登录页 HTML 中未找到 csrfmiddlewaretoken"
        return match.group(1)

    def test_admin_login_duplicate_post_after_login_redirects_instead_of_403(self):
        """模拟移动端双击/重复提交登录：首次成功轮换 csrftoken 后，携带旧令牌的重复 POST 应直接跳进后台而非报 403"""
        client = self.client_class(enforce_csrf_checks=True)
        get_resp = client.get("/admin/login/?next=/admin/")
        self.assertEqual(get_resp.status_code, 200)
        old_token = self._extract_csrf_token(get_resp.content.decode("utf-8"))

        # 第一次提交成功登录并轮换 csrftoken Cookie
        first_post = client.post(
            "/admin/login/?next=/admin/",
            {
                "username": "csrf_admin",
                "password": "password123",
                "csrfmiddlewaretoken": old_token,
                "next": "/admin/",
            },
        )
        self.assertEqual(first_post.status_code, 302)
        self.assertEqual(first_post["Location"], "/admin/")

        # 第二次重复提交（或刷新 403 页重新提交表单）：携带旧表单 token + 轮换后的新 csrftoken Cookie
        second_post = client.post(
            "/admin/login/?next=/admin/",
            {
                "username": "csrf_admin",
                "password": "password123",
                "csrfmiddlewaretoken": old_token,
                "next": "/admin/",
            },
        )
        self.assertEqual(second_post.status_code, 302)
        self.assertEqual(second_post["Location"], "/admin/")

    def test_admin_login_stale_csrf_when_unauthenticated_redirects_to_fresh_login(self):
        """未登录状态下携带过期/不匹配 CSRF 令牌提交登录页，应重定向回新登录页而非死锁 403，且绝不完成登录"""
        client = self.client_class(enforce_csrf_checks=True)
        get_resp = client.get("/admin/login/?next=/admin/auth/user/")
        self.assertEqual(get_resp.status_code, 200)

        stale_post = client.post(
            "/admin/login/?next=/admin/auth/user/",
            {
                "username": "csrf_admin",
                "password": "password123",
                "csrfmiddlewaretoken": "stale_invalid_token_value",
                "next": "/admin/auth/user/",
            },
        )
        self.assertEqual(stale_post.status_code, 302)
        self.assertEqual(stale_post["Location"], "/admin/login/?next=%2Fadmin%2Fauth%2Fuser%2F")
        # 安全底线：必须未完成登录
        self.assertNotIn("_auth_user_id", client.session)

    def test_admin_login_csrf_failure_rejects_external_next_redirect(self):
        """开放重定向防护：恶意外部 next 参数在 CSRF 恢复跳转时必须被丢弃"""
        client = self.client_class(enforce_csrf_checks=True)
        get_resp = client.get("/admin/login/")
        old_token = self._extract_csrf_token(get_resp.content.decode("utf-8"))

        # 未登录 + 恶意 next
        unauth_post = client.post(
            "/admin/login/?next=https://evil.example.com/phish",
            {
                "username": "csrf_admin",
                "password": "password123",
                "csrfmiddlewaretoken": "bad_token",
                "next": "https://evil.example.com/phish",
            },
        )
        self.assertEqual(unauth_post.status_code, 302)
        self.assertEqual(unauth_post["Location"], "/admin/login/")

        # 已登录 + 恶意 next
        client.post(
            "/admin/login/",
            {
                "username": "csrf_admin",
                "password": "password123",
                "csrfmiddlewaretoken": old_token,
            },
        )
        auth_post = client.post(
            "/admin/login/?next=//evil.example.com/phish",
            {
                "username": "csrf_admin",
                "password": "password123",
                "csrfmiddlewaretoken": old_token,
                "next": "//evil.example.com/phish",
            },
        )
        self.assertEqual(auth_post.status_code, 302)
        self.assertEqual(auth_post["Location"], "/admin/")

    def test_non_login_admin_csrf_failure_still_returns_403(self):
        """非登录页的后台写接口在 CSRF 失败时必须严格维持 403 拒绝，不削弱全站 CSRF 防护"""
        client = self.client_class(enforce_csrf_checks=True)
        client.force_login(self.admin)
        resp = client.post(
            "/admin/auth/user/add/",
            {
                "username": "evil_user",
                "password1": "Str0ngPass!23",
                "password2": "Str0ngPass!23",
                "csrfmiddlewaretoken": "invalid_token",
            },
        )
        self.assertEqual(resp.status_code, 403)


class AdminSsoHandoffTestCase(TestCase):
    """前端跳转 Django Admin 一次性 SSO 交接票据测试"""

    def setUp(self):
        self.admin = User.objects.create_superuser(username="sso_admin", password="password123")
        self.staff = User.objects.create_user(
            username="sso_staff", password="password123", is_staff=True
        )
        self.non_staff = User.objects.create_user(
            username="sso_non_staff", password="password123", is_staff=False
        )
        self.inactive_staff = User.objects.create_user(
            username="sso_inactive_staff", password="password123", is_staff=True, is_active=False
        )

    def _login_api_token(self, username: str, password: str = "password123") -> str:
        import json
        client = self.client_class()
        resp = client.post(
            "/api/v1/auth/login/",
            data=json.dumps({"username": username, "password": password}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        return resp.json()["session_id"]

    def _issue_ticket(self, token: str, next_path: str = "/admin/"):
        import json
        client = self.client_class()
        return client.post(
            "/api/v1/auth/admin-sso-ticket/",
            data=json.dumps({"next": next_path}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

    def test_issue_requires_authentication(self):
        """未登录请求签发票据必须返回 401"""
        import json
        resp = self.client.post(
            "/api/v1/auth/admin-sso-ticket/",
            data=json.dumps({"next": "/admin/"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 401)

    def test_issue_rejects_non_staff_user(self):
        """未开启 is_staff 的普通用户申请票据必须返回 403 且不落库"""
        from apps.common.models import AdminSSOTicket

        token = self._login_api_token("sso_non_staff")
        resp = self._issue_ticket(token)
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(AdminSSOTicket.objects.count(), 0)

    def test_issue_rejects_inactive_staff_even_with_forced_session(self):
        """已禁用账号即便持有旧会话也不能签发票据"""
        import json
        from apps.common.models import AdminSSOTicket

        client = self.client_class()
        client.force_login(self.inactive_staff)
        resp = client.post(
            "/api/v1/auth/admin-sso-ticket/",
            data=json.dumps({"next": "/admin/"}),
            content_type="application/json",
        )
        self.assertIn(resp.status_code, (401, 403))
        self.assertEqual(AdminSSOTicket.objects.count(), 0)

    def test_issue_and_exchange_logs_in_staff_and_hashes_ticket(self):
        """签发仅存 SHA-256 哈希，消费后自动建立后台会话并带安全响应头跳转目标页"""
        import hashlib
        from apps.common.models import AdminSSOTicket

        token = self._login_api_token("sso_staff")
        target = "/admin/sparks/subjectspark/12/change/"
        issue_resp = self._issue_ticket(token, target)
        self.assertEqual(issue_resp.status_code, 200)
        payload = issue_resp.json()
        self.assertTrue(payload["success"])
        self.assertEqual(payload["next"], target)
        self.assertEqual(payload["expires_in"], 60)
        raw_ticket = payload["ticket"]
        self.assertGreaterEqual(len(raw_ticket), 32)

        row = AdminSSOTicket.objects.get()
        expected_hash = hashlib.sha256(raw_ticket.encode("utf-8")).hexdigest()
        self.assertEqual(row.token_hash, expected_hash)
        self.assertNotEqual(row.token_hash, raw_ticket)

        admin_client = self.client_class()
        exchange_resp = admin_client.get(f"/admin/sso/?ticket={raw_ticket}")
        self.assertEqual(exchange_resp.status_code, 302)
        self.assertEqual(exchange_resp["Location"], target)
        self.assertIn("no-store", exchange_resp.get("Cache-Control", ""))
        self.assertEqual(exchange_resp.get("Referrer-Policy"), "no-referrer")
        self.assertEqual(admin_client.session.get("_auth_user_id"), str(self.staff.pk))

        index_resp = admin_client.get("/admin/")
        self.assertEqual(index_resp.status_code, 200)

    def test_exchange_switches_existing_admin_session_to_current_user(self):
        """后台若已登录其他账号，消费新票据后必须切换为当前前端用户"""
        staff_token = self._login_api_token("sso_staff")
        raw_ticket = self._issue_ticket(staff_token, "/admin/").json()["ticket"]

        admin_client = self.client_class()
        admin_client.force_login(self.admin)
        self.assertEqual(admin_client.session.get("_auth_user_id"), str(self.admin.pk))

        exchange_resp = admin_client.get(f"/admin/sso/?ticket={raw_ticket}")
        self.assertEqual(exchange_resp.status_code, 302)
        self.assertEqual(exchange_resp["Location"], "/admin/")
        self.assertEqual(admin_client.session.get("_auth_user_id"), str(self.staff.pk))

    def test_exchange_rejects_replay_expired_invalid_and_empty_ticket(self):
        """重放、过期、无效及空票据均返回 403 且不完成登录"""
        from datetime import timedelta
        from django.utils import timezone
        from apps.common.models import AdminSSOTicket

        token = self._login_api_token("sso_staff")
        raw_ticket = self._issue_ticket(token, "/admin/").json()["ticket"]

        fresh_client = self.client_class()
        first = fresh_client.get(f"/admin/sso/?ticket={raw_ticket}")
        self.assertEqual(first.status_code, 302)

        replay_client = self.client_class()
        replay = replay_client.get(f"/admin/sso/?ticket={raw_ticket}")
        self.assertEqual(replay.status_code, 403)
        self.assertIn("no-store", replay.get("Cache-Control", ""))
        self.assertEqual(replay.get("Referrer-Policy"), "no-referrer")
        self.assertNotIn("_auth_user_id", replay_client.session)

        expired_ticket = self._issue_ticket(token, "/admin/").json()["ticket"]
        AdminSSOTicket.objects.filter(used_at__isnull=True).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        expired_client = self.client_class()
        expired_resp = expired_client.get(f"/admin/sso/?ticket={expired_ticket}")
        self.assertEqual(expired_resp.status_code, 403)
        self.assertNotIn("_auth_user_id", expired_client.session)

        for query in ("", "?ticket=", "?ticket=nonexistent_token_xyz"):
            c = self.client_class()
            resp = c.get(f"/admin/sso/{query}")
            self.assertEqual(resp.status_code, 403)
            self.assertNotIn("_auth_user_id", c.session)

    def test_exchange_rejects_user_revoked_after_ticket_issued(self):
        """票据签发后若账号被取消 is_staff 或禁用，消费时必须拒绝"""
        staff_token = self._login_api_token("sso_staff")
        t1 = self._issue_ticket(staff_token, "/admin/").json()["ticket"]
        self.staff.is_staff = False
        self.staff.save(update_fields=["is_staff"])

        c1 = self.client_class()
        r1 = c1.get(f"/admin/sso/?ticket={t1}")
        self.assertEqual(r1.status_code, 403)
        self.assertNotIn("_auth_user_id", c1.session)

        self.staff.is_staff = True
        self.staff.save(update_fields=["is_staff"])
        t2 = self._issue_ticket(staff_token, "/admin/").json()["ticket"]
        self.staff.is_active = False
        self.staff.save(update_fields=["is_active"])

        c2 = self.client_class()
        r2 = c2.get(f"/admin/sso/?ticket={t2}")
        self.assertEqual(r2.status_code, 403)
        self.assertNotIn("_auth_user_id", c2.session)

    def test_next_path_sanitization_and_expired_cleanup(self):
        """仅保留合法 /admin/ 相对路径，非法地址回退 /admin/，签发时清理过期票据"""
        from datetime import timedelta
        from django.utils import timezone
        from apps.common.models import AdminSSOTicket
        from apps.common.views_sso import sanitize_admin_next_path

        for bad in (
            "",
            None,
            "https://evil.example/admin/",
            "//evil.example/admin/",
            "/\\evil.example",
            "/api/v1/health/",
            "/admin/login/",
            "/admin/login/?next=/admin/",
            "/admin/sso/?ticket=abc",
            "/admin/\r\nSet-Cookie:x=1",
        ):
            self.assertEqual(sanitize_admin_next_path(bad), "/admin/", f"未拦截非法路径: {bad!r}")

        self.assertEqual(sanitize_admin_next_path("/admin"), "/admin/")
        self.assertEqual(
            sanitize_admin_next_path("/admin/questions/examquestion/?year=2024&type=1"),
            "/admin/questions/examquestion/?year=2024&type=1",
        )

        # 预埋过期记录，验证签发时顺带清理
        AdminSSOTicket.objects.create(
            token_hash="0" * 64,
            user=self.staff,
            next_path="/admin/",
            expires_at=timezone.now() - timedelta(minutes=5),
        )
        token = self._login_api_token("sso_staff")
        resp = self._issue_ticket(token, "https://evil.example/admin/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["next"], "/admin/")
        self.assertFalse(AdminSSOTicket.objects.filter(token_hash="0" * 64).exists())

    def test_request_log_middleware_redacts_ticket_param(self):
        """请求日志记录 /admin/sso/ 时必须脱敏 ticket 查询参数"""
        secret = "super_secret_ticket_123456"
        with self.assertLogs("apps.common.request", level="WARNING") as cm:
            resp = self.client.get(f"/admin/sso/?ticket={secret}")
        self.assertEqual(resp.status_code, 403)
        joined = "\n".join(cm.output)
        self.assertIn("/admin/sso/", joined)
        self.assertNotIn(secret, joined)
