# -*- coding: utf-8 -*-
"""
测试增强型 django_query 的安全聚合与全文搜索功能
"""
import asyncio
import json
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "knowledge_db.settings")
django.setup()

from django.test import TransactionTestCase
from django.contrib.auth.models import User
from mcp_server import create_mcp_server
from mcp_server.auth import auth_manager
from apps.mistakes.models import MistakeRecord
from apps.curriculum.models import Subject
from apps.questions.models import ExamQuestion


class TestMCPEnhancedQuery(TransactionTestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="test_student", password="test_password_123")
        self.admin = User.objects.create_superuser(username="test_super", password="admin_password_123")
        from django.contrib.auth.models import Permission
        for codename in ("view_mistakerecord", "view_examquestion"):
            perm = Permission.objects.get(codename=codename)
            self.user.user_permissions.add(perm)

        # 生成对应 Token
        ok, _, self.user_token, _ = auth_manager.authenticate_credentials("test_student", "test_password_123")
        ok, _, self.admin_token, _ = auth_manager.authenticate_credentials("test_super", "admin_password_123")

        # 创建测试科目
        self.subject = Subject.objects.create(name="测试学科_高等数学", code="MATH_TEST")

        # 创建测试错题数据
        MistakeRecord.objects.create(
            user=self.user,
            subject=self.subject,
            custom_content="求解函数极限题目一 $\\lim_{x \\to 0} \\frac{\\sin x}{x}$",
            custom_answer="利用等价无穷小替换得到结果为 1",
            mastery_level=2,
            error_reason_type="CONCEPT",
        )
        MistakeRecord.objects.create(
            user=self.user,
            subject=self.subject,
            custom_content="定积分计算题目二 $\\int_0^1 x dx$",
            custom_answer="牛顿莱布尼茨公式计算得到 1/2",
            mastery_level=3,
            error_reason_type="CALCULATION",
        )

        self.server = create_mcp_server()
        self.query_tool = self.server._tool_manager.get_tool("django_query")

    def test_query_basic_compatibility(self):
        """测试基础分页查询（向后兼容性）"""
        res_str = asyncio.run(
            self.query_tool.fn(
                model_name="MistakeRecord",
                token=self.user_token,
                limit=2,
            )
        )
        data = json.loads(res_str)
        self.assertEqual(data["model"], "MistakeRecord")
        self.assertEqual(data["total"], 2)
        self.assertEqual(len(data["records"]), 2)

    def test_query_search_functionality(self):
        """测试全文检索功能 (search)"""
        res_str = asyncio.run(
            self.query_tool.fn(
                model_name="MistakeRecord",
                search="极限",
                fields=["id", "custom_content"],
                token=self.user_token,
            )
        )
        data = json.loads(res_str)
        self.assertEqual(data["total"], 1)
        self.assertIn("极限", data["records"][0]["custom_content"])

    def test_query_safe_aggregates(self):
        """测试安全聚合统计功能 (aggregates)"""
        res_str = asyncio.run(
            self.query_tool.fn(
                model_name="MistakeRecord",
                aggregates={
                    "avg_mastery": "avg:mastery_level",
                    "max_mastery": "max:mastery_level",
                    "min_mastery": "min:mastery_level",
                    "total_count": "count:id",
                },
                token=self.user_token,
            )
        )
        data = json.loads(res_str)
        self.assertIn("aggregates", data)
        aggs = data["aggregates"]
        self.assertEqual(aggs["avg_mastery"], 2.5)
        self.assertEqual(aggs["max_mastery"], 3)
        self.assertEqual(aggs["min_mastery"], 2)
        self.assertEqual(aggs["total_count"], 2)

    def test_get_detail_public_exam_ignores_created_by(self):
        """完全平等 UGC 隔离：自己的真题即使 created_by=admin 也可查看，他人私有题与他人错题均被拦截。"""
        other = User.objects.create_user(username="other_student", password="other_password_123")
        own_question = ExamQuestion.objects.create(
            owner=self.user,
            subject=self.subject,
            created_by=self.admin,
            year=2025,
            question_number="13",
            content="2025年第13题题干",
            answer=r"-\frac{1}{4}",
            analysis="k=n 那一项等于 0，补完后分部积分",
        )
        other_question = ExamQuestion.objects.create(
            owner=other,
            subject=self.subject,
            created_by=other,
            year=2025,
            question_number="14",
            content="别人的私有真题",
            answer="B",
        )
        other_mistake = MistakeRecord.objects.create(
            user=other,
            subject=self.subject,
            custom_content="别人的错题题干",
            custom_answer="别人的答案",
        )

        detail_tool = self.server._tool_manager.get_tool("django_get_detail")
        res_str = asyncio.run(
            detail_tool.fn(
                model_name="ExamQuestion",
                id=own_question.id,
                fields=["id", "content", "answer", "analysis"],
                token=self.user_token,
            )
        )
        self.assertNotIn("安全越权拦截", res_str)
        data = json.loads(res_str)
        self.assertEqual(data["id"], own_question.id)
        self.assertEqual(data["content"], "2025年第13题题干")
        self.assertEqual(data["answer"], r"-\frac{1}{4}")
        self.assertIn("分部积分", data["analysis"])

        blocked_q = asyncio.run(
            detail_tool.fn(
                model_name="ExamQuestion",
                id=other_question.id,
                token=self.user_token,
            )
        )
        self.assertIn("安全越权拦截", blocked_q)

        blocked = asyncio.run(
            detail_tool.fn(
                model_name="MistakeRecord",
                id=other_mistake.id,
                token=self.user_token,
            )
        )
        self.assertIn("安全越权拦截", blocked)
        self.assertIn(self.user.username, blocked)

    def test_list_models_counts_all_exam_questions(self):
        """真题计数包含他人录入的题，不再只统计自己或创建者为空的记录。"""
        ExamQuestion.objects.create(
            subject=self.subject,
            created_by=self.admin,
            year=2025,
            question_number="13",
            content="admin 录入的公共真题",
            answer=r"-\frac{1}{4}",
        )
        list_tool = self.server._tool_manager.get_tool("django_list_models")
        text = asyncio.run(list_tool.fn(token=self.user_token))
        self.assertIn("ExamQuestion (真题/考题): 1 条记录", text)
