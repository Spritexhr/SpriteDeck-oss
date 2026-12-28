import json
import os
import shutil
import tempfile
from io import StringIO
from django.contrib.auth import get_user_model
from django.test import TestCase, Client, override_settings
from django.core.management import call_command
from exams.models import Subject, Chapter, KnowledgePoint, ExamQuestion, MistakeRecord
from exams.services.intake_service import intake_mistake, resolve_or_create_knowledge_points


class IntakeServiceTestCase(TestCase):
    """测试错题智能录入服务核心逻辑"""

    def setUp(self):
        self.subject = Subject.objects.create(name="化工原理", code="chemical")
        self.chapter = Chapter.objects.create(subject=self.subject, name="第一章 流体流动", order=1)
        self.kp = KnowledgePoint.objects.create(
            chapter=self.chapter,
            name="柏努利方程应用",
            importance=5,
            frequency=10,
        )

    def test_fuzzy_match_knowledge_points(self):
        """测试考点模糊匹配与新建"""
        # 1. 匹配已有考点（即使名称包含部分词）
        matched = resolve_or_create_knowledge_points(self.chapter, ["柏努利方程"])
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0].id, self.kp.id)
        self.assertEqual(matched[0].frequency, 10)  # 考频不再由普通匹配随意自增，严格从真题反推

        # 验证从真题关联反推计算考查频次
        question = ExamQuestion.objects.create(
            subject=self.subject,
            chapter=self.chapter,
            year=2024,
            question_type="CALCULATION",
            content="利用柏努利方程求解输送管路流量",
        )
        question.knowledge_points.add(self.kp)
        self.kp.refresh_from_db()
        self.assertEqual(self.kp.frequency, 1)  # 关联真题后自动反推同步为真实真题数 1

        # 2. 不存在时自动新建考点
        new_matched = resolve_or_create_knowledge_points(self.chapter, ["离心泵汽蚀余量计算"])
        self.assertEqual(len(new_matched), 1)
        self.assertEqual(new_matched[0].name, "离心泵汽蚀余量计算")
        self.assertEqual(new_matched[0].chapter, self.chapter)
        self.assertEqual(new_matched[0].frequency, 0)  # 新建考点尚未关联真题，频次为 0

    def test_dual_write_intake_mistake(self):
        """测试双重入库 (ExamQuestion + MistakeRecord)"""
        payload = {
            "subject_name": "化工原理",
            "chapter_name": "第一章 流体流动",
            "knowledge_points": ["柏努利方程应用"],
            "question_type": "CALCULATION",
            "question_number": "2021年计算题(一)",
            "year": 2021,
            "score": 15.0,
            "difficulty": 4,
            "content": "已知水在内径为 $d=50\\text{ mm}$ 的水平管道内流动，截面1处静压强为 $p_1=200\\text{ kPa}$ ...",
            "options": {},
            "sub_questions": [{"num": "(1)", "content": "求流速 $u$"}],
            "answer": "由柏努利方程计算得 $u=2.5\\text{ m/s}$",
            "analysis": "选取水平管轴线为基准面列方程。",
            "trap_analysis": "注意表压强与绝压强换算。",
            "error_reason_type": "CALCULATION",
            "my_mistake_detail": "公式计算时单位没有换算为国际单位 Pa。",
            "takeaway_notes": "做流体流动题首选换算全部单位为标准国际单位制！",
            "mastery_level": 0,
            "is_starred": True,
        }

        res = intake_mistake(payload=payload, dual_write_exam=True)
        self.assertTrue(res["success"])
        self.assertIsNotNone(res["mistake_id"])
        self.assertIsNotNone(res["question_id"])

        # 验证数据库记录
        mistake = MistakeRecord.objects.get(id=res["mistake_id"])
        question = ExamQuestion.objects.get(id=res["question_id"])

        self.assertEqual(mistake.question, question)
        self.assertEqual(mistake.error_reason_type, "CALCULATION")
        self.assertTrue(mistake.is_starred)
        self.assertIn(self.kp, mistake.knowledge_points.all())
        self.assertIn(self.kp, question.knowledge_points.all())
        self.assertEqual(question.year, 2021)
        self.assertEqual(mistake.mastery_level, 0)
        self.assertIsNotNone(mistake.next_review_at)

    def test_mistake_only_intake(self):
        """测试仅录入错题本 (不沉淀到真题库)"""
        payload = {
            "subject_name": "化工原理",
            "content": "自定义一道课堂练习错题",
            "answer": "正确答案为 C",
            "error_reason_type": "CONCEPT",
            "my_mistake_detail": "概念理解偏差",
        }
        res = intake_mistake(payload=payload, dual_write_exam=False)
        self.assertTrue(res["success"])
        self.assertIsNone(res["question_id"])

        mistake = MistakeRecord.objects.get(id=res["mistake_id"])
        self.assertIsNone(mistake.question)
        self.assertEqual(mistake.custom_content, "自定义一道课堂练习错题")


# 1x1 PNG，经 data URL 传入，避免纯 Base64 短于 200 字符时被当成路径
PNG_DATA_URL = (
    "data:image/png;base64,"
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


class IntakeImageAttachmentTestCase(TestCase):
    """原图经 Base64 写入错题 custom_image；双写时真题 raw_image 同时有图；非法路径不落库。"""

    def setUp(self):
        self.media_root = tempfile.mkdtemp()
        self.media_override = override_settings(MEDIA_ROOT=self.media_root)
        self.media_override.enable()
        get_user_model().objects.create_user(username="demo_owner", password="test-pass-123")
        Subject.objects.create(name="化工原理", code="chem-image")

    def tearDown(self):
        self.media_override.disable()
        shutil.rmtree(self.media_root, ignore_errors=True)

    def test_base64_mistake_only_attaches_custom_image(self):
        """Base64 只录错题时 custom_image 非空。"""
        res = intake_mistake(
            payload={"subject_name": "化工原理", "content": "带原图的错题", "answer": "A"},
            image_source=PNG_DATA_URL,
            dual_write_exam=False,
        )
        self.assertTrue(res["success"], res.get("error"))
        self.assertTrue(res["image_attached"])
        self.assertTrue(res["custom_image"])
        self.assertIsNone(res["question_id"])
        mistake = MistakeRecord.objects.get(id=res["mistake_id"])
        self.assertTrue(mistake.custom_image.name)

    def test_base64_dual_write_attaches_both_images(self):
        """Base64 双写时错题 custom_image 与真题 raw_image 都非空。"""
        res = intake_mistake(
            payload={
                "subject_name": "化工原理",
                "content": "双写带原图",
                "answer": "B",
                "question_type": "CALCULATION",
            },
            image_source=PNG_DATA_URL,
            dual_write_exam=True,
        )
        self.assertTrue(res["success"], res.get("error"))
        self.assertTrue(res["image_attached"])
        mistake = MistakeRecord.objects.get(id=res["mistake_id"])
        question = ExamQuestion.objects.get(id=res["question_id"])
        self.assertTrue(mistake.custom_image.name)
        self.assertTrue(question.raw_image.name)

    def test_missing_local_path_does_not_create_record(self):
        """调用方本机路径在服务端不存在时，不产生无图错题或真题。"""
        before_mistakes = MistakeRecord.objects.count()
        before_questions = ExamQuestion.objects.count()
        res = intake_mistake(
            payload={"subject_name": "化工原理", "content": "不应入库"},
            image_source="/nonexistent/local/no-such-mistake-photo.png",
            dual_write_exam=True,
        )
        self.assertFalse(res["success"])
        self.assertIn("不存在", res["error"])
        self.assertEqual(res["custom_image"], "")
        self.assertFalse(res["image_attached"])
        self.assertEqual(MistakeRecord.objects.count(), before_mistakes)
        self.assertEqual(ExamQuestion.objects.count(), before_questions)


class CommandTestCase(TestCase):
    """测试 manage.py intake_mistake 命令行工具"""

    def test_intake_command_with_json(self):
        payload = {
            "subject_name": "数学一",
            "chapter_name": "高等数学-极限",
            "knowledge_points": ["泰勒公式求极限"],
            "content": "求极限 $\\lim_{x \\to 0} \\frac{x - \\sin x}{x^3}$",
            "answer": "原式 $=\\frac{1}{6}$",
            "error_reason_type": "TRAP",
        }
        out = StringIO()
        call_command("intake_mistake", json=json.dumps(payload), stdout=out)
        output = out.getvalue()
        self.assertIn("成功录入错题", output)
        self.assertIn("JSON_RESULT", output)


class APITestCase(TestCase):
    """测试 REST API 接口"""

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="api_test_user",
            password="api_test_password123",
        )
        self.client = Client()
        self.client.force_login(self.user)
        self.subject = Subject.objects.create(name="化工原理", code="chemical", owner=self.user)
        self.chapter = Chapter.objects.create(subject=self.subject, name="第一章 流体流动")
        self.kp = KnowledgePoint.objects.create(
            chapter=self.chapter,
            name="雷诺数与流型判定",
            importance=4,
        )

    def test_api_intake_mistake_json(self):
        payload = {
            "subject_name": "化工原理",
            "chapter_name": "第一章 流体流动",
            "knowledge_points": ["雷诺数与流型判定"],
            "content": "液体在圆管内流动，已知雷诺数 $Re=1800$ ...",
            "answer": "因 $Re < 2000$，处于层流区。",
            "error_reason_type": "CONCEPT",
        }
        res = self.client.post(
            "/api/mistakes/intake/",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertIn("admin_mistake_url", data)

    def test_api_list_knowledge_points(self):
        res = self.client.get("/api/knowledge-points/?subject=化工原理&q=雷诺数")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertGreaterEqual(data["total"], 1)
        self.assertEqual(data["results"][0]["name"], "雷诺数与流型判定")


class DailyLogAndSparkTestCase(TestCase):
    """测试学习日记与学科 Spark 灵感记录功能"""

    def setUp(self):
        self.subject = Subject.objects.create(name="考研数学二", code="math2")
        self.chapter = Chapter.objects.create(subject=self.subject, name="第一章 极限与连续", order=1)
        self.kp = KnowledgePoint.objects.create(
            chapter=self.chapter,
            name="等价无穷小代换",
            importance=5,
        )

    def test_study_daily_log_creation(self):
        """测试学习日记创建与科目关联"""
        from exams.models import StudyDailyLog
        import datetime

        log = StudyDailyLog.objects.create(
            date=datetime.date(2026, 8, 28),
            title="强化阶段 D25 - 极限泰勒公式突破",
            duration_hours=8.5,
            efficiency_score=5,
            mood="EXCELLENT",
            completed_tasks="- [x] 高数 880 题 10 道\n- [x] 复习错题 5 道",
            blockers_and_questions="泰勒展开阶数确定原则",
            tomorrow_plan="攻坚导数定义大题",
            summary_notes="今天心流状态很好，效率很高！",
        )
        log.subjects.add(self.subject)

        self.assertEqual(StudyDailyLog.objects.count(), 1)
        self.assertEqual(log.subjects.first(), self.subject)
        self.assertIn("D25", str(log))
        self.assertEqual(log.duration_hours, 8.5)

    def test_subject_spark_creation_and_actions(self):
        """测试学科 Spark 灵感记录与状态流转"""
        from exams.models import SubjectSpark

        spark = SubjectSpark.objects.create(
            subject=self.subject,
            chapter=self.chapter,
            title="将等价无穷小看作曲线在零点处的切线多项式局部逼近",
            spark_type="INTUITION",
            content="从几何角度理解 $\\sin x \\sim x$ 即为 $y=\\sin x$ 在 $x=0$ 处切线方程 $y=x$ ...",
            spark_rating=5,
            status="DRAFT",
        )
        spark.knowledge_points.add(self.kp)

        self.assertEqual(SubjectSpark.objects.count(), 1)
        self.assertEqual(spark.status, "DRAFT")
        self.assertIn(self.kp, spark.knowledge_points.all())
        self.assertIn("考研数学二", str(spark))


class TruncationAnnotationTestCase(TestCase):
    """测试截断标注模型简化与批量入库兼容性"""

    def setUp(self):
        self.subject = Subject.objects.create(name="化工原理", code="chemical")
        self.chapter = Chapter.objects.create(subject=self.subject, name="第一章 流体流动", order=1)

    def test_truncation_choices_and_properties(self):
        """测试 truncation_type 字段选项与兼容属性"""
        # 1. 默认无截断题目
        q_normal = ExamQuestion.objects.create(
            subject=self.subject,
            chapter=self.chapter,
            year=2005,
            page=25,
            question_type="CHOICE",
            question_number="1",
            content="标准孔板流量计测量管中流量...",
        )
        self.assertEqual(q_normal.truncation_type, "NONE")
        self.assertFalse(q_normal.is_truncated)
        self.assertFalse(q_normal.is_truncated_at_bottom)
        self.assertFalse(q_normal.is_truncated_at_top)

        # 2. 底部截断题目
        q_bottom = ExamQuestion.objects.create(
            subject=self.subject,
            chapter=self.chapter,
            year=2005,
            page=25,
            question_type="CHOICE",
            question_number="2",
            truncation_type="BOTTOM",
            content="4、用标准孔板流量计测量管中流量 (待续下一页)...",
        )
        self.assertEqual(q_bottom.truncation_type, "BOTTOM")
        self.assertTrue(q_bottom.is_truncated)
        self.assertTrue(q_bottom.is_truncated_at_bottom)
        self.assertFalse(q_bottom.is_truncated_at_top)

        # 3. 顶部截断题目
        q_top = ExamQuestion.objects.create(
            subject=self.subject,
            chapter=self.chapter,
            year=2005,
            page=26,
            question_type="CHOICE",
            question_number="2(续)",
            truncation_type="TOP",
            content="D. 选项D  E. 选项E (承接上一页)",
        )
        self.assertEqual(q_top.truncation_type, "TOP")
        self.assertTrue(q_top.is_truncated)
        self.assertFalse(q_top.is_truncated_at_bottom)
        self.assertTrue(q_top.is_truncated_at_top)

    def test_exam_intake_truncation_normalization(self):
        """测试批量入库流水线中的截断标注规范化与平稳入库"""
        from exams.services.exam_intake_service import intake_exam_questions

        samples = [
            {
                "page": 25,
                "q_index_in_page": 1,
                "year": 2005,
                "question_type": "CHOICE",
                "question_number": "4",
                "content": "孔板流量计主干...",
                "options": {"A": "A1", "B": "B1"},
                "truncation_type": "BOTTOM",
                "chapter": "第一章 流体流动",
            },
            {
                "page": 26,
                "q_index_in_page": 1,
                "year": 2005,
                "question_type": "CHOICE",
                "question_number": "5",
                "content": "C. C1  D. D1",
                "options": {"C": "C1", "D": "D1"},
                "is_cross_page_continuation": True,  # 兼容旧标记
                "chapter": "第一章 流体流动",
            }
        ]

        res = intake_exam_questions(samples, target_year=2005, subject_name="化工原理", auto_crop=False)
        self.assertTrue(res["success"])
        self.assertEqual(res["created_count"], 2)

        q1 = ExamQuestion.objects.get(id=res["created_ids"][0])
        q2 = ExamQuestion.objects.get(id=res["created_ids"][1])

        self.assertEqual(q1.truncation_type, "BOTTOM")
        self.assertTrue(q1.is_truncated_at_bottom)
        self.assertEqual(q2.truncation_type, "TOP")
        self.assertTrue(q2.is_truncated_at_top)

class AdminDeleteConfirmationTestCase(TestCase):
    """测试 Admin 视图及删除确认页面渲染稳定性"""

    def setUp(self):
        from django.contrib.auth.models import User
        self.client = Client()
        self.admin_user = User.objects.create_superuser(
            username="admin_test",
            email="admin@test.com",
            password="adminpassword123",
        )
        self.client.force_login(self.admin_user)

        self.subject = Subject.objects.create(name="化工原理", code="chemical")
        self.chapter = Chapter.objects.create(subject=self.subject, name="第一章 流体流动", order=1)
        self.kp = KnowledgePoint.objects.create(
            chapter=self.chapter,
            name="柏努利方程应用",
            importance=5,
            frequency=10,
        )
        self.question = ExamQuestion.objects.create(
            subject=self.subject,
            chapter=self.chapter,
            year=2021,
            question_type="CALCULATION",
            content="测试题目题干",
            score=10.0,
        )
        from exams.models import StudyDailyLog, SubjectSpark
        import datetime
        self.daily_log = StudyDailyLog.objects.create(
            date=datetime.date(2026, 9, 1),
            title="没那么高效率的一天",
            duration_hours=5.0,
            efficiency_score=3,
            mood="STEADY",
        )
        self.daily_log.subjects.add(self.subject)

        self.spark = SubjectSpark.objects.create(
            subject=self.subject,
            title="灵感测试",
            spark_type="INTUITION",
            content="内容测试",
        )

    def test_study_daily_log_delete_confirmation_view(self):
        """测试学习日记删除确认页正常响应 HTTP 200 且包含必要元素"""
        url = f"/admin/study_logs/studydailylog/{self.daily_log.id}/delete/"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "没那么高效率的一天")
        self.assertContains(response, "学习日记")

    def test_exam_question_delete_confirmation_view(self):
        """测试真题删除确认页正常响应 HTTP 200"""
        url = f"/admin/questions/examquestion/{self.question.id}/delete/"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def test_subject_spark_delete_confirmation_view(self):
        """测试灵感记录删除确认页正常响应 HTTP 200"""
        url = f"/admin/sparks/subjectspark/{self.spark.id}/delete/"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)


class ExamCountdownTestCase(TestCase):
    """测试考研倒计时模型、周数进度推算与 API 响应"""

    def setUp(self):
        from apps.study_logs.models import ExamCountdownConfig
        from django.contrib.auth import get_user_model
        import datetime
        User = get_user_model()
        self.user = User.objects.create_user(username="test_countdown_user", password="password")
        self.config = ExamCountdownConfig.objects.create(
            user=self.user,
            title="2027年全国硕士研究生招生考试 (2026初试)",
            exam_date_start=datetime.date(2026, 12, 19),
            exam_date_end=datetime.date(2026, 12, 20),
            first_week_start=datetime.date(2026, 9, 14),
            target_score="380+",
            slogan="一战成硕",
            is_active=True,
        )
        self.client = Client()
        self.client.force_login(self.user)

    def test_calculate_countdown_upcoming(self):
        """测试 9.14 前蓄力期计算 (如 2026-09-12)"""
        import datetime
        data = self.config.calculate_countdown(datetime.date(2026, 9, 12))
        self.assertEqual(data["days_remaining"], 98)
        self.assertEqual(data["days_until_first_week"], 2)
        self.assertEqual(data["status"], "upcoming")
        self.assertEqual(data["total_weeks"], 14)
        self.assertEqual(data["current_week"], 0)
        self.assertEqual(data["current_week_day_name"], "周六")
        self.assertEqual(len(data["weeks_roadmap"]), 14)

    def test_calculate_countdown_first_week(self):
        """测试 9.14 第 1 周第 1 天推算"""
        import datetime
        data = self.config.calculate_countdown(datetime.date(2026, 9, 14))
        self.assertEqual(data["days_remaining"], 96)
        self.assertEqual(data["status"], "in_progress")
        self.assertEqual(data["current_week"], 1)
        self.assertEqual(data["current_week_day_name"], "周一")
        self.assertTrue(data["weeks_roadmap"][0]["is_current"])

    def test_calculate_countdown_exam_day(self):
        """测试 12.19 考研初试首日推算"""
        import datetime
        data = self.config.calculate_countdown(datetime.date(2026, 12, 19))
        self.assertEqual(data["status"], "exam_day")
        self.assertEqual(data["current_week"], 14)

    def test_api_get_countdown(self):
        """测试 GET /api/v1/countdown/ 接口"""
        response = self.client.get("/api/v1/countdown/")
        self.assertEqual(response.status_code, 200)
        json_data = response.json()
        self.assertIn("days_remaining", json_data)
        self.assertIn("current_week", json_data)
        self.assertIn("weeks_roadmap", json_data)
        self.assertEqual(json_data["total_weeks"], 14)

    def test_api_dashboard_stats_includes_countdown(self):
        """测试 GET /api/v1/dashboard/stats/ 中已包含 countdown 字段"""
        response = self.client.get("/api/v1/dashboard/stats/")
        self.assertEqual(response.status_code, 200)
        json_data = response.json()
        self.assertIn("countdown", json_data)
        self.assertEqual(json_data["countdown"]["total_weeks"], 14)


class AdminStabilityTestCase(TestCase):
    """验证 Django Admin 架构稳定性与解耦重构"""

    def setUp(self):
        from django.contrib.auth import get_user_model
        User = get_user_model()
        self.admin_user = User.objects.create_superuser(
            username="admin_test", email="admin@test.com", password="password"
        )
        self.client = Client()
        self.client.force_login(self.admin_user)

    def test_chapter_cascade_filter_import_decoupling(self):
        """测试 ChapterCascadeListFilter 既可在业务层导入，也可通过通用层懒加载兼容"""
        from apps.curriculum.filters import ChapterCascadeListFilter as F1
        from apps.common.admin_utils import ChapterCascadeListFilter as F2
        self.assertIs(F1, F2)

    def test_exam_question_admin_decoupled_from_mistakes(self):
        """测试 ExamQuestionAdmin 已解除对 MistakeRecordInline 的反向耦合"""
        from django.contrib import admin
        from apps.questions.models import ExamQuestion
        from apps.questions.admin import ExamQuestionAdmin
        from apps.curriculum.models import Chapter

        eq_admin = admin.site._registry.get(ExamQuestion)
        self.assertIsNotNone(eq_admin)
        # 确保 inlines 中不再挂载 MistakeRecordInline
        inline_model_names = [inline.model.__name__ for inline in eq_admin.inlines]
        self.assertNotIn("MistakeRecord", inline_model_names)
        # 确保已启用 select_related 优化 N+1 查询
        self.assertIn("subject", eq_admin.list_select_related)
        self.assertIn("chapter", eq_admin.list_select_related)

    def test_admin_changelist_views_render_ok(self):
        """测试所有核心模型的后台变更列表页均可正常渲染 (HTTP 200)"""
        endpoints = [
            "/admin/curriculum/subject/",
            "/admin/curriculum/chapter/",
            "/admin/curriculum/knowledgepoint/",
            "/admin/curriculum/mindmap/",
            "/admin/questions/examquestion/",
            "/admin/mistakes/mistakerecord/",
            "/admin/mistakes/mistakesource/",
            "/admin/study_logs/studydailylog/",
            "/admin/sparks/subjectspark/",
        ]
        for url in endpoints:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)


class ExamWriteSafetyTestCase(TestCase):
    """真题写入不得删行、不得用空图覆盖、歧义键必须拒绝。"""

    def setUp(self):
        import tempfile
        from PIL import Image

        self.subject = Subject.objects.create(name="写入保护科目", code="write-guard")
        self.tmp = tempfile.TemporaryDirectory()
        self.media = self.tmp.name
        image_dir = os.path.join(self.media, "questions", "raw_scans", "2005")
        os.makedirs(image_dir)
        Image.new("RGB", (8, 8), "white").save(os.path.join(image_dir, "keep.png"))
        self.image_rel = "questions/raw_scans/2005/keep.png"

    def tearDown(self):
        self.tmp.cleanup()

    def _intake(self, rows, **kwargs):
        from django.test import override_settings
        from exams.services.exam_intake_service import intake_exam_questions

        with override_settings(MEDIA_ROOT=self.media):
            return intake_exam_questions(
                rows,
                target_year=kwargs.pop("target_year", 2005),
                subject_name=self.subject.name,
                subject=self.subject,
                **kwargs,
            )

    def _row(self, number="1", content="题干", **extra):
        row = {
            "year": 2005,
            "question_type": "CALCULATION",
            "question_number": number,
            "content": content,
        }
        row.update(extra)
        return row

    def test_repeat_intake_updates_same_row(self):
        first = self._intake([self._row(content="第一版", raw_image_path=self.image_rel, answer="旧答案")])
        second = self._intake([self._row(content="第二版", raw_image_path="", answer="")])
        self.assertEqual(ExamQuestion.objects.filter(subject=self.subject).count(), 1)
        self.assertEqual(second["created_count"], 0)
        self.assertEqual(second["updated_count"], 1)
        question = ExamQuestion.objects.get(pk=first["created_ids"][0])
        self.assertEqual(question.content, "第二版")
        self.assertEqual(question.answer, "旧答案")
        self.assertEqual(question.raw_image.name, self.image_rel)

    def test_missing_image_rolls_back(self):
        self._intake([self._row(content="原题干")])
        from exams.services.exam_intake_service import ExamWriteError
        with self.assertRaises(ExamWriteError):
            self._intake([self._row(content="被回滚", raw_image_path="questions/missing.png")])
        question = ExamQuestion.objects.get(subject=self.subject)
        self.assertEqual(question.content, "原题干")

    def test_partial_payload_does_not_retire(self):
        self._intake([self._row(number="1", content="第一题"), self._row(number="2", content="第二题")])
        self._intake([self._row(number="1", content="只改第一题")])
        active_numbers = set(
            ExamQuestion.objects.filter(subject=self.subject, is_active=True).values_list("question_number", flat=True)
        )
        self.assertEqual(active_numbers, {"1", "2"})

    def test_sync_paper_retires_without_deleting_or_unlinking(self):
        from django.contrib.auth.models import User

        res = self._intake([self._row(number="1", content="留下"), self._row(number="2", content="停用")])
        kept_id, retired_id = res["created_ids"]
        user = User.objects.create_user(username="writer", password="secret")
        mistake = MistakeRecord.objects.create(user=user, subject=self.subject, question_id=retired_id)
        synced = self._intake([self._row(number="1", content="留下")], sync_paper=True)
        self.assertEqual(synced["retired_count"], 1)
        self.assertEqual(ExamQuestion.objects.filter(subject=self.subject).count(), 2)
        retired = ExamQuestion.objects.get(pk=retired_id)
        self.assertFalse(retired.is_active)
        self.assertTrue(ExamQuestion.objects.get(pk=kept_id).is_active)
        mistake.refresh_from_db()
        self.assertEqual(mistake.question_id, retired_id)

    def test_clear_old_is_rejected(self):
        self._intake([self._row()])
        from exams.services.exam_intake_service import ExamWriteError
        with self.assertRaises(ExamWriteError):
            self._intake([self._row(content="不该删")], clear_old=True)
        self.assertEqual(ExamQuestion.objects.filter(subject=self.subject).count(), 1)

    def test_ambiguous_key_refuses_answer_and_upsert(self):
        from exams.services.exam_intake_service import ExamWriteError, set_exam_answers

        ExamQuestion.objects.create(subject=self.subject, year=2005, question_type="SHORT_ANSWER", question_number="1", content="理论题")
        ExamQuestion.objects.create(subject=self.subject, year=2005, question_type="SHORT_ANSWER", question_number="1", content="实验题")
        with self.assertRaises(ExamWriteError):
            set_exam_answers(subject=self.subject, year=2005, question_number="1", answer="不能猜")
        with self.assertRaises(ExamWriteError):
            self._intake([self._row(question_type="SHORT_ANSWER", content="也不能猜")])
        self.assertEqual(ExamQuestion.objects.filter(subject=self.subject, is_active=True).count(), 2)

    def test_single_stays_single_and_update_is_not_a_new_id(self):
        original = ExamQuestion.objects.create(
            subject=self.subject, year=2005, question_type="SINGLE", question_number="3", content="旧选择"
        )
        res = self._intake([self._row(number="3", question_type="SINGLE", content="新选择")])
        self.assertEqual(res["created_ids"], [])
        self.assertEqual(res["updated_count"], 1)
        original.refresh_from_db()
        self.assertEqual(original.question_type, "SINGLE")
        self.assertEqual(original.content, "新选择")
        multiple = self._intake([self._row(number="4", question_type="MULTIPLE", content="多选")])
        self.assertEqual(len(multiple["created_ids"]), 1)
        stored = ExamQuestion.objects.get(pk=multiple["created_ids"][0])
        self.assertEqual(stored.question_type, "MULTIPLE")
        self.assertEqual(ExamQuestion.objects.filter(subject=self.subject).count(), 2)

    def test_crop_without_raw_dir_does_not_write(self):
        from exams.services.exam_intake_service import ExamWriteError
        with self.assertRaises(ExamWriteError):
            self._intake([self._row(question_box={"ymin": 0, "xmin": 0, "ymax": 100, "xmax": 100})], auto_crop=True)
        self.assertEqual(ExamQuestion.objects.filter(subject=self.subject).count(), 0)

    def test_english_type_is_not_collapsed_to_calculation(self):
        from exams.services.exam_intake_service import canonicalize_question_type
        self.assertEqual(canonicalize_question_type("READING_A"), "READING_A")
        self.assertEqual(canonicalize_question_type("SINGLE"), "SINGLE")
        self.assertEqual(canonicalize_question_type("MULTIPLE"), "MULTIPLE")
        self.assertEqual(canonicalize_question_type("CHOICE"), "CHOICE")


class PoliticsPaperCategoryTestCase(TestCase):
    """考研政治的真题和肖8按试卷类别分开，练习册名不建科目。"""

    def _row(self, number="1", content="题干", **extra):
        row = {
            "year": 2027,
            "question_type": "SINGLE",
            "question_number": number,
            "content": content,
        }
        row.update(extra)
        return row

    def test_same_year_real_and_mock_stay_separate(self):
        from apps.questions.paper_assignment import MOCK_CATEGORY_NAME
        from exams.services.exam_intake_service import intake_exam_questions, set_exam_answers

        politics = Subject.objects.create(name="考研政治", code="politics")
        intake_exam_questions(
            [self._row(content="全国卷")],
            target_year=2027,
            subject=politics,
            paper_category="政治真题",
        )
        intake_exam_questions(
            [self._row(content="肖8第一套")],
            target_year=2027,
            subject=politics,
            paper_category=MOCK_CATEGORY_NAME,
            paper_sequence="第一套",
        )
        second = intake_exam_questions(
            [self._row(content="肖8第二套")],
            target_year=2027,
            subject=politics,
            paper_category=MOCK_CATEGORY_NAME,
            paper_sequence="第二套",
        )
        self.assertEqual(second["created_count"], 1)
        self.assertEqual(ExamQuestion.objects.filter(subject=politics).count(), 3)
        again = intake_exam_questions(
            [self._row(content="肖8第一套修订")],
            target_year=2027,
            subject=politics,
            paper_category=MOCK_CATEGORY_NAME,
            paper_sequence="第一套",
        )
        self.assertEqual(again["updated_count"], 1)
        self.assertEqual(ExamQuestion.objects.filter(subject=politics).count(), 3)

        set_exam_answers(
            subject=politics,
            year=2027,
            paper_category=MOCK_CATEGORY_NAME,
            paper_sequence="第一套",
            question_number="1",
            question_type="SINGLE",
            answer="模拟答案",
        )
        mock = ExamQuestion.objects.get(content="肖8第一套修订")
        real = ExamQuestion.objects.get(content="全国卷")
        self.assertEqual(mock.answer, "模拟答案")
        self.assertEqual(mock.year, 2027)
        self.assertEqual(mock.paper.sequence, "第一套")
        self.assertFalse(real.answer)

    def test_sync_paper_does_not_retire_the_other_category(self):
        from apps.questions.paper_assignment import MOCK_CATEGORY_NAME
        from exams.services.exam_intake_service import intake_exam_questions

        politics = Subject.objects.create(name="考研政治", code="politics")
        intake_exam_questions(
            [self._row(number="1", content="真题1"), self._row(number="2", content="真题2")],
            target_year=2027,
            subject=politics,
            paper_category="政治真题",
        )
        intake_exam_questions(
            [self._row(number="1", content="模拟1"), self._row(number="2", content="模拟2")],
            target_year=2027,
            subject=politics,
            paper_category=MOCK_CATEGORY_NAME,
            paper_sequence="第一套",
        )
        synced = intake_exam_questions(
            [self._row(number="1", content="只留模拟1")],
            target_year=2027,
            subject=politics,
            paper_category=MOCK_CATEGORY_NAME,
            paper_sequence="第一套",
            sync_paper=True,
        )
        self.assertEqual(synced["retired_count"], 1)
        self.assertTrue(ExamQuestion.objects.get(content="真题1").is_active)
        self.assertTrue(ExamQuestion.objects.get(content="真题2").is_active)
        self.assertFalse(ExamQuestion.objects.get(content="模拟2").is_active)

    def test_workbook_name_is_not_created_as_subject(self):
        from exams.services.exam_intake_service import ExamWriteError, intake_exam_questions

        with self.assertRaises(ExamWriteError):
            intake_exam_questions(
                [self._row()],
                target_year=2027,
                subject_name="2027肖秀荣8套模拟卷",
            )
        self.assertFalse(Subject.objects.filter(name__contains="肖秀荣").exists())

    def test_migration_assigns_live_shape(self):
        import importlib

        from django.apps import apps as django_apps

        from apps.questions.paper_assignment import MOCK_CATEGORY_NAME, REAL_CATEGORY_NAME

        migration_module = importlib.import_module("apps.questions.migrations.0007_assign_politics_papers")

        politics = Subject.objects.create(name="考研政治", code="politics")
        math = Subject.objects.create(name="考研数学2", code="math2")
        real_rows = []
        for year in range(2010, 2027):
            for number in range(1, 39):
                real_rows.append(ExamQuestion(
                    subject=politics,
                    year=year,
                    question_type="SINGLE",
                    question_number=str(number),
                    content=f"{year}-{number}",
                ))
        ExamQuestion.objects.bulk_create(real_rows)
        mock_rows = []
        for offset, pk in enumerate(range(4567, 4605)):
            mock_rows.append(ExamQuestion(
                id=pk,
                subject=politics,
                year=2027,
                question_type="SINGLE",
                question_number=str(offset + 1),
                content=f"肖8-{offset + 1}",
                source="肖8 第一套（肖秀荣2027考研政治冲刺8套卷）",
            ))
        ExamQuestion.objects.bulk_create(mock_rows)
        ExamQuestion.objects.create(subject=math, year=2027, question_number="1", content="数学")

        migration_module.forwards(django_apps, None)

        real_active = ExamQuestion.objects.filter(
            paper__category__name=REAL_CATEGORY_NAME,
            paper__category__subject=politics,
            is_active=True,
        ).count()
        mock_active = ExamQuestion.objects.filter(
            paper__category__name=MOCK_CATEGORY_NAME,
            paper__category__subject=politics,
            is_active=True,
        ).count()
        self.assertEqual(real_active, 646)
        self.assertEqual(mock_active, 38)
        kept = ExamQuestion.objects.get(pk=4567)
        self.assertEqual(kept.year, 2027)
        self.assertEqual(kept.paper.sequence, "第一套")
        self.assertEqual(kept.paper.category.subject_id, politics.id)
        sample = ExamQuestion.objects.get(subject=politics, year=2016, question_number="1")
        self.assertEqual(sample.paper.category.name, REAL_CATEGORY_NAME)
        self.assertEqual(sample.paper.sequence, "2016")
        self.assertIsNone(ExamQuestion.objects.get(subject=math).paper_id)
        self.assertFalse(Subject.objects.filter(name=MOCK_CATEGORY_NAME).exists())
        migration_module.forwards(django_apps, None)
        self.assertEqual(
            ExamQuestion.objects.filter(paper__category__name=REAL_CATEGORY_NAME, is_active=True).count(),
            646,
        )

