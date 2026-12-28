# -*- coding: utf-8 -*-
"""
seed_demo 管理命令单元测试与 LaTeX 质量门禁验证。
"""
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import TestCase

from apps.cartridges.models import Cartridge, CartridgeRecipeItem, CartridgeRelease
from apps.common.management.commands.seed_demo import (
    DEMO_CARTRIDGE_TITLE,
    DEMO_MINDMAP_TITLE,
    DEMO_MISTAKE_SOURCE_CODE,
    DEMO_SPARK_TITLE,
    DEMO_SUBJECT_CODE,
)
from apps.curriculum.models import (
    Chapter,
    KnowledgePoint,
    MindMap,
    Subject,
    SubjectQuestionType,
)
from apps.mistakes.models import MistakeRecord, MistakeSource
from apps.questions.models import ExamPaper, ExamPaperCategory, ExamQuestion
from apps.sparks.models import SubjectSpark
from mcp_server.utils.validators import (
    inspect_latex_quality,
    inspect_mindmap_latex_quality,
)

User = get_user_model()


class SeedDemoCommandTestCase(TestCase):
    def _collect_mistake_ids(self, node: dict) -> set[int]:
        ids = set(node.get("data", {}).get("mistake_ids") or [])
        for child in node.get("children") or []:
            ids.update(self._collect_mistake_ids(child))
        return ids

    def test_requires_existing_user_and_creates_nothing(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo", stdout=StringIO())
        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(Subject.objects.count(), 0)

    def test_seed_demo_counts_idempotency_and_quality(self):
        owner = User.objects.create_superuser(
            username="demo_owner",
            email="demo@example.com",
            password="StrongDemoPassword!123",
        )

        call_command("seed_demo", stdout=StringIO())

        subject = Subject.objects.get(code=DEMO_SUBJECT_CODE)
        self.assertEqual(subject.owner, owner)
        self.assertEqual(Chapter.objects.filter(subject=subject).count(), 3)
        self.assertEqual(SubjectQuestionType.objects.filter(subject=subject).count(), 4)
        category = ExamPaperCategory.objects.get(subject=subject)
        paper = ExamPaper.objects.get(category=category)
        self.assertEqual(category.owner, owner)
        self.assertEqual(paper.owner, owner)

        kps = KnowledgePoint.objects.filter(chapter__subject=subject)
        self.assertEqual(kps.count(), 5)
        for kp in kps:
            self.assertEqual(kp.frequency, 1, f"考点 {kp.name} 考频应为 1")

        questions = ExamQuestion.objects.filter(subject=subject)
        self.assertEqual(questions.count(), 5)
        for q in questions:
            self.assertEqual(q.owner, owner)
            q.full_clean()
            for field in ("content", "answer", "analysis", "trap_analysis"):
                text = getattr(q, field) or ""
                self.assertEqual(
                    inspect_latex_quality(text),
                    [],
                    f"题目 {q.question_number} 字段 {field} 存在 LaTeX 质量告警",
                )

        source = MistakeSource.objects.get(user=owner, code=DEMO_MISTAKE_SOURCE_CODE)
        mistakes = MistakeRecord.objects.filter(source=source)
        self.assertEqual(mistakes.count(), 2)
        for m in mistakes:
            m.full_clean()
            for field in ("custom_content", "custom_answer", "my_mistake_detail", "takeaway_notes"):
                text = getattr(m, field) or ""
                self.assertEqual(
                    inspect_latex_quality(text),
                    [],
                    f"错题 {m.id} 字段 {field} 存在 LaTeX 质量告警",
                )

        mindmap = MindMap.objects.get(user=owner, title=DEMO_MINDMAP_TITLE)
        self.assertEqual(
            inspect_mindmap_latex_quality(mindmap.structure_data),
            [],
            "示例思维导图存在裸公式或 LaTeX 语法告警",
        )
        linked_ids = self._collect_mistake_ids(mindmap.structure_data)
        self.assertEqual(linked_ids, set(mistakes.values_list("id", flat=True)))

        # 校验多维绑定原创学科笔记
        spark = SubjectSpark.objects.get(user=owner, title=DEMO_SPARK_TITLE)
        self.assertEqual(spark.knowledge_points.count(), 2)
        self.assertEqual(spark.related_mistakes.count(), 2)
        self.assertEqual(spark.related_questions.count(), 2)
        self.assertEqual(
            inspect_latex_quality(spark.content),
            [],
            "示例学科笔记存在 LaTeX 质量告警",
        )

        # 校验原创示例卡带与 v1.0.0 快照
        cartridge = Cartridge.objects.get(owner=owner, title=DEMO_CARTRIDGE_TITLE)
        self.assertIsNotNone(cartridge.latest_release)
        self.assertEqual(cartridge.latest_release.version, "1.0.0")
        self.assertEqual(CartridgeRecipeItem.objects.filter(cartridge=cartridge).count(), 3)
        self.assertEqual(CartridgeRelease.objects.filter(cartridge=cartridge).count(), 1)

        # 重复执行保持幂等，不产生重复记录
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(Subject.objects.filter(code=DEMO_SUBJECT_CODE).count(), 1)
        self.assertEqual(Chapter.objects.filter(subject=subject).count(), 3)
        self.assertEqual(KnowledgePoint.objects.filter(chapter__subject=subject).count(), 5)
        self.assertEqual(ExamQuestion.objects.filter(subject=subject).count(), 5)
        self.assertEqual(MistakeSource.objects.filter(user=owner, code=DEMO_MISTAKE_SOURCE_CODE).count(), 1)
        self.assertEqual(MistakeRecord.objects.filter(source=source).count(), 2)
        self.assertEqual(MindMap.objects.filter(user=owner, title=DEMO_MINDMAP_TITLE).count(), 1)
        self.assertEqual(SubjectSpark.objects.filter(user=owner, title=DEMO_SPARK_TITLE).count(), 1)
        self.assertEqual(Cartridge.objects.filter(owner=owner, title=DEMO_CARTRIDGE_TITLE).count(), 1)
        self.assertEqual(CartridgeRelease.objects.filter(cartridge=cartridge).count(), 1)

    def test_reset_only_replaces_demo_data(self):
        owner = User.objects.create_superuser(
            username="demo_owner",
            email="demo@example.com",
            password="StrongDemoPassword!123",
        )
        other_subject = Subject.objects.create(owner=owner, name="用户自建科目", code="user-custom")
        other_source = MistakeSource.objects.create(
            user=owner,
            name="用户自建错题本",
            code="user-mistakes",
            subject=other_subject,
        )
        other_spark = SubjectSpark.objects.create(
            user=owner,
            subject=other_subject,
            title="用户自建笔记",
            content="保留内容",
        )
        other_cartridge = Cartridge.objects.create(
            owner=owner,
            title="用户自建卡带",
            subject_tag="user-custom",
        )

        call_command("seed_demo", stdout=StringIO())
        first_q_ids = set(
            ExamQuestion.objects.filter(subject__code=DEMO_SUBJECT_CODE).values_list("id", flat=True)
        )
        self.assertEqual(len(first_q_ids), 5)

        call_command("seed_demo", "--reset", stdout=StringIO())

        self.assertTrue(Subject.objects.filter(pk=other_subject.pk).exists())
        self.assertTrue(MistakeSource.objects.filter(pk=other_source.pk).exists())
        self.assertTrue(SubjectSpark.objects.filter(pk=other_spark.pk).exists())
        self.assertTrue(Cartridge.objects.filter(pk=other_cartridge.pk).exists())
        self.assertEqual(ExamQuestion.objects.filter(subject__code=DEMO_SUBJECT_CODE).count(), 5)
        self.assertEqual(MistakeRecord.objects.filter(source__code=DEMO_MISTAKE_SOURCE_CODE).count(), 2)
        self.assertEqual(MindMap.objects.filter(title=DEMO_MINDMAP_TITLE).count(), 1)
        self.assertEqual(SubjectSpark.objects.filter(title=DEMO_SPARK_TITLE).count(), 1)
        self.assertEqual(Cartridge.objects.filter(title=DEMO_CARTRIDGE_TITLE).count(), 1)
