# -*- coding: utf-8 -*-
"""
学科绑定题型与筛选自动化测试套件
"""
from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from apps.curriculum.models import Subject, Chapter, SubjectQuestionType
from apps.questions.models import ExamQuestion

User = get_user_model()


class SubjectQuestionTypeTestCase(TestCase):
    """测试学科绑定题型模型与动态展示"""

    def setUp(self):
        self.user = User.objects.create_user(
            username="test_teacher",
            password="testpassword123",
            is_staff=True,
        )
        self.client = Client()
        self.client.force_login(self.user)

        self.math_sub = Subject.objects.create(owner=self.user, name="测试数学", code="test_math")
        self.chem_sub = Subject.objects.create(owner=self.user, name="测试政治", code="test_politics")

        # 为测试数学配置题型
        self.math_choice = SubjectQuestionType.objects.create(
            subject=self.math_sub,
            code="CHOICE",
            name="单项选择题",
            order=1,
            is_active=True,
        )
        self.math_calc = SubjectQuestionType.objects.create(
            subject=self.math_sub,
            code="CALCULATION",
            name="解答计算题",
            order=2,
            is_active=True,
        )

        # 为测试化工配置题型 (包含多选和是非改错)
        self.chem_tf = SubjectQuestionType.objects.create(
            subject=self.chem_sub,
            code="TRUE_FALSE_CORRECTION",
            name="是非改错题",
            order=1,
            is_active=True,
        )
        self.chem_multi = SubjectQuestionType.objects.create(
            subject=self.chem_sub,
            code="MULTIPLE",
            name="多项选择题",
            order=2,
            is_active=True,
        )

    def test_unique_subject_and_code_constraint(self):
        """测试同一学科下题型代码的唯一性约束"""
        with self.assertRaises(IntegrityError):
            SubjectQuestionType.objects.create(
                subject=self.math_sub,
                code="CHOICE",
                name="重复代码选择题",
            )

    def test_dynamic_question_type_display(self):
        """测试 ExamQuestion.get_question_type_display() 读取学科定制名称"""
        q1 = ExamQuestion.objects.create(
            subject=self.math_sub,
            question_type="CHOICE",
            content="测试数学选择题",
        )
        self.assertEqual(q1.get_question_type_display(), "单项选择题")

        q2 = ExamQuestion.objects.create(
            subject=self.chem_sub,
            question_type="MULTIPLE",
            content="测试化工多选题",
        )
        self.assertEqual(q2.get_question_type_display(), "多项选择题")

    def test_meta_api_returns_subject_bound_types(self):
        """测试 /api/v1/meta/ 返回带有 subject_id 的动态题型与计数"""
        # 创建题目
        ExamQuestion.objects.create(
            subject=self.chem_sub,
            question_type="MULTIPLE",
            content="多选1",
        )
        ExamQuestion.objects.create(
            subject=self.chem_sub,
            question_type="MULTIPLE",
            content="多选2",
        )

        response = self.client.get("/api/v1/meta/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("types", data)

        types_list = data["types"]
        # 找到测试化工下的 MULTIPLE
        chem_multi_meta = next(
            (t for t in types_list if t["subject_id"] == self.chem_sub.id and t["code"] == "MULTIPLE"),
            None
        )
        self.assertIsNotNone(chem_multi_meta)
        self.assertEqual(chem_multi_meta["name"], "多项选择题")
        self.assertEqual(chem_multi_meta["count"], 2)

        # 确认测试数学下没有 TRUE_FALSE_CORRECTION
        math_tf_meta = next(
            (t for t in types_list if t["subject_id"] == self.math_sub.id and t["code"] == "TRUE_FALSE_CORRECTION"),
            None
        )
        self.assertIsNone(math_tf_meta)

    def test_questions_api_filter_by_subject_and_type(self):
        """测试 /api/v1/questions/ 按学科与题型精确筛选"""
        ExamQuestion.objects.create(
            subject=self.chem_sub,
            question_type="MULTIPLE",
            content="政治多选真题样例",
            question_number="1",
        )
        ExamQuestion.objects.create(
            subject=self.chem_sub,
            question_type="CALCULATION",
            content="政治分析大题样例",
            question_number="2",
        )

        # 筛选测试化工的多选题
        res = self.client.get(f"/api/v1/questions/?subject={self.chem_sub.id}&type=MULTIPLE")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["results"][0]["question_type"], "MULTIPLE")
        self.assertEqual(data["results"][0]["question_type_display"], "多项选择题")
