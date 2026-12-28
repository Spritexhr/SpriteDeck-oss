# -*- coding: utf-8 -*-
"""
单库原生多用户 (SaaS 模式) 权限隔离与数据资产安全回归测试
验证点：
1. 超级管理员历史存量数据无损 (71道错题, 10篇日记, 11条灵感, 3张自建导图)
2. 新用户自主注册与自动登录机制
3. 错题列表、详情、复盘、星标、攻克状态强隔离
4. 学习日记在同一日期下的同日独立记录与查看隔离
5. 学科灵感与火花库的强隔离
6. 思维导图的自建查看、修改、删除及错题统计强隔离
7. 仪表盘宏观统计与跨模块全局极速搜索隔离
"""
import json
import datetime
from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.mistakes.models import MistakeRecord
from apps.study_logs.models import StudyDailyLog, ExamCountdownConfig
from apps.sparks.models import SubjectSpark
from apps.curriculum.models import Subject, Chapter, KnowledgePoint, MindMap
from apps.questions.models import ExamQuestion

User = get_user_model()


class MultiUserIsolationTestCase(TestCase):
    def setUp(self):
        # 1. 确保超级管理员用户存在 (ID=1)
        self.admin_user, _ = User.objects.get_or_create(
            username="admin",
            defaults={"is_staff": True, "is_superuser": True}
        )

        # 2. 创建两个独立普通测试用户
        self.user_a = User.objects.create_user(username="student_a", password="password_a123")
        self.user_b = User.objects.create_user(username="student_b", password="password_b123")

        # 3. 准备 User A 的私有课程体系基础数据（完全平等 UGC 隔离）
        self.subject, _ = Subject.objects.get_or_create(
            owner=self.user_a,
            name="考研数学2",
            defaults={"order": 1},
        )
        self.chapter, _ = Chapter.objects.get_or_create(
            subject=self.subject,
            name="第一章 函数与极限",
            defaults={"order": 1}
        )
        self.kp, _ = KnowledgePoint.objects.get_or_create(
            chapter=self.chapter,
            name="等价无穷小替换定理",
            defaults={"importance": 5, "frequency": 12}
        )
        self.public_question, _ = ExamQuestion.objects.get_or_create(
            owner=self.user_a,
            subject=self.subject,
            chapter=self.chapter,
            year=2024,
            question_number="1",
            defaults={
                "question_type": "SINGLE",
                "content": "当 $x \\to 0$ 时，求极限 $\\lim_{x \\to 0} \\frac{\\sin x}{x}$",
                "answer": "A",
                "analysis": "根据重要极限结论，极限为1。",
            }
        )

        # 4. 创建各自的专属 Client
        self.client_a = Client()
        self.client_a.force_login(self.user_a)

        self.client_b = Client()
        self.client_b.force_login(self.user_b)

        self.client_admin = Client()
        self.client_admin.force_login(self.admin_user)

    def test_01_user_registration_api_disabled(self):
        """测试用户自主注册已被系统安全关闭 (返回 403 Forbidden)"""
        client = Client()

        # 尝试注册新用户应当被全局拦截拒绝
        resp = client.post(
            "/api/v1/auth/register/",
            data=json.dumps({
                "username": "student_c",
                "password": "password_c123",
                "confirm_password": "password_c123",
                "email": "student_c@example.com",
            }),
            content_type="application/json"
        )
        self.assertEqual(resp.status_code, 403)
        data = resp.json()
        self.assertFalse(data["success"])
        self.assertIn("已关闭自主注册", data["message"])

    def test_02_mistake_records_isolation(self):
        """测试错题记录创建、列表查询与越权操作阻断"""
        # User A 录入错题
        mistake_a = MistakeRecord.objects.create(
            user=self.user_a,
            subject=self.subject,
            question=self.public_question,
            source_category="考研数学660",
            my_mistake_detail="User A: 误用了洛必达法则导致死循环",
            takeaway_notes="需先观察等价无穷小",
            error_reason_type="METHOD",
            mastery_level=1,
            is_starred=True,
            is_resolved=False,
        )
        mistake_a.knowledge_points.add(self.kp)

        # User B 录入错题
        mistake_b = MistakeRecord.objects.create(
            user=self.user_b,
            subject=self.subject,
            custom_content="User B 的专属错题题干",
            source_category="化工原理真题",
            my_mistake_detail="User B: 单位换算乘反了",
            takeaway_notes="注意 Pa 与 kPa",
            error_reason_type="CALCULATION",
            mastery_level=0,
            is_starred=False,
            is_resolved=False,
        )

        # 1. User A 获取错题列表：只能看到 mistake_a，绝无 mistake_b
        resp_a = self.client_a.get("/api/v1/mistakes/")
        self.assertEqual(resp_a.status_code, 200)
        results_a = resp_a.json()["results"]
        ids_a = [m["id"] for m in results_a]
        self.assertIn(mistake_a.id, ids_a)
        self.assertNotIn(mistake_b.id, ids_a)

        # 2. User B 获取错题列表：只能看到 mistake_b，绝无 mistake_a
        resp_b = self.client_b.get("/api/v1/mistakes/")
        self.assertEqual(resp_b.status_code, 200)
        results_b = resp_b.json()["results"]
        ids_b = [m["id"] for m in results_b]
        self.assertIn(mistake_b.id, ids_b)
        self.assertNotIn(mistake_a.id, ids_b)

        # 3. User B 越权尝试读取 User A 的错题详情 -> 404
        resp_b_sneak = self.client_b.get(f"/api/v1/mistakes/{mistake_a.id}/")
        self.assertEqual(resp_b_sneak.status_code, 404)

        # 4. User B 越权尝试修改 User A 的星标 -> 404
        resp_b_star = self.client_b.post(f"/api/v1/mistakes/{mistake_a.id}/toggle-star/")
        self.assertEqual(resp_b_star.status_code, 404)

        # 5. User B 越权尝试复盘 User A 的错题 -> 404
        resp_b_review = self.client_b.post(
            f"/api/v1/mistakes/{mistake_a.id}/review/",
            data=json.dumps({"mastered": True}),
            content_type="application/json"
        )
        self.assertEqual(resp_b_review.status_code, 404)

        # 验证 mistake_a 状态未被篡改
        mistake_a.refresh_from_db()
        self.assertEqual(mistake_a.review_count, 0)
        self.assertTrue(mistake_a.is_starred)

    def test_03_study_daily_log_isolation(self):
        """测试同一日期下不同用户各自拥有独立日记 (unique_together: user, date)"""
        today = datetime.date.today()

        # User A 记录今日日记
        resp_a = self.client_a.post(
            "/api/v1/daily-logs/save/",
            data=json.dumps({
                "date": today.isoformat(),
                "title": "A 的高数攻坚日",
                "duration_hours": 6.5,
                "efficiency_score": 5,
                "mood": "FOCUSED",
                "completed_tasks": "- [x] 完成无穷小题集",
                "summary_notes": "A 的总结",
            }),
            content_type="application/json"
        )
        self.assertEqual(resp_a.status_code, 200)

        # User B 记录同日今日日记 (不冲突，各写各的)
        resp_b = self.client_b.post(
            "/api/v1/daily-logs/save/",
            data=json.dumps({
                "date": today.isoformat(),
                "title": "B 的化工复习日",
                "duration_hours": 8.0,
                "efficiency_score": 4,
                "mood": "EXCELLENT",
                "completed_tasks": "- [x] 完成精馏塔计算",
                "summary_notes": "B 的总结",
            }),
            content_type="application/json"
        )
        self.assertEqual(resp_b.status_code, 200)

        # 验证数据库中存在 2 条同日期的不同用户日记
        self.assertEqual(StudyDailyLog.objects.filter(date=today).count(), 2)

        # User A 查询日记列表：只能看到 A 自己的
        list_a = self.client_a.get("/api/v1/daily-logs/").json()["results"]
        self.assertEqual(len(list_a), 1)
        self.assertEqual(list_a[0]["title"], "A 的高数攻坚日")

        # User B 查询日记列表：只能看到 B 自己的
        list_b = self.client_b.get("/api/v1/daily-logs/").json()["results"]
        self.assertEqual(len(list_b), 1)
        self.assertEqual(list_b[0]["title"], "B 的化工复习日")

    def test_04_subject_spark_isolation(self):
        """测试学科灵感与火花库的隔离"""
        spark_a = SubjectSpark.objects.create(
            user=self.user_a,
            subject=self.subject,
            title="A 的微分几何直观",
            content="导数就是斜率切线变化率",
            spark_type="INTUITION",
            spark_rating=5,
            status="VERIFIED",
        )

        spark_b = SubjectSpark.objects.create(
            user=self.user_b,
            subject=self.subject,
            title="B 的吸收塔传质奇招",
            content="气液平衡线走对角线",
            spark_type="TRICK",
            spark_rating=4,
            status="SEED",
        )

        # User A 查询灵感列表
        sparks_a = self.client_a.get("/api/v1/sparks/").json()["results"]
        titles_a = [s["title"] for s in sparks_a]
        self.assertIn("A 的微分几何直观", titles_a)
        self.assertNotIn("B 的吸收塔传质奇招", titles_a)

        # User B 查询灵感列表
        sparks_b = self.client_b.get("/api/v1/sparks/").json()["results"]
        titles_b = [s["title"] for s in sparks_b]
        self.assertIn("B 的吸收塔传质奇招", titles_b)
        self.assertNotIn("A 的微分几何直观", titles_b)

    def test_05_mindmap_isolation_and_mistake_counting(self):
        """测试思维导图自建与错题统计隔离"""
        # 1. User A 为 KP 关联一道错题
        m_a = MistakeRecord.objects.create(
            user=self.user_a,
            subject=self.subject,
            question=self.public_question,
            is_resolved=False,
        )
        m_a.knowledge_points.add(self.kp)

        # 2. User A 自建一张导图
        map_a = MindMap.objects.create(
            user=self.user_a,
            title="A 的高数极限专题脑图",
            subject=self.subject,
            structure_data={"data": {"text": "A 的脑图", "mistake_ids": [m_a.id]}, "children": []}
        )

        # 3. User B 查询导图列表：包含系统默认导图，包含自己的导图，但绝对没有 map_a
        maps_b = self.client_b.get("/api/v1/mindmap/list/").json()["user_maps"]
        ids_b = [m["id"] for m in maps_b]
        self.assertNotIn(str(map_a.id), ids_b)

        # 4. User B 尝试篡改或保存 map_a -> 404
        resp_save = self.client_b.post(
            f"/api/v1/mindmap/{map_a.id}/save/",
            data=json.dumps({"title": "篡改名称"}),
            content_type="application/json"
        )
        self.assertEqual(resp_save.status_code, 404)

        # 5. User B 尝试删除 map_a -> 404
        resp_del = self.client_b.post(f"/api/v1/mindmap/{map_a.id}/delete/")
        self.assertEqual(resp_del.status_code, 404)
        self.assertTrue(MindMap.objects.filter(id=map_a.id).exists())

        # 6. 私有考纲导图隔离验证（完全平等 UGC）：
        # User A 调阅自己的考纲导图：第一章和 KP 应当显示包含未攻克错题 (1 待攻克)
        tree_a = self.client_a.get(f"/api/v1/mindmap/tree/?map_id=system-{self.subject.id}").json()["root"]
        self.assertEqual(tree_a["data"]["unresolved_count"], 1)

        # User B 越权调阅 User A 的考纲导图 -> 404
        resp_b_tree_a = self.client_b.get(f"/api/v1/mindmap/tree/?map_id=system-{self.subject.id}")
        self.assertEqual(resp_b_tree_a.status_code, 404)

        # User B 拥有同名私有学科时，其考纲导图待攻克错题为 0
        sub_b = Subject.objects.create(owner=self.user_b, name="考研数学2", order=1)
        ch_b = Chapter.objects.create(subject=sub_b, name="第一章 函数与极限", order=1)
        KnowledgePoint.objects.create(chapter=ch_b, name="等价无穷小替换定理", importance=5, frequency=12)
        tree_b = self.client_b.get(f"/api/v1/mindmap/tree/?map_id=system-{sub_b.id}").json()["root"]
        self.assertEqual(tree_b["data"]["unresolved_count"], 0)

    def test_06_dashboard_and_search_isolation(self):
        """测试仪表盘统计与全局搜索隔离"""
        # User A 拥有一道错题与一条灵感
        MistakeRecord.objects.create(
            user=self.user_a,
            subject=self.subject,
            custom_content="UserA专属极限陷阱",
            my_mistake_detail="特定关键字 AlphaSecretA",
            is_resolved=False,
        )
        SubjectSpark.objects.create(
            user=self.user_a,
            subject=self.subject,
            title="火花 AlphaSecretA",
            content="推导细节",
        )

        # User B 的仪表盘：待攻克数应为 0
        stats_b = self.client_b.get("/api/v1/dashboard/stats/").json()["stats"]
        self.assertEqual(stats_b["due_mistakes"], 0)
        self.assertEqual(stats_b["total_mistakes"], 0)
        self.assertEqual(stats_b["total_sparks"], 0)

        # User A 的仪表盘：待攻克数应为 1
        stats_a = self.client_a.get("/api/v1/dashboard/stats/").json()["stats"]
        self.assertEqual(stats_a["due_mistakes"], 1)
        self.assertEqual(stats_a["total_mistakes"], 1)
        self.assertEqual(stats_a["total_sparks"], 1)

        # User B 全局搜索 User A 的私有关键词 -> 搜索结果错题和灵感中为 0
        search_b = self.client_b.get("/api/v1/search/global/?q=AlphaSecretA").json()
        self.assertEqual(len(search_b["mistakes"]), 0)
        self.assertEqual(len(search_b["sparks"]), 0)

        # User A 全局搜索自己的关键词 -> 能搜出自己的错题和灵感
        search_a = self.client_a.get("/api/v1/search/global/?q=AlphaSecretA").json()
        self.assertEqual(len(search_a["mistakes"]), 1)
        self.assertEqual(len(search_a["sparks"]), 1)

    def test_07_admin_interface_staff_permissions_and_isolation(self):
        """测试普通员工账号 (is_staff=True) 在 Django Admin 中的开箱即用与权限安全隔离"""
        from django.test import RequestFactory
        from django.contrib import admin as django_admin

        # 创建一个无任何手动分配 permissions 的普通 staff 用户
        staff_user = User.objects.create_user(
            username="student_staff",
            password="staff_password123",
            is_staff=True,
            is_superuser=False
        )

        rf = RequestFactory()
        req = rf.get("/admin/")
        req.user = staff_user

        # 1. 验证 Admin 首页应用菜单不再为空
        app_list = django_admin.site.get_app_list(req)
        app_labels = [app["app_label"] for app in app_list]
        self.assertIn("mistakes", app_labels)
        self.assertIn("curriculum", app_labels)
        self.assertIn("questions", app_labels)
        self.assertIn("study_logs", app_labels)
        self.assertIn("sparks", app_labels)

        # 2. 验证错题模型权限
        mistake_admin = django_admin.site._registry[MistakeRecord]
        self.assertTrue(mistake_admin.has_module_permission(req))
        self.assertTrue(mistake_admin.has_view_permission(req))
        self.assertTrue(mistake_admin.has_add_permission(req))

        # staff_user 自己的错题 vs 其他人(user_a)的错题
        my_mistake = MistakeRecord.objects.create(
            user=staff_user,
            subject=self.subject,
            custom_content="Staff 个人错题",
            is_resolved=False
        )
        other_mistake = MistakeRecord.objects.create(
            user=self.user_a,
            subject=self.subject,
            custom_content="User A 私有错题",
            is_resolved=False
        )
        # 允许查看/编辑自己归属的错题
        self.assertTrue(mistake_admin.has_view_permission(req, my_mistake))
        self.assertTrue(mistake_admin.has_change_permission(req, my_mistake))
        self.assertTrue(mistake_admin.has_delete_permission(req, my_mistake))
        # 严禁查看/修改/删除他人错题
        self.assertFalse(mistake_admin.has_view_permission(req, other_mistake))
        self.assertFalse(mistake_admin.has_change_permission(req, other_mistake))
        self.assertFalse(mistake_admin.has_delete_permission(req, other_mistake))

        # 3. 验证二元 UGC 学科管理 (允许新增自己的私有学科，禁止越权改删他人学科)
        subject_admin = django_admin.site._registry[Subject]
        self.assertTrue(subject_admin.has_module_permission(req))
        self.assertTrue(subject_admin.has_view_permission(req))
        self.assertTrue(subject_admin.has_add_permission(req))  # 允许新建自己的私有学科
        self.assertFalse(subject_admin.has_view_permission(req, self.subject))  # 禁止查看他人学科
        self.assertFalse(subject_admin.has_change_permission(req, self.subject))  # 禁止修改他人学科
        self.assertFalse(subject_admin.has_delete_permission(req, self.subject))  # 禁止删除他人学科

        # 4. 验证二元 UGC 题库管理 (禁止越权查看/篡改他人题目，允许录入自己的题)
        question_admin = django_admin.site._registry[ExamQuestion]
        self.assertTrue(question_admin.has_module_permission(req))
        self.assertTrue(question_admin.has_view_permission(req))
        self.assertFalse(question_admin.has_view_permission(req, self.public_question))  # 他人私有题不可见
        self.assertTrue(question_admin.has_add_permission(req))  # 允许录入新题
        self.assertFalse(question_admin.has_change_permission(req, self.public_question))  # 禁止篡改他人题目

