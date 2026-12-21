# -*- coding: utf-8 -*-
"""
用户组与 RBAC 权限体系单元测试
"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from apps.common.services.group_service import (
    setup_all_groups,
    assign_user_to_group,
    get_groups_summary,
    normalize_group_key,
    ROLE_GROUPS,
)

User = get_user_model()


class UserGroupRBACTestCase(TestCase):
    def setUp(self):
        self.editor_user = User.objects.create_user(username="test_editor", password="password123")
        self.student_user = User.objects.create_user(username="test_student", password="password123")
        self.observer_user = User.objects.create_user(username="test_observer", password="password123")

    def test_setup_all_groups(self):
        """测试预设用户组初始化与幂等性"""
        results = setup_all_groups()
        self.assertEqual(len(results), 3)

        group_names = set(Group.objects.values_list("name", flat=True))
        self.assertIn("学科教研组", group_names)
        self.assertIn("备考学员组", group_names)
        self.assertIn("教务观察员组", group_names)

        # 重复执行应保持幂等
        results2 = setup_all_groups()
        self.assertEqual(len(results2), 3)
        for r in results2:
            self.assertFalse(r["created"])

    def test_assign_user_and_permissions(self):
        """测试用户分配至用户组及权限生效状态"""
        setup_all_groups()

        # 分配教研员
        ok, msg = assign_user_to_group("test_editor", "curriculum_editors")
        self.assertTrue(ok)
        self.editor_user.refresh_from_db()
        self.assertTrue(self.editor_user.is_staff)
        self.assertTrue(self.editor_user.has_perm("curriculum.add_subject"))
        self.assertTrue(self.editor_user.has_perm("questions.add_examquestion"))

        # 分配学员
        ok, msg = assign_user_to_group("test_student", "备考学员组")
        self.assertTrue(ok)
        self.student_user.refresh_from_db()
        self.assertTrue(self.student_user.is_staff)
        self.assertTrue(self.student_user.has_perm("mistakes.add_mistakerecord"))
        self.assertTrue(self.student_user.has_perm("questions.view_examquestion"))
        self.assertTrue(self.student_user.has_perm("questions.view_exampaper"))
        self.assertTrue(self.student_user.has_perm("questions.view_exampapercategory"))
        # 学员不具备增改公共真题、试卷和学科大纲权限
        self.assertFalse(self.student_user.has_perm("curriculum.add_subject"))
        self.assertFalse(self.student_user.has_perm("questions.add_examquestion"))
        self.assertFalse(self.student_user.has_perm("questions.change_exampaper"))
        self.assertFalse(self.student_user.has_perm("questions.add_exampapercategory"))

        # 分配观察员
        ok, msg = assign_user_to_group("test_observer", "observers")
        self.assertTrue(ok)
        self.observer_user.refresh_from_db()
        self.assertTrue(self.observer_user.has_perm("questions.view_examquestion"))
        self.assertFalse(self.observer_user.has_perm("mistakes.add_mistakerecord"))

    def test_normalize_group_key(self):
        """测试用户组代码与别名归一化"""
        self.assertEqual(normalize_group_key("students"), "students")
        self.assertEqual(normalize_group_key("备考学员组"), "students")
        self.assertEqual(normalize_group_key("教研组"), "curriculum_editors")
        self.assertEqual(normalize_group_key("observers"), "observers")
        self.assertIsNone(normalize_group_key("non_existent_role"))


class MCPAuthIntegrationTestCase(TestCase):
    """MCP 权限守卫与租户防越权集成测试"""

    def setUp(self):
        setup_all_groups()
        self.admin = User.objects.create_superuser(username="mcp_admin", password="password123")
        self.student = User.objects.create_user(username="mcp_student", password="password123")
        assign_user_to_group("mcp_student", "students")

    def test_mcp_auth_manager_perm_guard(self):
        from mcp_server.auth import auth_manager
        from exams.models import ExamQuestion, MistakeRecord, Subject

        # 学员具备 MistakeRecord view/add，但不具备 ExamQuestion add
        allowed_view_q, _ = auth_manager.check_model_perm(self.student, ExamQuestion, "view")
        self.assertTrue(allowed_view_q)

        allowed_add_q, _ = auth_manager.check_model_perm(self.student, ExamQuestion, "add")
        self.assertFalse(allowed_add_q)

        allowed_add_m, _ = auth_manager.check_model_perm(self.student, MistakeRecord, "add")
        self.assertTrue(allowed_add_m)

        # 超管拥有全量模型权限
        allowed_admin_sub, _ = auth_manager.check_model_perm(self.admin, Subject, "add")
        self.assertTrue(allowed_admin_sub)

