# -*- coding: utf-8 -*-
"""
番茄钟专注计时与学习日记联动回归测试
验证点：
1. 上报一轮专注自动建档当天日记，时长随番茄钟累计刷新，并按科目汇总
2. 同一轮 (client_id) 重复上报只记一次
3. 请求里的手填时长一律忽略，日记时长只跟番茄钟
4. 考研阶段累计统计：手填优先、番茄钟分科、未分科部分与今日/本周
5. 参数校验与多用户隔离
6. 番茄钟当天完成情况以服务器记录为准，多设备读取一致
7. 个人账户独立拥有与编辑番茄钟科目（默认：英语 / 政治 / 专业课1 / 专业课2），并兼容历史 math/chem
"""
import datetime
import json
from decimal import Decimal

from django.contrib import admin as django_admin
from django.contrib.auth import get_user_model
from django.test import Client, RequestFactory, TestCase
from django.utils import timezone

from apps.study_logs.models import PomodoroSession, PomodoroSubject, StudyDailyLog

User = get_user_model()


class PomodoroStudyTimeTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="pomo_a", password="password_a123")
        self.other = User.objects.create_user(username="pomo_b", password="password_b123")
        self.client = Client()
        self.client.force_login(self.user)
        self.today = timezone.localdate()

    def _record(self, client_id, subject="major1", minutes=25, date=None, client=None):
        date = date or self.today
        ended_at = timezone.make_aware(datetime.datetime.combine(date, datetime.time(20, 0)))
        return (client or self.client).post(
            "/api/v1/pomodoro/sessions/",
            data=json.dumps({
                "client_id": client_id,
                "subject": subject,
                "minutes": minutes,
                "ended_at": ended_at.isoformat(),
                "date": date.isoformat(),
            }),
            content_type="application/json",
        )

    def _save_log(self, **payload):
        payload.setdefault("date", self.today.isoformat())
        payload.setdefault("content", "今天的随笔")
        return self.client.post("/api/v1/daily-logs/save/", data=json.dumps(payload), content_type="application/json")

    def test_record_session_creates_auto_daily_log(self):
        resp = self._record("r1", "major1", 50)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["created"])
        self.assertEqual(data["day_minutes"], 50)

        self._record("r2", "major2", 25)
        log = StudyDailyLog.objects.get(user=self.user, date=self.today)
        self.assertTrue(log.duration_auto)
        self.assertEqual(log.duration_hours, Decimal("1.3"))

        results = self.client.get("/api/v1/daily-logs/").json()["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["pomodoro_minutes"], 75)
        self.assertEqual(results[0]["pomodoro_rounds"], 2)
        self.assertEqual(
            [(s["key"], s["minutes"]) for s in results[0]["pomodoro_by_subject"]],
            [("major1", 50), ("major2", 25)],
        )

    def test_duplicate_client_id_counts_once(self):
        self._record("same-round", "english", 25)
        resp = self._record("same-round", "english", 25)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.json()["created"])
        self.assertEqual(PomodoroSession.objects.filter(user=self.user).count(), 1)
        self.assertEqual(resp.json()["day_minutes"], 25)

    def test_client_duration_hours_ignored(self):
        self._record("r1", "major1", 50)
        self._save_log(duration_hours=8, duration_auto=False)
        log = StudyDailyLog.objects.get(user=self.user, date=self.today)
        self.assertTrue(log.duration_auto)
        self.assertEqual(log.duration_hours, Decimal("0.8"))

        self._save_log(duration_hours=10000)
        log.refresh_from_db()
        self.assertTrue(log.duration_auto)
        self.assertEqual(log.duration_hours, Decimal("0.8"))

    def test_saving_text_keeps_auto_mode(self):
        self._record("r1", "politics", 45)
        resp = self._save_log(content="政治选择题复盘")
        self.assertEqual(resp.status_code, 200)
        log = resp.json()["log"]
        self.assertTrue(log["duration_auto"])
        self.assertEqual(log["duration_hours"], 0.8)
        self.assertEqual(log["content"], "政治选择题复盘")

    def test_new_log_without_hours_starts_in_auto_mode(self):
        resp = self._save_log(content="还没开始番茄钟")
        log = resp.json()["log"]
        self.assertTrue(log["duration_auto"])
        self.assertEqual(log["duration_hours"], 0.0)

    def test_study_time_stats(self):
        week_start = self.today - datetime.timedelta(days=self.today.weekday())
        long_ago = week_start - datetime.timedelta(days=10)
        StudyDailyLog.objects.create(user=self.user, date=long_ago, duration_hours=Decimal("6.0"))
        self._record("r1", "major1", 50)
        self._record("r2", "major2", 25)
        self._record("r3", "major1", 25, date=long_ago)

        stats = self.client.get("/api/v1/daily-logs/stats/").json()
        self.assertEqual(stats["total_minutes"], 360 + 75)
        self.assertEqual(stats["study_days"], 2)
        self.assertEqual(stats["first_date"], long_ago.isoformat())
        self.assertEqual(stats["today_minutes"], 75)
        self.assertEqual(stats["week_minutes"], 75)
        self.assertEqual(stats["pomodoro_minutes"], 100)
        self.assertEqual(stats["pomodoro_rounds"], 3)
        self.assertEqual(stats["unassigned_minutes"], 360 - 25)
        self.assertEqual(
            [(s["key"], s["minutes"]) for s in stats["by_subject"]],
            [("major1", 75), ("major2", 25)],
        )

    def test_pomodoro_day_reads_server_records(self):
        other_device = Client()
        other_device.force_login(self.user)
        self._record("phone-1", "major1", 25, client=other_device)
        self._record("mac-1", "english", 50)

        data = self.client.get("/api/v1/pomodoro/today/", {"date": self.today.isoformat()}).json()
        self.assertEqual(data["date"], self.today.isoformat())
        self.assertEqual(data["rounds"], 2)
        self.assertEqual(data["minutes"], 75)
        self.assertEqual(
            [(s["key"], s["minutes"]) for s in data["by_subject"]],
            [("english", 50), ("major1", 25)],
        )

        yesterday = (self.today - datetime.timedelta(days=1)).isoformat()
        empty = self.client.get("/api/v1/pomodoro/today/", {"date": yesterday}).json()
        self.assertEqual((empty["rounds"], empty["minutes"], empty["by_subject"]), (0, 0, []))

    def test_invalid_payload_rejected(self):
        self.assertEqual(self._record("bad-subject", subject="history").status_code, 400)
        self.assertEqual(self._record("bad-minutes", minutes=0).status_code, 400)
        self.assertEqual(self._record("", minutes=25).status_code, 400)
        self.assertFalse(PomodoroSession.objects.exists())

    def test_requires_login(self):
        resp = self._record("anon", client=Client())
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(Client().get("/api/v1/daily-logs/stats/").status_code, 401)

    def test_list_filters_exact_date(self):
        yesterday = self.today - datetime.timedelta(days=1)
        self._save_log(date=self.today.isoformat(), content="今天")
        self._save_log(date=yesterday.isoformat(), content="昨天")
        resp = self.client.get("/api/v1/daily-logs/", {"date": yesterday.isoformat()})
        self.assertEqual(resp.status_code, 200)
        results = resp.json()["results"]
        self.assertEqual([item["date"] for item in results], [yesterday.isoformat()])
        self.assertEqual(results[0]["content"], "昨天")

    def test_user_isolation(self):
        other_client = Client()
        other_client.force_login(self.other)
        self._record("r1", "major1", 50)
        resp = self._record("r1", "major2", 25, client=other_client)
        self.assertTrue(resp.json()["created"])

        mine = self.client.get("/api/v1/daily-logs/stats/").json()
        theirs = other_client.get("/api/v1/daily-logs/stats/").json()
        self.assertEqual(mine["total_minutes"], 50)
        self.assertEqual(theirs["total_minutes"], 25)
        self.assertEqual([s["key"] for s in theirs["by_subject"]], ["major2"])

    def test_pomodoro_subjects_api_defaults_and_auth(self):
        self.assertEqual(Client().get("/api/v1/pomodoro/subjects/").status_code, 401)
        resp = self.client.get("/api/v1/pomodoro/subjects/")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["success"])
        self.assertTrue(data["is_custom"])
        self.assertEqual(
            [(item["key"], item["short_label"], item["color"]) for item in data["results"]],
            [
                ("english", "英语", "purple"),
                ("politics", "政治", "red"),
                ("major1", "专业课1", "blue"),
                ("major2", "专业课2", "orange"),
            ],
        )

    def test_personal_account_admin_full_crud_and_isolation(self):
        # 模拟普通备考学员账号（is_staff=True, is_superuser=False）
        student = User.objects.create_user(username="pomo_student", password="password_123", is_staff=True)
        student_client = Client()
        student_client.force_login(student)

        rf = RequestFactory()
        subject_admin = django_admin.site._registry[PomodoroSubject]
        req = rf.get("/admin/study_logs/pomodorosubject/")
        req.user = student

        # 打开后台列表自动初始化本人默认四科，且对每一条拥有完整增删改查权限
        qs = list(subject_admin.get_queryset(req))
        self.assertEqual(
            [obj.key for obj in qs],
            ["english", "politics", "major1", "major2"],
        )
        for obj in qs:
            self.assertEqual(obj.user_id, student.id)
            self.assertTrue(subject_admin.has_view_permission(req, obj))
            self.assertTrue(subject_admin.has_change_permission(req, obj))
            self.assertTrue(subject_admin.has_delete_permission(req, obj))

        # 先记录一轮政治历史专注
        self.assertEqual(self._record("stu-pol", "politics", 25, client=student_client).status_code, 200)

        # 改名 major1 -> 数学二、新增第 5 科 cs408、停用 politics（不会覆盖或丢掉其他默认科）
        major1 = PomodoroSubject.objects.get(user=student, key="major1")
        major1.name = "数学二"
        major1.short_label = "数学"
        major1.color = "green"
        major1.save()

        PomodoroSubject.objects.create(
            user=student,
            key="cs408",
            name="408计算机基础综合",
            short_label="408",
            color="indigo",
            order=35,
            is_active=True,
        )

        politics = PomodoroSubject.objects.get(user=student, key="politics")
        politics.is_active = False
        politics.save()

        # student 自己的列表更新；其他用户不受任何影响
        student_resp = student_client.get("/api/v1/pomodoro/subjects/").json()
        self.assertEqual(
            [item["key"] for item in student_resp["results"]],
            ["english", "major1", "cs408", "major2"],
        )
        m1_item = next(item for item in student_resp["results"] if item["key"] == "major1")
        self.assertEqual((m1_item["name"], m1_item["short_label"], m1_item["color"]), ("数学二", "数学", "green"))

        other_resp = self.client.get("/api/v1/pomodoro/subjects/").json()
        self.assertEqual(
            [item["key"] for item in other_resp["results"]],
            ["english", "politics", "major1", "major2"],
        )

        # 新科目可上报，已停用科目拒绝新上报
        self.assertEqual(self._record("stu-408", "cs408", 50, client=student_client).status_code, 200)
        self.assertEqual(self._record("stu-pol-blocked", "politics", 25, client=student_client).status_code, 400)

        # 历史统计仍保留已停用的 politics 名称与配色
        stats = student_client.get("/api/v1/daily-logs/stats/").json()
        by_key = {item["key"]: item for item in stats["by_subject"]}
        self.assertEqual(by_key["politics"]["label"], "政治")
        self.assertEqual(by_key["politics"]["color"], "red")
        self.assertEqual(by_key["politics"]["minutes"], 25)
        self.assertEqual(by_key["cs408"]["label"], "408计算机基础综合")
        self.assertEqual(by_key["cs408"]["color"], "indigo")

        logs = student_client.get("/api/v1/daily-logs/").json()["results"]
        log_by_key = {item["key"]: item for item in logs[0]["pomodoro_by_subject"]}
        self.assertEqual(log_by_key["politics"]["label"], "政治")
        self.assertEqual(log_by_key["cs408"]["minutes"], 50)

        # 删除 major2 后，通过补齐默认四科 action 可幂等恢复
        PomodoroSubject.objects.filter(user=student, key="major2").delete()
        messages = []
        subject_admin.message_user = lambda r, msg, *args, **kwargs: messages.append(msg)
        subject_admin.restore_default_subjects(req, PomodoroSubject.objects.none())
        self.assertTrue(PomodoroSubject.objects.filter(user=student, key="major2").exists())
        count_after_first = PomodoroSubject.objects.filter(user=student).count()
        subject_admin.restore_default_subjects(req, PomodoroSubject.objects.none())
        self.assertEqual(PomodoroSubject.objects.filter(user=student).count(), count_after_first)

    def test_legacy_math_and_chem_sessions_keep_display_labels(self):
        ended_at = timezone.make_aware(datetime.datetime.combine(self.today, datetime.time(21, 0)))
        StudyDailyLog.objects.create(user=self.user, date=self.today, duration_auto=True, duration_hours=Decimal("0"))
        PomodoroSession.objects.create(
            user=self.user,
            date=self.today,
            subject="math",
            minutes=50,
            ended_at=ended_at,
            client_id="legacy-math",
        )
        PomodoroSession.objects.create(
            user=self.user,
            date=self.today,
            subject="chem",
            minutes=25,
            ended_at=ended_at,
            client_id="legacy-chem",
        )
        stats = self.client.get("/api/v1/daily-logs/stats/").json()
        by_key = {item["key"]: item for item in stats["by_subject"]}
        self.assertEqual((by_key["math"]["label"], by_key["math"]["color"]), ("数学", "blue"))
        self.assertEqual((by_key["chem"]["label"], by_key["chem"]["color"]), ("化工原理", "orange"))

        logs = self.client.get("/api/v1/daily-logs/").json()["results"]
        log_by_key = {item["key"]: item for item in logs[0]["pomodoro_by_subject"]}
        self.assertEqual((log_by_key["math"]["label"], log_by_key["math"]["minutes"]), ("数学", 50))
        self.assertEqual((log_by_key["chem"]["label"], log_by_key["chem"]["minutes"]), ("化工原理", 25))

    def test_pomodoro_subject_auto_key_and_short_label(self):
        first = PomodoroSubject.objects.create(user=self.user, name="物理化学强化")
        second = PomodoroSubject.objects.create(user=self.user, name="线性代数专题")
        self.assertTrue(first.key.startswith("subj-"))
        self.assertEqual(first.short_label, "物理化学")
        self.assertNotEqual(first.key, second.key)
        self.assertEqual(second.short_label, "线性代数")

        dup_a = PomodoroSubject.objects.create(user=self.user, name="英语阅读")
        dup_b = PomodoroSubject.objects.create(user=self.user, name="英语阅读")
        self.assertNotEqual(dup_a.key, dup_b.key)
