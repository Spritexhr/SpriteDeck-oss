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
"""
import datetime
import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.utils import timezone

from apps.study_logs.models import PomodoroSession, StudyDailyLog

User = get_user_model()


class PomodoroStudyTimeTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="pomo_a", password="password_a123")
        self.other = User.objects.create_user(username="pomo_b", password="password_b123")
        self.client = Client()
        self.client.force_login(self.user)
        self.today = timezone.localdate()

    def _record(self, client_id, subject="math", minutes=25, date=None, client=None):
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
        resp = self._record("r1", "math", 50)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["created"])
        self.assertEqual(data["day_minutes"], 50)

        self._record("r2", "chem", 25)
        log = StudyDailyLog.objects.get(user=self.user, date=self.today)
        self.assertTrue(log.duration_auto)
        self.assertEqual(log.duration_hours, Decimal("1.3"))

        results = self.client.get("/api/v1/daily-logs/").json()["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["pomodoro_minutes"], 75)
        self.assertEqual(results[0]["pomodoro_rounds"], 2)
        self.assertEqual(
            [(s["key"], s["minutes"]) for s in results[0]["pomodoro_by_subject"]],
            [("math", 50), ("chem", 25)],
        )

    def test_duplicate_client_id_counts_once(self):
        self._record("same-round", "english", 25)
        resp = self._record("same-round", "english", 25)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.json()["created"])
        self.assertEqual(PomodoroSession.objects.filter(user=self.user).count(), 1)
        self.assertEqual(resp.json()["day_minutes"], 25)

    def test_client_duration_hours_ignored(self):
        self._record("r1", "math", 50)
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
        self._record("r1", "math", 50)
        self._record("r2", "chem", 25)
        self._record("r3", "math", 25, date=long_ago)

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
            [("math", 75), ("chem", 25)],
        )

    def test_pomodoro_day_reads_server_records(self):
        other_device = Client()
        other_device.force_login(self.user)
        self._record("phone-1", "math", 25, client=other_device)
        self._record("mac-1", "english", 50)

        data = self.client.get("/api/v1/pomodoro/today/", {"date": self.today.isoformat()}).json()
        self.assertEqual(data["date"], self.today.isoformat())
        self.assertEqual(data["rounds"], 2)
        self.assertEqual(data["minutes"], 75)
        self.assertEqual(
            [(s["key"], s["minutes"]) for s in data["by_subject"]],
            [("math", 25), ("english", 50)],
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
        self._record("r1", "math", 50)
        resp = self._record("r1", "chem", 25, client=other_client)
        self.assertTrue(resp.json()["created"])

        mine = self.client.get("/api/v1/daily-logs/stats/").json()
        theirs = other_client.get("/api/v1/daily-logs/stats/").json()
        self.assertEqual(mine["total_minutes"], 50)
        self.assertEqual(theirs["total_minutes"], 25)
        self.assertEqual([s["key"] for s in theirs["by_subject"]], ["chem"])
