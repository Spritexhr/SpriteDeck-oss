# -*- coding: utf-8 -*-
"""
当日学习内容汇报日记模型 (StudyDailyLog)
"""
import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.text import slugify
from apps.curriculum.models import Subject

DEFAULT_POMODORO_SUBJECTS = (
    {"key": "english", "name": "英语", "short_label": "英语", "color": "purple", "order": 10},
    {"key": "politics", "name": "政治", "short_label": "政治", "color": "red", "order": 20},
    {"key": "major1", "name": "专业课1", "short_label": "专业课1", "color": "blue", "order": 30},
    {"key": "major2", "name": "专业课2", "short_label": "专业课2", "color": "orange", "order": 40},
)

LEGACY_POMODORO_SUBJECTS = (
    {"key": "math", "name": "数学", "short_label": "数学", "color": "blue", "order": 910},
    {"key": "chem", "name": "化工原理", "short_label": "化工", "color": "orange", "order": 920},
)


class StudyDailyLog(models.Model):
    """当日学习内容汇报日记模型"""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="daily_logs",
        verbose_name="所属用户",
        db_index=True,
        help_text="学习日记归属用户",
    )
    EFFICIENCY_CHOICES = [
        (1, "★☆☆☆☆ (低效 / 状态欠佳)"),
        (2, "★★☆☆☆ (中等偏下 / 偶有走神)"),
        (3, "★★★☆☆ (正常推进 / 稳定按计划)"),
        (4, "★★★★☆ (高效专注 / 渐入佳境)"),
        (5, "★★★★★ (极佳心流 / 攻坚突破)"),
    ]

    MOOD_CHOICES = [
        ("EXCELLENT", "🔥 状态极佳 / 充满干劲"),
        ("FOCUSED", "⚡ 高效专注 / 心流沉浸"),
        ("STEADY", "⛅ 状态平稳 / 按部就班"),
        ("STRUGGLING", "🌧️ 偶有卡顿 / 遇到瓶颈"),
        ("TIRED", "🔋 精力透支 / 需及时调整"),
    ]

    date = models.DateField("学习日期", default=timezone.now, help_text="记录所属日期")
    title = models.CharField("今日主题 / 标语", max_length=150, blank=True, default="学习日常记", help_text="如: 强化阶段 - 传热综合大题突破（留空则自动根据内容生成）")
    duration_hours = models.DecimalField("有效学习时长 (小时)", max_digits=4, decimal_places=1, default=6.0, help_text="今日总专注投入时长")
    duration_auto = models.BooleanField(
        "时长由番茄钟自动统计",
        default=False,
        help_text="开启时有效学习时长随当天番茄钟专注累计自动刷新；手动填写时长后自动关闭",
    )
    efficiency_score = models.PositiveSmallIntegerField("专注度与吸收效率", choices=EFFICIENCY_CHOICES, default=4)
    mood = models.CharField("今日状态与心态", max_length=20, choices=MOOD_CHOICES, default="FOCUSED")

    content = models.TextField(
        "日常记录文字",
        blank=True,
        null=True,
        help_text="每日学习随笔与文字记录（一框式纯粹记录）",
    )

    subjects = models.ManyToManyField(
        Subject,
        related_name="daily_logs",
        blank=True,
        verbose_name="今日攻坚科目",
        help_text="勾选今日重点复习推进的学科",
        db_table="exams_studydailylog_subjects",
    )

    completed_tasks = models.TextField(
        "各科进度与完成清单 (Markdown)",
        blank=True,
        null=True,
        help_text="分科目详细记录今日完成任务，支持 Markdown 复选框 `- [x] ...`",
    )
    blockers_and_questions = models.TextField(
        "今日卡点与未决疑问 (Markdown / LaTeX)",
        blank=True,
        null=True,
        help_text="记录做题/理解中卡住的疑难点，便于后续跟踪攻坚",
    )
    tomorrow_plan = models.TextField(
        "明日核心攻坚计划 (Markdown)",
        blank=True,
        null=True,
        help_text="明确明日的核心任务与破局目标",
    )
    summary_notes = models.TextField(
        "今日心得与复盘总结",
        blank=True,
        null=True,
        help_text="每日反思、心态调整与学习方法优化",
    )

    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    def get_effective_content(self):
        """获取有效正文内容，优先返回 content，向下兼容旧数据字段"""
        if self.content:
            return self.content
        parts = []
        if self.completed_tasks:
            parts.append(self.completed_tasks)
        if self.summary_notes:
            parts.append(self.summary_notes)
        if self.blockers_and_questions:
            parts.append(f"【卡点与疑问】\n{self.blockers_and_questions}")
        if self.tomorrow_plan:
            parts.append(f"【明日计划】\n{self.tomorrow_plan}")
        return "\n\n".join(parts)

    def save(self, *args, **kwargs):
        if not self.title or not self.title.strip() or self.title == "今日专注攻坚日记":
            eff = self.get_effective_content()
            if eff and eff.strip():
                first_line = eff.strip().splitlines()[0][:40].strip()
                # 去除可能的 markdown 标记如 - [x] 或 #
                first_line = first_line.lstrip("#- *[x] ").strip()
                self.title = first_line or f"{self.date} 学习日常记"
            else:
                self.title = f"{self.date} 学习日常记"
        # 兼容性同步：如果 content 有值且 completed_tasks 为空，保持同步
        if self.content and not self.completed_tasks:
            self.completed_tasks = self.content
        super().save(*args, **kwargs)

    class Meta:
        db_table = "exams_studydailylog"
        verbose_name = "当日学习汇报"
        verbose_name_plural = "学习日记"
        ordering = ["-date", "-created_at"]
        unique_together = [("user", "date")]

    def __str__(self):
        u_name = f"[{self.user.username}] " if self.user else ""
        return f"{u_name}[{self.date}] {self.title} ({self.duration_hours}h)"


class PomodoroSubject(models.Model):
    """番茄钟科目配置模型：每个账户独立拥有并自主维护（英语 / 政治 / 专业课1 / 专业课2 默认预置）"""

    COLOR_CHOICES = [
        ("blue", "蓝色 (Apple Blue)"),
        ("orange", "橙色 (Apple Orange)"),
        ("purple", "紫色 (Apple Purple)"),
        ("red", "红色 (Apple Red)"),
        ("green", "绿色 (Apple Green)"),
        ("teal", "青色 (Teal)"),
        ("indigo", "靛蓝 (Indigo)"),
        ("pink", "粉色 (Pink)"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="pomodoro_subjects",
        verbose_name="所属用户",
        db_index=True,
        help_text="番茄钟科目归属用户（每个账户独立配置、互不影响）",
    )
    key = models.SlugField(
        "科目标识 (Key)",
        max_length=40,
        blank=True,
        help_text="唯一英文/数字/连字符标识（如 math、chem、cs408），留空将自动生成；已有历史专注记录的科目建议保留原 Key",
    )
    name = models.CharField(
        "完整名称",
        max_length=50,
        help_text="用于学习日记与阶段统计展示，如：数学、化工原理、408计算机基础综合",
    )
    short_label = models.CharField(
        "番茄钟短标签",
        max_length=12,
        blank=True,
        help_text="显示在侧边栏番茄钟按钮上的简短名称（建议 2~4 字；留空自动取完整名称前 4 字）",
    )
    linked_subject = models.ForeignKey(
        Subject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pomodoro_subjects",
        verbose_name="关联题库科目",
        help_text="可选：关联课程体系中的科目",
    )
    color = models.CharField(
        "统计配色",
        max_length=20,
        choices=COLOR_CHOICES,
        default="blue",
        help_text="用于学习日记阶段累计色条与标签配色",
    )
    order = models.PositiveIntegerField(
        "排序权重",
        default=10,
        help_text="数字越小越靠前",
    )
    is_active = models.BooleanField(
        "是否启用",
        default=True,
        help_text="关闭后将从番茄钟选择器中隐藏，但历史专注统计仍保留该科目名称",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "exams_pomodoro_subject"
        verbose_name = "番茄钟科目配置"
        verbose_name_plural = "番茄钟科目配置"
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "key"],
                name="uniq_pomodoro_subject_user_key",
            ),
        ]

    def _scope_queryset(self):
        if not self.user_id:
            return PomodoroSubject.objects.none()
        qs = PomodoroSubject.objects.filter(user_id=self.user_id)
        if self.pk:
            qs = qs.exclude(pk=self.pk)
        return qs

    def _generate_unique_key(self):
        candidate = ""
        if self.linked_subject_id and getattr(self.linked_subject, "code", None):
            candidate = slugify(self.linked_subject.code)
        if not candidate and self.name:
            candidate = slugify(self.name)
        if not candidate:
            candidate = f"subj-{uuid.uuid4().hex[:8]}"

        base = candidate.lower()[:36].strip("-") or f"subj-{uuid.uuid4().hex[:8]}"
        scope_qs = self._scope_queryset()
        if not scope_qs.filter(key=base).exists():
            return base

        suffix = 2
        while True:
            tail = f"-{suffix}"
            attempt = f"{base[:40 - len(tail)].rstrip('-')}{tail}"
            if not scope_qs.filter(key=attempt).exists():
                return attempt
            suffix += 1

    def clean(self):
        self.name = (self.name or "").strip()
        self.short_label = (self.short_label or "").strip()
        if self.key:
            self.key = self.key.strip().lower()
            if self._scope_queryset().filter(key=self.key).exists():
                raise ValidationError({"key": "当前账号下已存在相同科目标识 (Key)，请换一个标识。"})

    def save(self, *args, **kwargs):
        self.name = (self.name or "").strip()
        if not (self.short_label or "").strip():
            self.short_label = self.name[:4]
        else:
            self.short_label = self.short_label.strip()
        if not (self.key or "").strip():
            self.key = self._generate_unique_key()
        else:
            self.key = self.key.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        owner = self.user.username if self.user_id else "未分配"
        return f"[{owner}] {self.name} ({self.key})"


class PomodoroSession(models.Model):
    """番茄钟专注记录：每完成一轮专注写入一条，按日期与科目汇总进学习日记"""

    SUBJECT_CHOICES = [(item["key"], item["name"]) for item in (*DEFAULT_POMODORO_SUBJECTS, *LEGACY_POMODORO_SUBJECTS)]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="pomodoro_sessions",
        verbose_name="所属用户",
    )
    date = models.DateField("归属日期", help_text="该轮专注结束时的本地日期，0:00 前完成的轮次记在当天")
    subject = models.CharField("专注科目", max_length=40, db_index=True, help_text="对应番茄钟科目配置的 Key")
    minutes = models.PositiveSmallIntegerField("专注分钟数")
    ended_at = models.DateTimeField("结束时间")
    client_id = models.CharField(
        "轮次标识",
        max_length=64,
        help_text="前端为每轮专注生成的唯一标识，重复上报同一轮只记一次",
    )
    created_at = models.DateTimeField("上报时间", auto_now_add=True)

    class Meta:
        db_table = "exams_pomodoro_session"
        verbose_name = "番茄钟专注记录"
        verbose_name_plural = "番茄钟专注记录"
        ordering = ["-ended_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "client_id"], name="uniq_pomodoro_user_client_id"),
        ]
        indexes = [
            models.Index(fields=["user", "date"], name="pomodoro_user_date_idx"),
        ]

    def __str__(self):
        from .services import resolve_subject_label

        label = resolve_subject_label(self.subject, user=self.user_id)
        return f"[{self.date}] {label} {self.minutes} 分钟"


class ExamCountdownConfig(models.Model):
    """
    考研目标与倒计时配置模型 (ExamCountdownConfig)
    支持动态配置考研初试起止日期、首周起始基准日、阶段目标及每日激励语
    """
    import datetime

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="countdown_configs",
        verbose_name="所属用户",
        db_index=True,
        help_text="关联的个性化用户，留空代表系统全局默认配置",
    )

    title = models.CharField(
        "考试目标名称",
        max_length=120,
        default="2027年全国硕士研究生招生考试 (2026初试)",
        help_text="如: 2027全国硕士研究生统一招生考试",
    )
    exam_date_start = models.DateField(
        "初试首日日期",
        default=datetime.date(2026, 12, 19),
        help_text="考研初试第一天（如 2026-12-19 周六）",
    )
    exam_date_end = models.DateField(
        "初试结束日期",
        default=datetime.date(2026, 12, 20),
        help_text="考研初试第二天（如 2026-12-20 周日）",
    )
    first_week_start = models.DateField(
        "第一周起始日期 (周一)",
        default=datetime.date(2026, 9, 14),
        help_text="第一周的第一天（如 2026-09-14 周一）",
    )
    target_score = models.CharField(
        "目标分数/期望",
        max_length=50,
        default="380+ 稳过初试",
        blank=True,
        help_text="期望目标总分或考研志愿院校",
    )
    slogan = models.CharField(
        "备考座右铭 / 每日激励",
        max_length=255,
        default="行百里者半九十，保持节奏与心流，一战成硕！",
        blank=True,
        help_text="展示在仪表盘顶部的激励语",
    )
    is_active = models.BooleanField(
        "是否当前启用",
        default=True,
        help_text="系统将优先展示当前启用的考试倒计时配置",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "exams_countdown_config"
        verbose_name = "考研倒计时配置"
        verbose_name_plural = "考研倒计时配置"
        ordering = ["-is_active", "-created_at"]

    def __str__(self):
        return f"{self.title} ({self.exam_date_start} ~ {self.exam_date_end})"

    @classmethod
    def get_active_config(cls, user=None):
        """获取当前激活的考研配置，优先获取用户个人专属目标，若无则回退全局默认配置"""
        config = None
        if user and getattr(user, 'is_authenticated', False):
            config = cls.objects.filter(user=user, is_active=True).first()
        if not config:
            config = cls.objects.filter(user__isnull=True, is_active=True).first()
        if not config:
            config = cls.objects.filter(is_active=True).first()
        if not config:
            config = cls.objects.first()
        if not config:
            import datetime
            config = cls.objects.create(
                title="2027年全国硕士研究生招生考试 (2026初试)",
                exam_date_start=datetime.date(2026, 12, 19),
                exam_date_end=datetime.date(2026, 12, 20),
                first_week_start=datetime.date(2026, 9, 14),
                target_score="380+ 稳过初试",
                slogan="行百里者半九十，保持节奏与心流，一战成硕！",
                is_active=True,
            )
        return config

    def calculate_countdown(self, current_date=None):
        """
        计算倒计时与周数进度核心指标
        :param current_date: 指定日期，默认为当前当地日期
        :return: 包含剩余天数、当前所属周数、全周期 14 周路线图等的详细字典
        """
        from datetime import timedelta
        if current_date is None:
            current_date = timezone.localdate()

        # 1. 距离考试首日剩余天数
        days_remaining = (self.exam_date_start - current_date).days

        # 2. 计算从第一周起始日到考试结束日所跨越的总周数
        total_days_span = (self.exam_date_end - self.first_week_start).days + 1
        total_weeks = (total_days_span + 6) // 7  # 向上取整得到总周数（如 14 周）

        # 3. 计算从第一周首日起算的天数差
        delta_from_start = (current_date - self.first_week_start).days

        # 星期几名称 (ISO: 1 是周一, 7 是周日)
        weekday_num = current_date.isoweekday()
        weekday_map = {1: "周一", 2: "周二", 3: "周三", 4: "周四", 5: "周五", 6: "周六", 7: "周日"}
        weekday_name = weekday_map.get(weekday_num, "")

        if current_date < self.first_week_start:
            # 冲刺蓄力期（尚未到达 9.14 第一周首日）
            status = "upcoming"
            days_until_first = (self.first_week_start - current_date).days
            current_week = 0
            status_display = f"蓄势冲刺期 · 距第 1 周开启还有 {days_until_first} 天 (9月14日正式启动)"
            current_week_range = f"{self.first_week_start.strftime('%m.%d')} - {(self.first_week_start + timedelta(days=6)).strftime('%m.%d')}"
            progress_pct = 0.0
        elif current_date <= self.exam_date_end:
            # 冲刺周期进行中（9.14 ~ 12.20）
            days_until_first = 0
            current_week = (delta_from_start // 7) + 1
            if current_date >= self.exam_date_start:
                status = "exam_day"
                status_display = "🔥 考研进行中！沉着迎战，笔耕不辍，必拔头筹！"
                progress_pct = 100.0
            else:
                status = "in_progress"
                status_display = f"第 {current_week} 周冲刺攻坚中 (共 {total_weeks} 周)"
                total_countdown_days = (self.exam_date_start - self.first_week_start).days
                progress_pct = round(min(100.0, max(0.0, (delta_from_start / total_countdown_days) * 100)), 1)

            # 计算当前周的周一和周日日期
            this_week_monday = self.first_week_start + timedelta(days=(current_week - 1) * 7)
            this_week_sunday = this_week_monday + timedelta(days=6)
            current_week_range = f"{this_week_monday.strftime('%m.%d')} - {this_week_sunday.strftime('%m.%d')}"
        else:
            # 考试已结束
            status = "completed"
            days_until_first = 0
            current_week = total_weeks
            status_display = "🎉 2026 考研初试已圆满完成！静候佳音，前程万里！"
            current_week_range = f"{self.exam_date_start.strftime('%m.%d')} - {self.exam_date_end.strftime('%m.%d')}"
            progress_pct = 100.0

        # 4. 生成 14 周完整考研备考周历路线图 (Roadmap)
        weeks_roadmap = []
        for w in range(1, total_weeks + 1):
            w_start = self.first_week_start + timedelta(days=(w - 1) * 7)
            w_end = w_start + timedelta(days=6)
            is_current = (w == current_week and status == "in_progress")
            is_past = (current_date > w_end)

            if w == 1:
                label = "第 1 周 · 启航攻坚"
            elif w == total_weeks:
                label = f"第 {w} 周 · 决胜考研周 ({self.exam_date_start.strftime('%m.%d')}-{self.exam_date_end.strftime('%m.%d')})"
            elif w in [2, 3, 4, 5]:
                label = f"第 {w} 周 · 强化深耕"
            elif w in [6, 7, 8, 9, 10]:
                label = f"第 {w} 周 · 真题突破与查漏"
            else:
                label = f"第 {w} 周 · 终极模考与冲刺"

            weeks_roadmap.append({
                "week": w,
                "start_date": w_start.strftime("%Y-%m-%d"),
                "end_date": w_end.strftime("%Y-%m-%d"),
                "range_display": f"{w_start.strftime('%m.%d')} - {w_end.strftime('%m.%d')}",
                "label": label,
                "is_current": is_current,
                "is_past": is_past,
            })

        return {
            "id": self.id,
            "title": self.title,
            "exam_date_start": self.exam_date_start.strftime("%Y-%m-%d"),
            "exam_date_end": self.exam_date_end.strftime("%Y-%m-%d"),
            "first_week_start": self.first_week_start.strftime("%Y-%m-%d"),
            "target_score": self.target_score,
            "slogan": self.slogan,
            "current_date": current_date.strftime("%Y-%m-%d"),
            "days_remaining": max(0, days_remaining),
            "days_until_first_week": days_until_first,
            "total_weeks": total_weeks,
            "current_week": current_week,
            "current_week_day": weekday_num,
            "current_week_day_name": weekday_name,
            "status": status,
            "status_display": status_display,
            "current_week_range": current_week_range,
            "progress_percentage": progress_pct,
            "weeks_roadmap": weeks_roadmap,
        }

