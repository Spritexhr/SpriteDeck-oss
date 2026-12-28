# -*- coding: utf-8 -*-
"""
API Pydantic v2 Schema 参数校验与错题/导图接口契约测试

验证：
1. 错题本列表、详情局部更新、复盘打卡与自定义错题本的边界参数均返回标准 HTTP 400（绝不 500 崩溃）
2. 思维导图创建、保存、节点错题检索与考点关联的非法输入拦截与正常流转
3. 错题来源列表聚合统计满足 Q(source=s) | Q(source_category=name) 去重语义且消除 N+1 查询
"""
import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from apps.curriculum.models import Chapter, KnowledgePoint, MindMap, Subject
from apps.mistakes.models import MistakeRecord, MistakeSource
from apps.questions.models import ExamQuestion

User = get_user_model()


class MistakeApiSchemaTestCase(TestCase):
    """错题本 API Schema 校验与聚合查询测试"""

    def setUp(self):
        self.user = User.objects.create_user(username="schema_student", password="TestPassword123!")
        self.client = Client()
        self.client.force_login(self.user)

        self.subject = Subject.objects.create(name="考研数学2", code="math2")
        self.source_660 = MistakeSource.objects.create(
            user=self.user,
            name="考研数学660",
            subject=self.subject,
            order=1,
        )
        self.source_880 = MistakeSource.objects.create(
            user=self.user,
            name="李林880",
            subject=self.subject,
            order=2,
        )
        self.mistake = MistakeRecord.objects.create(
            user=self.user,
            subject=self.subject,
            source=self.source_660,
            source_category="考研数学660",
            custom_content="求极限 $\\lim_{x\\to 0}\\frac{\\sin x}{x}$",
            mastery_level=1,
        )

    def test_list_mistakes_rejects_invalid_query_params(self):
        """非法分页、掌握度与错因参数应返回 400 而非 500"""
        bad_urls = [
            "/api/v1/mistakes/?page=abc",
            "/api/v1/mistakes/?page=0",
            "/api/v1/mistakes/?page_size=999",
            "/api/v1/mistakes/?page_size=-1",
            "/api/v1/mistakes/?mastery=9",
            "/api/v1/mistakes/?week=not_a_num",
            "/api/v1/mistakes/?reason=NOT_EXIST",
            "/api/v1/mistakes/?resolved=maybe",
            "/api/v1/mistakes/?chapter=abc",
        ]
        for url in bad_urls:
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 400)
                body = resp.json()
                self.assertIn("error", body)
                self.assertTrue(body["error"])

    def test_list_mistakes_allows_empty_optional_filters(self):
        """前端传空字符串查询参数应自动兼容并正常返回 200"""
        resp = self.client.get(
            "/api/v1/mistakes/?week=&mastery=&reason=&resolved=&chapter=&page=&page_size="
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["page"], 1)
        self.assertEqual(len(data["results"]), 1)

    def test_patch_mistake_detail_validation_and_partial_update(self):
        """错题局部更新应拒绝非法 JSON、越界掌握度与未知错因，并支持正常部分更新"""
        url = f"/api/v1/mistakes/{self.mistake.id}/"

        # 1. 非法 JSON
        resp_bad_json = self.client.patch(url, data="{broken", content_type="application/json")
        self.assertEqual(resp_bad_json.status_code, 400)
        self.assertIn("error", resp_bad_json.json())

        # 2. mastery_level 越界或传入布尔值
        for bad_val in (9, -1, "high", True):
            resp = self.client.patch(
                url,
                data=json.dumps({"mastery_level": bad_val}),
                content_type="application/json",
            )
            self.assertEqual(resp.status_code, 400)

        # 3. 非法 error_reason_type
        resp_bad_reason = self.client.patch(
            url,
            data=json.dumps({"error_reason_type": "INVALID_REASON"}),
            content_type="application/json",
        )
        self.assertEqual(resp_bad_reason.status_code, 400)

        # 4. 合法局部更新（只改 mastery_level 与 takeaway_notes）
        resp_ok = self.client.patch(
            url,
            data=json.dumps({"mastery_level": 2, "takeaway_notes": "泰勒展开到三阶"}),
            content_type="application/json",
        )
        self.assertEqual(resp_ok.status_code, 200)
        self.mistake.refresh_from_db()
        self.assertEqual(self.mistake.mastery_level, 2)
        self.assertEqual(self.mistake.takeaway_notes, "泰勒展开到三阶")
        self.assertEqual(self.mistake.source_id, self.source_660.id)

        # 5. 传 source_id=None 可正确解绑来源
        resp_unbind = self.client.patch(
            url,
            data=json.dumps({"source_id": None}),
            content_type="application/json",
        )
        self.assertEqual(resp_unbind.status_code, 200)
        self.mistake.refresh_from_db()
        self.assertIsNone(self.mistake.source_id)

    def test_review_mistake_validation(self):
        """复盘打卡应兼容空请求体并拒绝格式错误的 JSON"""
        url = f"/api/v1/mistakes/{self.mistake.id}/review/"

        resp_bad = self.client.post(url, data="{invalid", content_type="application/json")
        self.assertEqual(resp_bad.status_code, 400)

        resp_empty = self.client.post(url, data="", content_type="application/json")
        self.assertEqual(resp_empty.status_code, 200)
        self.assertTrue(resp_empty.json()["success"])
        self.mistake.refresh_from_db()
        self.assertEqual(self.mistake.review_count, 1)

    def test_mistake_source_create_and_update_validation(self):
        """创建与编辑错题来源应拦截空名称、负排序与非法 JSON"""
        resp_empty_name = self.client.post(
            "/api/v1/mistakes/sources/create/",
            data=json.dumps({"name": "   "}),
            content_type="application/json",
        )
        self.assertEqual(resp_empty_name.status_code, 400)
        self.assertIn("不能为空", resp_empty_name.json()["error"])

        resp_neg_order = self.client.post(
            "/api/v1/mistakes/sources/create/",
            data=json.dumps({"name": "张宇1000题", "order": -5}),
            content_type="application/json",
        )
        self.assertEqual(resp_neg_order.status_code, 400)

        resp_bad_json = self.client.post(
            "/api/v1/mistakes/sources/create/",
            data="not-json",
            content_type="application/json",
        )
        self.assertEqual(resp_bad_json.status_code, 400)

        # 编辑时名称置空与负 order 均拦截
        resp_patch_empty = self.client.patch(
            f"/api/v1/mistakes/sources/{self.source_880.id}/",
            data=json.dumps({"name": "  "}),
            content_type="application/json",
        )
        self.assertEqual(resp_patch_empty.status_code, 400)

        resp_patch_neg = self.client.patch(
            f"/api/v1/mistakes/sources/{self.source_880.id}/",
            data=json.dumps({"order": -2}),
            content_type="application/json",
        )
        self.assertEqual(resp_patch_neg.status_code, 400)

    def test_list_mistake_sources_exact_dedup_count_and_no_n_plus_one(self):
        """错题来源列表应精确按 Q(source=s)|Q(source_category=name) 去重统计且无 N+1 查询"""
        # 仅通过 source_category 匹配（source=None）的遗留错题（绕过 save() 自动绑定以真实测试兼容分支）
        legacy_mistake = MistakeRecord.objects.create(
            user=self.user,
            subject=self.subject,
            source=None,
            source_category="考研数学660",
            custom_content="仅按兼容名称归属的错题",
        )
        MistakeRecord.objects.filter(id=legacy_mistake.id).update(source=None)
        # 关联到 source_880 但 source_category 写成了考研数学660（各自计数且不重复）
        MistakeRecord.objects.create(
            user=self.user,
            subject=self.subject,
            source=self.source_880,
            source_category="李林880",
            custom_content="李林880错题",
        )
        # 额外再创建 5 个来源验证查询次数不随来源数线性增长
        for idx in range(5):
            MistakeSource.objects.create(
                user=self.user,
                name=f"拓展题本{idx}",
                subject=self.subject,
                order=10 + idx,
            )

        # 固定少量 SQL（认证会话 + 查询来源列表 + 一次性聚合错题），彻底杜绝 N+1
        with self.assertNumQueries(4):
            resp = self.client.get("/api/v1/mistakes/sources/")

        self.assertEqual(resp.status_code, 200)
        by_name = {item["name"]: item["mistake_count"] for item in resp.json()["results"]}
        self.assertEqual(by_name["考研数学660"], 2)
        self.assertEqual(by_name["李林880"], 1)
        self.assertEqual(by_name["拓展题本0"], 0)


class MindMapApiSchemaTestCase(TestCase):
    """思维导图 Web API Schema 校验与业务流转测试"""

    def setUp(self):
        self.user = User.objects.create_user(username="mindmap_student", password="TestPassword123!")
        self.client = Client()
        self.client.force_login(self.user)

        self.subject = Subject.objects.create(owner=self.user, name="考研数学", code="math_schema")
        self.chapter = Chapter.objects.create(subject=self.subject, name="第一章 流体流动", order=1)
        self.kp = KnowledgePoint.objects.create(chapter=self.chapter, name="伯努利方程", importance=5)
        self.mistake = MistakeRecord.objects.create(
            user=self.user,
            subject=self.subject,
            custom_content="伯努利方程应用错题",
        )
        self.mind_map = MindMap.objects.create(
            user=self.user,
            subject=self.subject,
            title="流体流动专题",
            structure_data={"data": {"text": "流体流动专题", "node_type": "custom_root"}, "children": []},
        )

    def test_mindmap_create_validation_and_success(self):
        """新建导图应校验必填标题、合法 init_mode 与 JSON 格式"""
        url = "/api/v1/mindmap/create/"

        self.assertEqual(
            self.client.post(url, data="{broken", content_type="application/json").status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                url,
                data=json.dumps({"title": "   "}),
                content_type="application/json",
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                url,
                data=json.dumps({"title": "合法标题", "init_mode": "invalid_mode"}),
                content_type="application/json",
            ).status_code,
            400,
        )

        resp_ok = self.client.post(
            url,
            data=json.dumps({
                "title": "传热专题导图",
                "subject_id": self.subject.id,
                "init_mode": "from_chapter",
                "chapter_id": self.chapter.id,
            }),
            content_type="application/json",
        )
        self.assertEqual(resp_ok.status_code, 200)
        body = resp_ok.json()
        self.assertTrue(body["success"])
        self.assertEqual(body["title"], "传热专题导图")
        self.assertEqual(len(body["structure_data"]["children"]), 1)

    def test_mindmap_save_validation(self):
        """保存导图应拦截非法 JSON、非字典 structure_data 及空标题"""
        url = f"/api/v1/mindmap/{self.mind_map.id}/save/"

        self.assertEqual(
            self.client.post(url, data="{bad", content_type="application/json").status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                url,
                data=json.dumps({"structure_data": "not-a-dict"}),
                content_type="application/json",
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                url,
                data=json.dumps({"title": "   "}),
                content_type="application/json",
            ).status_code,
            400,
        )

        resp_ok = self.client.post(
            url,
            data=json.dumps({
                "title": "流体流动专题（修订）",
                "structure_data": {"data": {"text": "根节点", "node_type": "custom_root"}, "children": []},
            }),
            content_type="application/json",
        )
        self.assertEqual(resp_ok.status_code, 200)
        self.mind_map.refresh_from_db()
        self.assertEqual(self.mind_map.title, "流体流动专题（修订）")

    def test_mindmap_link_mistake_validation_and_flow(self):
        """考点错题关联接口应拦截缺失参数、非法 action，并支持正常关联与解绑"""
        url = "/api/v1/mindmap/link-mistake/"

        self.assertEqual(
            self.client.post(
                url,
                data=json.dumps({"mistake_id": self.mistake.id}),
                content_type="application/json",
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                url,
                data=json.dumps({
                    "kp_id": self.kp.id,
                    "mistake_id": self.mistake.id,
                    "action": "delete",
                }),
                content_type="application/json",
            ).status_code,
            400,
        )

        resp_link = self.client.post(
            url,
            data=json.dumps({
                "kp_id": self.kp.id,
                "mistake_id": self.mistake.id,
                "action": "link",
            }),
            content_type="application/json",
        )
        self.assertEqual(resp_link.status_code, 200)
        self.assertTrue(resp_link.json()["linked"])
        self.assertEqual(resp_link.json()["mistake_count"], 1)

        resp_unlink = self.client.post(
            url,
            data=json.dumps({
                "kp_id": self.kp.id,
                "mistake_id": self.mistake.id,
                "action": "unlink",
            }),
            content_type="application/json",
        )
        self.assertEqual(resp_unlink.status_code, 200)
        self.assertFalse(resp_unlink.json()["linked"])
        self.assertEqual(resp_unlink.json()["mistake_count"], 0)

    def test_mindmap_node_mistakes_and_candidates_validation(self):
        """节点错题与候选错题查询应拦截非法 node_type 与非数字 ID，同时兼容 custom_root"""
        self.assertEqual(
            self.client.get("/api/v1/mindmap/node-mistakes/?node_type=unknown").status_code,
            400,
        )
        self.assertEqual(
            self.client.get(
                "/api/v1/mindmap/node-mistakes/?node_type=knowledge_point&node_id=abc"
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.get("/api/v1/mindmap/candidate-mistakes/?kp_id=abc").status_code,
            400,
        )

        # custom_root 节点点击应返回 200
        resp_root = self.client.get(
            f"/api/v1/mindmap/node-mistakes/?node_type=custom_root&mistake_ids={self.mistake.id}"
        )
        self.assertEqual(resp_root.status_code, 200)
        self.assertEqual(resp_root.json()["total"], 1)

        # 候选错题查询正常返回
        resp_cand = self.client.get(
            f"/api/v1/mindmap/candidate-mistakes/?subject_id={self.subject.id}&q=伯努利"
        )
        self.assertEqual(resp_cand.status_code, 200)
        self.assertEqual(resp_cand.json()["total"], 1)


class QuestionImageSerializationTestCase(TestCase):
    """真题列表/详情与考点关联真题的 image / answer_image 序列化契约测试"""

    def setUp(self):
        self.user = User.objects.create_user(username="img_test_student", password="TestPassword123!")
        self.subject = Subject.objects.create(owner=self.user, name="考研数学2", code="math2_img_test")
        self.chapter = Chapter.objects.create(subject=self.subject, name="一元函数微分学")
        self.kp = KnowledgePoint.objects.create(chapter=self.chapter, name="泰勒公式放缩")

        self.q_with_both = ExamQuestion.objects.create(
            owner=self.user,
            subject=self.subject,
            chapter=self.chapter,
            year=2024,
            question_type="PROOF",
            question_number="(21)",
            content="题干含示意图测试",
            image="questions/images/2026/12/test_diagram.png",
            answer="证明见解析。",
            answer_image="answers/images/2026/12/test_answer.png",
            analysis="数形结合解析",
        )
        self.q_with_both.knowledge_points.add(self.kp)

        self.q_answer_img_only = ExamQuestion.objects.create(
            owner=self.user,
            subject=self.subject,
            chapter=self.chapter,
            year=2023,
            question_type="PROOF",
            question_number="(22)",
            content="仅含答案配图测试",
            answer="",
            analysis="",
            answer_image="answers/images/2026/12/test_answer_only.png",
        )
        self.q_answer_img_only.knowledge_points.add(self.kp)

        self.client = Client()
        self.client.force_login(self.user)

    def test_list_detail_and_kp_return_image_and_answer_image(self):
        """列表接口、详情接口与考点详情关联真题均应返回 image 与 answer_image"""
        list_resp = self.client.get(f"/api/v1/questions/?subject={self.subject.id}")
        self.assertEqual(list_resp.status_code, 200)
        list_results = {item["id"]: item for item in list_resp.json()["results"]}

        item_both = list_results[self.q_with_both.id]
        self.assertTrue(item_both["image"].endswith("test_diagram.png"))
        self.assertTrue(item_both["answer_image"].endswith("test_answer.png"))
        self.assertTrue(item_both["has_answer"])

        item_img_only = list_results[self.q_answer_img_only.id]
        self.assertIsNone(item_img_only["image"])
        self.assertTrue(item_img_only["answer_image"].endswith("test_answer_only.png"))
        self.assertTrue(item_img_only["has_answer"])

        detail_resp = self.client.get(f"/api/v1/questions/{self.q_with_both.id}/")
        self.assertEqual(detail_resp.status_code, 200)
        detail_data = detail_resp.json()
        self.assertTrue(detail_data["image"].endswith("test_diagram.png"))
        self.assertTrue(detail_data["answer_image"].endswith("test_answer.png"))

        kp_resp = self.client.get(f"/api/v1/knowledge-points/{self.kp.id}/")
        self.assertEqual(kp_resp.status_code, 200)
        kp_questions = {item["id"]: item for item in kp_resp.json()["related_questions"]}
        self.assertTrue(kp_questions[self.q_with_both.id]["image"].endswith("test_diagram.png"))
        self.assertTrue(kp_questions[self.q_with_both.id]["answer_image"].endswith("test_answer.png"))
        self.assertTrue(kp_questions[self.q_answer_img_only.id]["has_answer"])
