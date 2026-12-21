# -*- coding: utf-8 -*-
"""
错题来源独立键与用户私有错题本专项测试
验证点：
1. MistakeSource 账户强私有约束（user 不可为空，unique_together=(user, name)）
2. MistakeRecord.source 独立键关联、source_category 双向自动同步及未传来源时留空
3. intake_mistake 错题录入服务对任意自定义错题来源（如李林880、张宇1000题）的智能解析与自动建源
4. 错题来源多用户强隔离保护（列表隔离 + 越权编辑/删除阻断 + 跨用户 source_id 绑定阻断）
5. 错题来源 REST API（列表、创建、编辑、筛选、非空删除保护与清空后回收站删除）
6. /api/v1/meta/ 与 /api/v1/mistakes/sources/ 私有来源返回与跨用户同名隔离去重
"""
import json
from django.db import IntegrityError, transaction
from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from apps.curriculum.models import Subject, Chapter, KnowledgePoint
from apps.mistakes.models import MistakeRecord, MistakeSource
from exams.services.intake_service import intake_mistake

User = get_user_model()


class MistakeSourceCustomizationTests(TestCase):
    def setUp(self):
        # 1. 创建两个独立用户与一个超级管理员
        self.user_a = User.objects.create_user(
            username="student_a",
            password="Password123!",
            is_staff=False,
            is_superuser=False,
        )
        self.user_b = User.objects.create_user(
            username="student_b",
            password="Password123!",
            is_staff=False,
            is_superuser=False,
        )
        self.admin = User.objects.create_superuser(
            username="super_admin",
            password="AdminPassword123!",
            email="admin@test.com",
        )

        self.client_a = Client()
        self.client_a.force_login(self.user_a)

        self.client_b = Client()
        self.client_b.force_login(self.user_b)

        # 2. 创建基础学科与章节考点
        self.subject_math = Subject.objects.create(name="考研数学2", code="math2", order=1)
        self.chapter_math = Chapter.objects.create(subject=self.subject_math, name="第一章 极限", order=1)
        self.kp_math = KnowledgePoint.objects.create(
            chapter=self.chapter_math,
            name="泰勒展开式求极限",
            core_formulas=r"$\lim_{x \to 0} \frac{x - \sin x}{x^3}$",
        )

        # 3. 为 user_a 创建初始私有错题本来源（错题本按账户强私有，无公共来源）
        self.source_a_660 = MistakeSource.objects.create(
            user=self.user_a,
            name="考研数学660",
            subject=self.subject_math,
            icon="📖",
            badge_color="#f59e0b",
            order=1,
        )
        self.source_a_chem = MistakeSource.objects.create(
            user=self.user_a,
            name="化工原理真题",
            icon="🧪",
            badge_color="#0d9488",
            order=2,
        )

    def test_01_model_source_private_constraint_and_auto_sync(self):
        """测试 MistakeSource 私有非空约束及 MistakeRecord.source / source_category 双向自动同步"""
        # A. 禁止创建无主公共错题本 (user=None)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                MistakeSource.objects.create(user=None, name="非法公共来源")

        # B. 直接指定用户私有 source 外键，自动同步 source_category
        mistake1 = MistakeRecord.objects.create(
            user=self.user_a,
            subject=self.subject_math,
            custom_content=r"计算 $\lim_{x \to 0} \frac{e^x - 1}{x}$",
            source=self.source_a_660,
        )
        self.assertEqual(mistake1.source_category, "考研数学660")
        self.assertEqual(mistake1.source.id, self.source_a_660.id)

        # C. 未显式传 source 外键，传入自定义字符串 "李林880" 时自动归属 user_a
        mistake2 = MistakeRecord.objects.create(
            user=self.user_a,
            subject=self.subject_math,
            custom_content=r"求不定积分 $\int \frac{1}{1+x^2} dx$",
            source_category="李林880",
        )
        self.assertIsNotNone(mistake2.source)
        self.assertEqual(mistake2.source.name, "李林880")
        self.assertEqual(mistake2.source.user, self.user_a)
        self.assertEqual(mistake2.source_category, "李林880")

        # D. 来源显式留空时不自动挂默认错题本
        mistake3 = MistakeRecord.objects.create(
            user=self.user_a,
            subject=self.subject_math,
            custom_content="未指定错题本的独立错题",
            source=None,
            source_category="",
        )
        self.assertIsNone(mistake3.source)
        self.assertEqual(mistake3.source_category, "")

    def test_02_intake_mistake_service_custom_source(self):
        """测试错题录入服务对自定义错题来源（如李林880）的自动化解析与私有绑定"""
        res = intake_mistake(
            payload={
                "content": r"考研数学模拟题：若 $f'(x_0) = 0$，证明...",
                "subject": "考研数学2",
                "chapter": "第一章 极限",
                "knowledge_points": ["泰勒展开式求极限"],
                "source": "李林880冲刺版",
                "error_reason_type": "TRAP",
            },
            user=self.user_a,
        )
        self.assertTrue(res["success"])
        m_id = res["mistake_id"]
        mistake = MistakeRecord.objects.get(id=m_id)

        self.assertIsNotNone(mistake.source)
        self.assertEqual(mistake.source.name, "李林880冲刺版")
        self.assertEqual(mistake.source.user, self.user_a)
        self.assertEqual(res["source_name"], "李林880冲刺版")

    def test_03_multi_user_source_isolation(self):
        """测试错题本来源的多用户强隔离与跨用户越权阻断"""
        # User A 创建专属来源 "张宇1000题"
        source_a = MistakeSource.objects.create(
            user=self.user_a,
            name="张宇1000题",
            subject=self.subject_math,
            icon="📐",
            badge_color="#8b5cf6",
        )

        # User B 创建专属来源 "武忠祥严选题"
        source_b = MistakeSource.objects.create(
            user=self.user_b,
            name="武忠祥严选题",
            subject=self.subject_math,
            icon="📝",
            badge_color="#ec4899",
        )

        # 1. User A 仅可见自己的来源，不可见 User B 的来源
        resp_a = self.client_a.get("/api/v1/mistakes/sources/")
        self.assertEqual(resp_a.status_code, 200)
        names_a = [s["name"] for s in resp_a.json()["results"]]
        self.assertIn("考研数学660", names_a)
        self.assertIn("化工原理真题", names_a)
        self.assertIn("张宇1000题", names_a)
        self.assertNotIn("武忠祥严选题", names_a)

        # 2. User B 仅可见自己的来源，不可见 User A 的来源
        resp_b = self.client_b.get("/api/v1/mistakes/sources/")
        self.assertEqual(resp_b.status_code, 200)
        names_b = [s["name"] for s in resp_b.json()["results"]]
        self.assertEqual(names_b, ["武忠祥严选题"])
        self.assertNotIn("考研数学660", names_b)
        self.assertNotIn("张宇1000题", names_b)

        # 3. 越权保护：User B 试图修改或删除 User A 的来源
        resp_del = self.client_b.delete(f"/api/v1/mistakes/sources/{source_a.id}/")
        self.assertEqual(resp_del.status_code, 404)
        self.assertTrue(MistakeSource.objects.filter(id=source_a.id).exists())

        resp_patch = self.client_b.patch(
            f"/api/v1/mistakes/sources/{source_a.id}/",
            data=json.dumps({"name": "篡改名称"}),
            content_type="application/json",
        )
        self.assertEqual(resp_patch.status_code, 404)

        # 4. 越权绑定保护：User B 试图把 User A 的 source_id 绑定到自己的错题
        mistake_b = MistakeRecord.objects.create(
            user=self.user_b,
            subject=self.subject_math,
            source=source_b,
            custom_content="User B 的错题",
        )
        resp_bind = self.client_b.patch(
            f"/api/v1/mistakes/{mistake_b.id}/",
            data=json.dumps({"source_id": source_a.id}),
            content_type="application/json",
        )
        self.assertEqual(resp_bind.status_code, 404)
        mistake_b.refresh_from_db()
        self.assertEqual(mistake_b.source_id, source_b.id)

    def test_04_create_manage_and_delete_protection_api(self):
        """测试通过 API 动态创建、编辑、筛选错题本来源以及非空删除保护"""
        # 1. 创建错题来源
        create_resp = self.client_a.post(
            "/api/v1/mistakes/sources/create/",
            data=json.dumps({
                "name": "李林6套卷",
                "icon": "⚡",
                "badge_color": "#10b981",
                "description": "考研前夕全真模拟押题卷",
                "subject_id": self.subject_math.id,
            }),
            content_type="application/json",
        )
        self.assertEqual(create_resp.status_code, 201)
        created_source = create_resp.json()["source"]
        self.assertEqual(created_source["name"], "李林6套卷")
        self.assertEqual(created_source["icon"], "⚡")
        self.assertTrue(created_source["is_mine"])

        s_id = created_source["id"]

        # 2. 编辑来源
        edit_resp = self.client_a.patch(
            f"/api/v1/mistakes/sources/{s_id}/",
            data=json.dumps({
                "name": "李林6套卷(终极版)",
                "badge_color": "#059669",
            }),
            content_type="application/json",
        )
        self.assertEqual(edit_resp.status_code, 200)
        self.assertEqual(edit_resp.json()["name"], "李林6套卷(终极版)")

        # 3. 录入一道错题绑定该新来源并用 source 筛选
        m = MistakeRecord.objects.create(
            user=self.user_a,
            subject=self.subject_math,
            source_id=s_id,
            custom_content="测试题目",
        )
        filter_resp = self.client_a.get(f"/api/v1/mistakes/?source={s_id}")
        self.assertEqual(filter_resp.status_code, 200)
        self.assertEqual(len(filter_resp.json()["results"]), 1)
        self.assertEqual(filter_resp.json()["results"][0]["id"], m.id)
        self.assertEqual(filter_resp.json()["results"][0]["source"]["name"], "李林6套卷(终极版)")

        # 4. 非空删除硬防护：仍有错题时拒绝删除 (400)
        blocked_del = self.client_a.delete(f"/api/v1/mistakes/sources/{s_id}/")
        self.assertEqual(blocked_del.status_code, 400)
        self.assertTrue(MistakeSource.objects.filter(id=s_id).exists())

        # 5. 转移错题后允许删除并进入回收站
        m.source = self.source_a_660
        m.save()
        ok_del = self.client_a.delete(f"/api/v1/mistakes/sources/{s_id}/")
        self.assertEqual(ok_del.status_code, 200)
        self.assertTrue(ok_del.json()["success"])
        self.assertIn("recycle_batch_id", ok_del.json())
        self.assertFalse(MistakeSource.objects.filter(id=s_id).exists())

    def test_05_meta_api_reflects_private_sources(self):
        """测试 /api/v1/meta/ 仅返回当前登录用户的私有错题本来源"""
        MistakeSource.objects.create(
            user=self.user_a,
            name="张宇基础30讲",
            icon="📚",
        )
        MistakeSource.objects.create(
            user=self.user_b,
            name="仅B可见题本",
            icon="🔒",
        )

        resp_a = self.client_a.get("/api/v1/meta/")
        self.assertEqual(resp_a.status_code, 200)
        codes_a = [sc["code"] for sc in resp_a.json()["source_categories"]]
        self.assertIn("考研数学660", codes_a)
        self.assertIn("化工原理真题", codes_a)
        self.assertIn("张宇基础30讲", codes_a)
        self.assertNotIn("仅B可见题本", codes_a)

        resp_b = self.client_b.get("/api/v1/meta/")
        self.assertEqual(resp_b.status_code, 200)
        codes_b = [sc["code"] for sc in resp_b.json()["source_categories"]]
        self.assertEqual(codes_b, ["仅B可见题本"])

    def test_06_duplicate_name_guard_and_cross_user_same_name(self):
        """测试同用户重名拦截与跨用户同名错题本共存去重"""
        # 1. 同用户重复创建同名来源返回 400
        dup_resp = self.client_a.post(
            "/api/v1/mistakes/sources/create/",
            data=json.dumps({"name": "考研数学660"}),
            content_type="application/json",
        )
        self.assertEqual(dup_resp.status_code, 400)

        # 2. User B 创建同名 "考研数学660" 允许成功，各自独立互不重复
        b_create = self.client_b.post(
            "/api/v1/mistakes/sources/create/",
            data=json.dumps({"name": "考研数学660", "icon": "📘"}),
            content_type="application/json",
        )
        self.assertEqual(b_create.status_code, 201)
        self.assertNotEqual(b_create.json()["source"]["id"], self.source_a_660.id)

        # 3. 双方在 /meta/ 和 /mistakes/sources/ 中 "考研数学660" 均只出现一次且指向各自实例
        for client, expected_id in [
            (self.client_a, self.source_a_660.id),
            (self.client_b, b_create.json()["source"]["id"]),
        ]:
            meta_sources = client.get("/api/v1/meta/").json()["source_categories"]
            matched_meta = [sc for sc in meta_sources if sc["code"] == "考研数学660"]
            self.assertEqual(len(matched_meta), 1)
            self.assertEqual(matched_meta[0]["id"], expected_id)

            list_sources = client.get("/api/v1/mistakes/sources/").json()["results"]
            matched_list = [r for r in list_sources if r["name"] == "考研数学660"]
            self.assertEqual(len(matched_list), 1)
            self.assertEqual(matched_list[0]["id"], expected_id)
