# -*- coding: utf-8 -*-
"""
学科笔记库（SubjectSpark）三合一绑定测试：
考点 (KnowledgePoint)、错题 (MistakeRecord)、个人/卡带试卷题目 (ExamQuestion / CartridgeReleaseQuestion)
"""
import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from apps.cartridges.models import (
    Cartridge,
    CartridgeRecipeItem,
    CartridgeReleaseQuestion,
    UserCartridgeInstall,
)
from apps.cartridges.services.publish_service import publish_cartridge_release
from apps.cartridges.services.slot_service import uninstall_cartridge
from apps.common.services.recycle_service import recycle_delete, restore_batch
from apps.curriculum.models import Chapter, KnowledgePoint, Subject
from apps.mistakes.models import MistakeRecord
from apps.questions.models import ExamPaper, ExamPaperCategory, ExamQuestion
from apps.sparks.models import SubjectSpark

User = get_user_model()


class SubjectSparkBindingsTestCase(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(username="spark_a", password="password123")
        self.user_b = User.objects.create_user(username="spark_b", password="password123")

        self.client_a = Client()
        self.client_a.force_login(self.user_a)

        # user_a 私有体系
        self.sub_a = Subject.objects.create(name="化工原理", code="chem_803", owner=self.user_a)
        self.ch_a = Chapter.objects.create(subject=self.sub_a, name="第一章 流体流动")
        self.kp_a1 = KnowledgePoint.objects.create(chapter=self.ch_a, name="柏努利方程")
        self.kp_a2 = KnowledgePoint.objects.create(chapter=self.ch_a, name="雷诺数判定")

        self.cat_a = ExamPaperCategory.objects.create(
            subject=self.sub_a, name="化工原理真题", owner=self.user_a
        )
        self.paper_a = ExamPaper.objects.create(
            category=self.cat_a, sequence="2024", owner=self.user_a
        )
        self.q_a1 = ExamQuestion.objects.create(
            owner=self.user_a,
            subject=self.sub_a,
            paper=self.paper_a,
            year=2024,
            question_number="3",
            question_type="CALCULATION",
            content="已知管内流速求阻力损失",
        )
        self.q_a2 = ExamQuestion.objects.create(
            owner=self.user_a,
            subject=self.sub_a,
            paper=self.paper_a,
            year=2024,
            question_number="5",
            question_type="SINGLE",
            content="层流摩擦系数与雷诺数的关系",
        )
        self.mistake_a = MistakeRecord.objects.create(
            user=self.user_a,
            subject=self.sub_a,
            question=self.q_a1,
            custom_content="忘了换算表压和绝压",
        )

        # user_b 私有体系 + 卡带
        self.sub_b = Subject.objects.create(name="考研数学2", code="math2", owner=self.user_b)
        self.ch_b = Chapter.objects.create(subject=self.sub_b, name="第一章 极限")
        self.kp_b = KnowledgePoint.objects.create(chapter=self.ch_b, name="洛必达法则")
        self.cat_b = ExamPaperCategory.objects.create(
            subject=self.sub_b, name="数二真题", owner=self.user_b
        )
        self.paper_b = ExamPaper.objects.create(
            category=self.cat_b, sequence="2023", owner=self.user_b
        )
        self.q_b = ExamQuestion.objects.create(
            owner=self.user_b,
            subject=self.sub_b,
            paper=self.paper_b,
            year=2023,
            question_number="1",
            question_type="SINGLE",
            content="求极限 lim(x->0) sin(x)/x",
        )
        self.mistake_b = MistakeRecord.objects.create(
            user=self.user_b,
            subject=self.sub_b,
            custom_content="他人错题",
        )

        # user_b 发布公开卡带并让 user_a 插上
        self.cart_b = Cartridge.objects.create(
            owner=self.user_b,
            title="数二精选卡带",
            subject_tag="math2",
            subject_name="考研数学2",
            visibility="PUBLIC",
            allow_fork=True,
        )
        CartridgeRecipeItem.objects.create(
            cartridge=self.cart_b, item_type="PAPER", object_id=self.paper_b.id
        )
        self.release_b = publish_cartridge_release(self.cart_b, version="1.0.0", actor=self.user_b)
        self.crq_b = CartridgeReleaseQuestion.objects.get(release=self.release_b)
        self.install_a = UserCartridgeInstall.objects.create(
            user=self.user_a,
            cartridge=self.cart_b,
            installed_release=self.release_b,
        )

        # user_b 另发布一个未安装的私有卡带
        self.cart_b_priv = Cartridge.objects.create(
            owner=self.user_b,
            title="私有未装卡带",
            subject_tag="math2",
            subject_name="考研数学2",
            visibility="PRIVATE",
        )
        CartridgeRecipeItem.objects.create(
            cartridge=self.cart_b_priv, item_type="PAPER", object_id=self.paper_b.id
        )
        self.release_b_priv = publish_cartridge_release(self.cart_b_priv, version="1.0.0", actor=self.user_b)
        self.crq_b_priv = CartridgeReleaseQuestion.objects.get(release=self.release_b_priv)

    def _save_spark(self, client, payload):
        return client.post(
            "/api/v1/sparks/save/",
            data=json.dumps(payload),
            content_type="application/json",
        )

    def test_create_spark_binds_kp_mistake_personal_and_cartridge_questions(self):
        """创建笔记同时绑定考点、错题、个人题目和已插卡带题目，返回结构完整"""
        resp = self._save_spark(
            self.client_a,
            {
                "title": "阻力损失避坑笔记",
                "note_type": "ARTICLE",
                "subject_id": self.sub_a.id,
                "content": "注意基准面选取和 $Re$ 判定。",
                "knowledge_point_ids": [self.kp_a1.id, self.kp_a2.id],
                "mistake_ids": [self.mistake_a.id],
                "question_ids": [self.q_a1.id, f"crq-{self.crq_b.id}"],
            },
        )
        self.assertEqual(resp.status_code, 201)
        spark = resp.json()["spark"]

        self.assertEqual({k["id"] for k in spark["knowledge_points"]}, {self.kp_a1.id, self.kp_a2.id})
        self.assertEqual(spark["knowledge_points"][0]["chapter_name"], "第一章 流体流动")
        self.assertEqual(spark["mistake_ids"], [self.mistake_a.id])
        self.assertEqual(set(spark["question_ids"]), {self.q_a1.id, f"crq-{self.crq_b.id}"})

        q_map = {str(q["id"]): q for q in spark["related_questions"]}
        self.assertIn(str(self.q_a1.id), q_map)
        self.assertFalse(q_map[str(self.q_a1.id)]["is_readonly"])
        self.assertIn("化工原理真题", q_map[str(self.q_a1.id)]["paper_label"])
        self.assertEqual(q_map[str(self.q_a1.id)]["question_number"], "3")

        crq_key = f"crq-{self.crq_b.id}"
        self.assertIn(crq_key, q_map)
        self.assertTrue(q_map[crq_key]["is_readonly"])
        self.assertTrue(q_map[crq_key]["is_installed"])
        self.assertIn("数二真题", q_map[crq_key]["paper_label"])

    def test_bindings_block_cross_user_and_uninstalled_cartridge_questions(self):
        """禁止越权绑定他人考点、错题、个人题及未安装卡带题目"""
        resp = self._save_spark(
            self.client_a,
            {
                "title": "越权测试",
                "subject_id": self.sub_a.id,
                "content": "正文",
                "knowledge_point_ids": [self.kp_b.id],
                "mistake_ids": [self.mistake_b.id],
                "question_ids": [self.q_b.id, f"crq-{self.crq_b_priv.id}"],
            },
        )
        self.assertEqual(resp.status_code, 201)
        spark = resp.json()["spark"]
        self.assertEqual(spark["knowledge_points"], [])
        self.assertEqual(spark["mistake_ids"], [])
        self.assertEqual(spark["question_ids"], [])
        self.assertEqual(spark["related_questions"], [])

    def test_omitting_binding_keys_preserves_existing_bindings(self):
        """旧调用方更新标题/正文时未传绑定键，不得清空既有考点与题目绑定"""
        created = self._save_spark(
            self.client_a,
            {
                "title": "原笔记",
                "subject_id": self.sub_a.id,
                "content": "原正文",
                "knowledge_point_ids": [self.kp_a1.id],
                "mistake_ids": [self.mistake_a.id],
                "question_ids": [self.q_a1.id, f"crq-{self.crq_b.id}"],
            },
        ).json()["spark"]

        updated = self._save_spark(
            self.client_a,
            {
                "id": created["id"],
                "title": "改名笔记",
                "subject_id": self.sub_a.id,
                "content": "新正文",
            },
        ).json()["spark"]
        self.assertEqual(updated["title"], "改名笔记")
        self.assertEqual([k["id"] for k in updated["knowledge_points"]], [self.kp_a1.id])
        self.assertEqual(updated["mistake_ids"], [self.mistake_a.id])
        self.assertEqual(set(updated["question_ids"]), {self.q_a1.id, f"crq-{self.crq_b.id}"})

    def test_list_sparks_filters_by_kp_mistake_and_question_id(self):
        """支持按 kp_id / mistake_id / question_id 反查绑定笔记"""
        n1 = self._save_spark(
            self.client_a,
            {
                "title": "笔记1",
                "subject_id": self.sub_a.id,
                "content": "内容1",
                "knowledge_point_ids": [self.kp_a1.id],
                "mistake_ids": [self.mistake_a.id],
                "question_ids": [self.q_a1.id],
            },
        ).json()["spark"]
        n2 = self._save_spark(
            self.client_a,
            {
                "title": "笔记2",
                "subject_id": self.sub_a.id,
                "content": "内容2",
                "knowledge_point_ids": [self.kp_a2.id],
                "question_ids": [self.q_a2.id, f"crq-{self.crq_b.id}"],
            },
        ).json()["spark"]

        by_kp = self.client_a.get(f"/api/v1/sparks/?kp_id={self.kp_a1.id}").json()["results"]
        self.assertEqual([x["id"] for x in by_kp], [n1["id"]])

        by_m = self.client_a.get(f"/api/v1/sparks/?mistake_id={self.mistake_a.id}").json()["results"]
        self.assertEqual([x["id"] for x in by_m], [n1["id"]])

        by_pq = self.client_a.get(f"/api/v1/sparks/?question_id={self.q_a2.id}").json()["results"]
        self.assertEqual([x["id"] for x in by_pq], [n2["id"]])

        by_cq = self.client_a.get(f"/api/v1/sparks/?question_id=crq-{self.crq_b.id}").json()["results"]
        self.assertEqual([x["id"] for x in by_cq], [n2["id"]])

    def test_uninstalled_cartridge_question_stays_marked_not_installed_and_preserved(self):
        """拔卡后已绑卡带题目标记 is_installed=False，再编辑保存保留该历史引用"""
        created = self._save_spark(
            self.client_a,
            {
                "title": "卡带题引用",
                "subject_id": self.sub_a.id,
                "content": "内容",
                "question_ids": [f"crq-{self.crq_b.id}"],
            },
        ).json()["spark"]

        uninstall_cartridge(self.user_a, self.install_a.id)

        listed = self.client_a.get("/api/v1/sparks/").json()["results"]
        note = next(x for x in listed if x["id"] == created["id"])
        self.assertEqual(len(note["related_questions"]), 1)
        self.assertFalse(note["related_questions"][0]["is_installed"])

        resaved = self._save_spark(
            self.client_a,
            {
                "id": created["id"],
                "title": "卡带题引用(更新)",
                "subject_id": self.sub_a.id,
                "content": "内容",
                "question_ids": [f"crq-{self.crq_b.id}"],
            },
        ).json()["spark"]
        self.assertEqual(resaved["question_ids"], [f"crq-{self.crq_b.id}"])
        self.assertFalse(resaved["related_questions"][0]["is_installed"])

    def test_recycle_delete_and_restore_keeps_all_bindings(self):
        """删除并从回收站恢复笔记后，考点、错题与个人/卡带题目绑定全部还原"""
        created = self._save_spark(
            self.client_a,
            {
                "title": "回收站测试",
                "subject_id": self.sub_a.id,
                "content": "正文",
                "knowledge_point_ids": [self.kp_a1.id],
                "mistake_ids": [self.mistake_a.id],
                "question_ids": [self.q_a1.id, f"crq-{self.crq_b.id}"],
            },
        ).json()["spark"]
        spark = SubjectSpark.objects.get(id=created["id"])
        batch = recycle_delete(spark, user=self.user_a, source="web")
        self.assertFalse(SubjectSpark.objects.filter(id=created["id"]).exists())

        restore_batch(batch.id, self.user_a)
        restored = SubjectSpark.objects.get(id=created["id"])
        self.assertEqual(list(restored.knowledge_points.values_list("id", flat=True)), [self.kp_a1.id])
        self.assertEqual(list(restored.related_mistakes.values_list("id", flat=True)), [self.mistake_a.id])
        self.assertEqual(list(restored.related_questions.values_list("id", flat=True)), [self.q_a1.id])
        self.assertEqual(
            list(restored.related_cartridge_questions.values_list("id", flat=True)),
            [self.crq_b.id],
        )

    def test_cartridge_note_serializer_returns_empty_private_questions(self):
        """卡带只读快照笔记序列化始终返回空的 related_questions 与 question_ids"""
        note_b = SubjectSpark.objects.create(
            user=self.user_b,
            subject=self.sub_b,
            title="公开笔记",
            content="内容",
        )
        note_b.related_questions.add(self.q_b)
        note_b.related_mistakes.add(self.mistake_b)

        cart = Cartridge.objects.create(
            owner=self.user_b,
            title="公开笔记卡带",
            subject_tag="math2",
            subject_name="考研数学2",
            visibility="PUBLIC",
        )
        CartridgeRecipeItem.objects.create(cartridge=cart, item_type="NOTE", object_id=note_b.id)
        rel = publish_cartridge_release(cart, version="1.0.0", actor=self.user_b)
        UserCartridgeInstall.objects.create(user=self.user_a, cartridge=cart, installed_release=rel)

        results = self.client_a.get("/api/v1/sparks/").json()["results"]
        crn = next(x for x in results if str(x["id"]).startswith("crn-"))
        self.assertEqual(crn["related_questions"], [])
        self.assertEqual(crn["question_ids"], [])
        self.assertEqual(crn["related_mistakes"], [])
