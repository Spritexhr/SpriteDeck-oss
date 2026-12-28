# -*- coding: utf-8 -*-
"""试卷类别在列表接口和 MCP 查询入口上的认卷方式。"""
import json

from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.curriculum.models import Subject
from apps.questions.models import ExamPaper, ExamPaperCategory, ExamQuestion
from apps.questions.paper_assignment import (
    assign_real_papers_by_year,
    missing_paper_identity_message,
    normalize_exam_question_filters,
    paper_display,
    real_category_name,
)


class PaperIdentityMessageTests(TestCase):
    def test_subject_and_year_do_not_name_a_paper(self):
        message = missing_paper_identity_message(None, None, 2027)
        self.assertIn("试卷类别", message)
        self.assertIn("卷次", message)

    def test_category_and_sequence_are_enough(self):
        self.assertEqual(missing_paper_identity_message("政治真题", "2026", None), "")
        self.assertEqual(missing_paper_identity_message("2027肖秀荣8套模拟卷", "第一套"), "")

    def test_real_category_still_needs_sequence(self):
        message = missing_paper_identity_message("政治真题", None, 2026)
        self.assertIn("paper_sequence", message)


class QuestionListPaperFilterTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username="paper_reader", password="paper-reader-pass")
        self.client.force_login(user)
        self.subject = Subject.objects.create(owner=user, name="考研政治", code="politics")
        real_category = ExamPaperCategory.objects.create(owner=user, subject=self.subject, name="政治真题")
        mock_category = ExamPaperCategory.objects.create(owner=user, subject=self.subject, name="2027肖秀荣8套模拟卷")
        self.real_paper = ExamPaper.objects.create(owner=user, category=real_category, sequence="2027")
        self.mock_paper = ExamPaper.objects.create(owner=user, category=mock_category, sequence="第一套")
        ExamQuestion.objects.create(
            owner=user,
            subject=self.subject,
            paper=self.real_paper,
            year=2027,
            question_number="1",
            question_type="SINGLE",
            content="政治真题题干",
        )
        ExamQuestion.objects.create(
            owner=user,
            subject=self.subject,
            paper=self.mock_paper,
            year=2027,
            question_number="1",
            question_type="SINGLE",
            content="肖八第一套题干",
        )

    def test_same_year_stays_on_separate_papers(self):
        response = self.client.get(
            "/api/v1/questions/",
            {
                "subject": self.subject.id,
                "paper_category": "2027肖秀荣8套模拟卷",
                "paper_sequence": "第一套",
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["total"], 1)
        paper = payload["results"][0]["paper"]
        self.assertEqual(paper["category_name"], "2027肖秀荣8套模拟卷")
        self.assertEqual(paper["sequence"], "第一套")
        self.assertEqual(paper_display(ExamQuestion.objects.get(content="肖八第一套题干")), "2027肖秀荣8套模拟卷 第一套")

    def test_year_alone_does_not_pick_one_paper(self):
        response = self.client.get("/api/v1/questions/", {"subject": self.subject.id, "year": 2027})
        self.assertEqual(response.json()["total"], 2)


class ExamQuestionQueryPaperTests(TestCase):
    def test_subject_plus_year_is_rejected(self):
        filters, error = normalize_exam_question_filters(
            ExamQuestion,
            {"subject__name": "考研政治", "year": 2027},
        )
        self.assertIsNone(filters)
        self.assertIn("paper_sequence", error)

    def test_category_shorthand_becomes_paper_lookup(self):
        filters, error = normalize_exam_question_filters(
            ExamQuestion,
            {
                "subject__name": "考研政治",
                "paper_category": "政治真题",
                "paper_sequence": 2026,
                "year": 2026,
            },
        )
        self.assertIsNone(error)
        self.assertEqual(filters["paper__category__name"], "政治真题")
        self.assertEqual(filters["paper__sequence"], "2026")
        self.assertNotIn("paper_category", filters)

    def test_other_models_keep_year_filters(self):
        filters, error = normalize_exam_question_filters(Subject, {"name": "考研政治"})
        self.assertIsNone(error)
        self.assertEqual(filters["name"], "考研政治")
        json.dumps(filters)


class RealCategoryNameTests(TestCase):
    def test_names_follow_the_politics_rule(self):
        self.assertEqual(real_category_name("考研政治"), "政治真题")
        self.assertEqual(real_category_name("考研数学2"), "数学2真题")
        self.assertEqual(real_category_name("考研英语1"), "英语1真题")
        self.assertEqual(real_category_name("专业课综合"), "专业课综合真题")
        self.assertEqual(real_category_name("计算机基础"), "计算机基础真题")


class AssignRealPapersByYearTests(TestCase):
    def test_active_questions_join_subject_real_papers_without_touching_politics(self):
        math = Subject.objects.create(name="考研数学2", code="math2")
        english = Subject.objects.create(name="考研英语1", code="english1")
        chem = Subject.objects.create(name="专业课综合", code="major_sample")
        politics = Subject.objects.create(name="考研政治", code="politics")
        real_category = ExamPaperCategory.objects.create(subject=politics, name="政治真题")
        mock_category = ExamPaperCategory.objects.create(subject=politics, name="2027肖秀荣8套模拟卷")
        real_paper = ExamPaper.objects.create(category=real_category, sequence="2010")
        mock_paper = ExamPaper.objects.create(category=mock_category, sequence="第一套")
        politics_real = ExamQuestion.objects.create(
            subject=politics, paper=real_paper, year=2010, question_number="1", content="政治真题",
        )
        politics_mock = ExamQuestion.objects.create(
            id=4567, subject=politics, paper=mock_paper, year=2027, question_number="1", content="肖8",
        )
        math_old = ExamQuestion.objects.create(
            subject=math, year=2002, question_number="1", content="数学2002",
        )
        math_new = ExamQuestion.objects.create(
            subject=math, year=2026, question_number="1", content="数学2026",
        )
        math_inactive = ExamQuestion.objects.create(
            subject=math, year=2002, question_number="2", content="停用", is_active=False,
        )
        english_question = ExamQuestion.objects.create(
            subject=english, year=2024, question_number="1", content="英语",
        )
        english_without_year = ExamQuestion.objects.create(
            subject=english, year=None, question_number="2", content="无年份",
        )
        chem_question = ExamQuestion.objects.create(
            subject=chem, year=2003, question_number="1", content="化工",
        )
        math_old_id = math_old.id
        politics_real_paper_id = politics_real.paper_id
        politics_mock_paper_id = politics_mock.paper_id

        assigned = assign_real_papers_by_year(Subject, ExamQuestion, ExamPaperCategory, ExamPaper)

        math_old.refresh_from_db()
        math_new.refresh_from_db()
        math_inactive.refresh_from_db()
        english_question.refresh_from_db()
        english_without_year.refresh_from_db()
        chem_question.refresh_from_db()
        politics_real.refresh_from_db()
        politics_mock.refresh_from_db()

        self.assertEqual(math_old.id, math_old_id)
        self.assertEqual(math_old.paper.category.name, "数学2真题")
        self.assertEqual(math_old.paper.sequence, "2002")
        self.assertEqual(math_new.paper.category_id, math_old.paper.category_id)
        self.assertEqual(math_new.paper.sequence, "2026")
        self.assertIsNone(math_inactive.paper_id)
        self.assertEqual(english_question.paper.category.name, "英语1真题")
        self.assertEqual(english_question.paper.sequence, "2024")
        self.assertIsNone(english_without_year.paper_id)
        self.assertEqual(chem_question.paper.category.name, "专业课综合真题")
        self.assertEqual(chem_question.paper.sequence, "2003")
        self.assertEqual(politics_real.paper_id, politics_real_paper_id)
        self.assertEqual(politics_mock.paper_id, politics_mock_paper_id)
        self.assertEqual(politics_mock.id, 4567)
        self.assertEqual(assigned["考研数学2"]["assigned"], 2)
        self.assertNotIn("考研政治", assigned)
        self.assertFalse(Subject.objects.filter(name__contains="肖秀荣").exists())
