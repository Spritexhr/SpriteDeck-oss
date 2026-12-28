# -*- coding: utf-8 -*-
"""
错题本与智能复盘记录模型 (MistakeRecord)
"""
from datetime import timedelta
from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.curriculum.models import Subject, KnowledgePoint
from apps.questions.models import ExamQuestion


class MistakeSource(models.Model):
    """错题来源/错题本模型 (每个账户私有，无公共错题本)"""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=False,
        blank=False,
        related_name="mistake_sources",
        verbose_name="所属用户",
        db_index=True,
        help_text="错题本所属的私有独立用户 (错题本为每个账户私有，无公共错题本)",
    )
    name = models.CharField(
        "来源名称",
        max_length=100,
        db_index=True,
        help_text="如: 考研数学660、化工原理真题、李林880、张宇1000题、自命题真题等",
    )
    code = models.CharField(
        "代码/英文缩写",
        max_length=50,
        blank=True,
        default="",
        help_text="可选英文代码标识",
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="mistake_sources",
        verbose_name="关联科目",
        help_text="可选关联科目 (如: 考研数学2、化工原理)",
    )
    icon = models.CharField(
        "图标/Emoji",
        max_length=50,
        default="📖",
        help_text="如 📖, 🧪, 📐, 📝, 💡",
    )
    badge_color = models.CharField(
        "标签颜色",
        max_length=30,
        default="#f59e0b",
        help_text="十六进制色值或主题颜色",
    )
    description = models.TextField(
        "来源简介/复习规划",
        blank=True,
        default="",
    )
    order = models.PositiveIntegerField("排序权重", default=0)
    is_active = models.BooleanField("是否启用", default=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "exams_mistakesource"
        verbose_name = "错题来源"
        verbose_name_plural = "错题来源/错题本"
        ordering = ["order", "id"]
        unique_together = [("user", "name")]

    def delete(self, *args, **kwargs):
        """删除前硬防护：只要错题本内含有错题，严禁删除，除非移除所有错题"""
        count = self.mistakes.count()
        if count > 0:
            raise models.ProtectedError(
                f"无法删除错题本【{self.name}】：该题本下当前仍含有 {count} 道错题！必须先转移或清空所有错题后方可删除。",
                self.mistakes.all(),
            )
        return super().delete(*args, **kwargs)

    def __str__(self):
        icon_str = f"{self.icon} " if self.icon else ""
        username = self.user.username if self.user else "未知用户"
        return f"[{username}] {icon_str}{self.name}"


class MistakeRecord(models.Model):
    """错题本与智能复盘记录模型"""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="mistakes",
        verbose_name="所属用户",
        db_index=True,
        help_text="错题记录归属的独立用户",
    )
    REASON_CHOICES = [
        ("CONCEPT", "概念定理模糊 / 适用条件遗漏"),
        ("CALCULATION", "计算失误 / 抄错符号数字"),
        ("TRAP", "掉入命题陷阱 / 思维定势受误导"),
        ("METHOD", "解题技巧未掌握 / 缺乏切入突破口"),
        ("READING", "审题疏忽 / 漏看关键限制条件"),
        ("TIME", "考场时间不足 / 答题节奏混乱"),
        ("OTHER", "其他原因"),
    ]

    MASTERY_CHOICES = [
        (0, "🔴 0星 - 完全未掌握 (需重做)"),
        (1, "🟡 1星 - 懂了但思路易反复"),
        (2, "🔵 2星 - 基本掌握能独立做对"),
        (3, "🟢 3星 - 彻底攻克/熟练掌握"),
    ]

    SOURCE_CATEGORY_CHOICES = [
        ("化工原理真题", "🧪 化工原理真题"),
        ("考研数学660", "📖 考研数学660"),
    ]

    question = models.ForeignKey(
        ExamQuestion,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="mistakes",
        verbose_name="关联真题/题库题目",
        help_text="若为题库中的题目直接关联；若为随手拍/外来题目可留空并在下方自定义输入",
    )
    cartridge_question = models.ForeignKey(
        "cartridges.CartridgeReleaseQuestion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="mistakes",
        verbose_name="关联卡带快照题目",
        help_text="错题来自已插卡带时记录其快照外键；拔卡或卸载卡带后仍可通过 question_snapshot 完整读取",
    )
    question_snapshot = models.JSONField(
        "卡带原题保底快照",
        default=dict,
        blank=True,
        help_text="保存卡带原题题干、选项、小问、参考答案、解析、图片路径与来源卡带信息，拔卡永久保底不断链",
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="mistakes",
        verbose_name="所属科目/大类",
        help_text="如: 考研数学660、考研数学2、化工原理",
    )
    source = models.ForeignKey(
        MistakeSource,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="mistakes",
        verbose_name="错题来源 (独立键)",
        help_text="错题所属来源/错题本。调用方没传来源时留空，不自动挂默认错题本。",
    )
    source_category = models.CharField(
        "错题来源分类 (兼容标识)",
        max_length=100,
        blank=True,
        default="考研数学660",
        db_index=True,
        help_text="错题来源独立分类标识，自动与独立来源键同步",
    )

    custom_content = models.TextField(
        "自定义错题题干 (支持 Markdown / LaTeX)",
        blank=True,
        null=True,
        help_text="当未关联已有真题时，在此输入题干文本",
    )
    custom_image = models.ImageField(
        "错题截图/拍照上传",
        upload_to="mistakes/images/%Y/%m/",
        blank=True,
        null=True,
        help_text="手机拍照/截图快速录入",
    )
    custom_answer = models.TextField(
        "正确答案与解析 (支持 Markdown / LaTeX)",
        blank=True,
        null=True,
    )

    knowledge_points = models.ManyToManyField(
        KnowledgePoint,
        related_name="mistakes",
        blank=True,
        verbose_name="归类考点",
        help_text="系统/AI自动提取归类或手动关联的考点",
        db_table="exams_mistakerecord_knowledge_points",
    )

    error_reason_type = models.CharField(
        "错误根因分类", max_length=20, choices=REASON_CHOICES, default="CONCEPT"
    )
    my_mistake_detail = models.TextField(
        "我的错误思路复盘",
        blank=True,
        null=True,
        help_text="当时自己是怎么做错的？错在哪个环节？",
    )
    takeaway_notes = models.TextField(
        "复盘心得与避坑要诀",
        blank=True,
        null=True,
        help_text="下次遇到同类考法时的第一思考反应是什么？",
    )

    mastery_level = models.PositiveSmallIntegerField("掌握程度", choices=MASTERY_CHOICES, default=0)
    error_count = models.PositiveIntegerField("累计做错次数", default=1)
    review_count = models.PositiveIntegerField("累计复习次数", default=0)
    last_reviewed_at = models.DateTimeField("最近复习时间", blank=True, null=True)
    next_review_at = models.DateTimeField(
        "推荐复查时间 (周末复盘)",
        blank=True,
        null=True,
        help_text="推荐周末集中复盘时间节点",
    )
    week_number = models.PositiveSmallIntegerField(
        "所属备考周次",
        default=1,
        db_index=True,
        help_text="0代表第1周前(预备周)产生，1代表第1周产生，依此类推",
    )

    is_starred = models.BooleanField("重点关注 (标星)", default=False, help_text="标记为必须反复重刷的经典错题")
    is_resolved = models.BooleanField("已彻底攻克 (归档)", default=False, help_text="已完全吃透，可从日常刷题列表中剔除")

    created_at = models.DateTimeField("录入时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "exams_mistakerecord"
        verbose_name = "错题记录"
        verbose_name_plural = "错题本"
        ordering = ["is_resolved", "-is_starred", "next_review_at", "-created_at"]

    @staticmethod
    def calculate_week_number(dt, user=None):
        """根据备考日历第一周起点推算周次 (优先使用当前激活的 ExamCountdownConfig)"""
        import datetime
        from apps.study_logs.models import ExamCountdownConfig
        try:
            config = ExamCountdownConfig.get_active_config(user=user)
            first_week_start = config.first_week_start if config else datetime.date(2026, 9, 14)
        except Exception:
            first_week_start = datetime.date(2026, 9, 14)

        c_date = dt.date() if hasattr(dt, "date") else dt
        if not c_date or c_date < first_week_start:
            return 0
        delta = (c_date - first_week_start).days
        return (delta // 7) + 1

    @property
    def week_label(self):
        """周次显示标签"""
        if self.week_number == 0:
            return "第1周前错题"
        return f"第{self.week_number}周错题"

    def save(self, *args, **kwargs):
        """保存时自动对齐所属备考周次并同步错题来源独立键"""
        if self.created_at:
            self.week_number = self.calculate_week_number(self.created_at, user=self.user)
        elif not self.pk:
            self.week_number = self.calculate_week_number(timezone.now(), user=self.user)

        # 自动同步独立来源键 (source) 与分类名称标识 (source_category)
        if self.source:
            self.source_category = self.source.name
        elif self.source_category:
            # 错题本为每个账户私有：严格按当前用户查找或创建专属私有错题本
            target_user = self.user
            if not target_user:
                from apps.common.services.single_user_service import get_owner_user
                target_user = get_owner_user()
                self.user = target_user

            source_obj = None
            if target_user:
                source_obj = MistakeSource.objects.filter(user=target_user, name=self.source_category).first()
            if not source_obj and target_user and self.source_category:
                # 自动为该用户创建专属私有错题本
                is_chem = "化工" in self.source_category or "化原" in self.source_category
                is_politics = "政治" in self.source_category or "肖" in self.source_category
                icon = "📕" if is_politics else ("🧪" if is_chem else "📖")
                badge_color = "#ef4444" if is_politics else ("#0d9488" if is_chem else "#f59e0b")
                source_obj, _ = MistakeSource.objects.get_or_create(
                    user=target_user,
                    name=self.source_category,
                    defaults={
                        "subject": self.subject,
                        "icon": icon,
                        "badge_color": badge_color,
                    },
                )
            if source_obj:
                self.source = source_obj

        # 没传来源时 source 与 source_category 都留空，不在这里补一本默认错题本。

        # 若指定了 update_fields，且更新了 source 或 source_category，则同步包含
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            update_fields = set(update_fields)
            update_fields.add("week_number")
            if "source" in update_fields:
                update_fields.add("source_category")
            if "source_category" in update_fields:
                update_fields.add("source")
            kwargs["update_fields"] = list(update_fields)

        super().save(*args, **kwargs)

    def __str__(self):
        title = ""
        if self.question:
            title = f"关联题: {self.question}"
        elif self.custom_content:
            title = self.custom_content[:30] + "..." if len(self.custom_content) > 30 else self.custom_content
        else:
            title = f"图片错题 #{self.id}"
        return f"[{self.week_label}][{self.get_mastery_level_display()[:2]}] {title}"

    def clean(self):
        """保存前自动校验 LaTeX 公式完整度、非法控制字符与必备错题来源"""
        super().clean()
        from django.core.exceptions import ValidationError
        errors = {}

        for field_name in ["custom_content", "custom_answer", "my_mistake_detail", "takeaway_notes"]:
            text = getattr(self, field_name) or ""
            if not text:
                continue
            if "\x0c" in text:
                errors[field_name] = "检测到非法控制字符 (\\f 换页符)，请检查反斜杠转义 (需使用原始字符串或 \\\\)！"
            clean_dollars = text.replace(r"\$", "").replace("$$", "")
            if clean_dollars.count("$") % 2 != 0:
                errors[field_name] = f"LaTeX 公式定界符 $ 未成对闭合 (当前单美元符号数量为 {clean_dollars.count('$')})，请检查公式完整性！"
        if errors:
            raise ValidationError(errors)

    def mark_reviewed(self, mastered=False):
        """周末复盘打卡并按周末复盘周期安排下次节点"""
        now = timezone.now()
        self.last_reviewed_at = now
        self.review_count += 1
        if mastered:
            if self.mastery_level < 3:
                self.mastery_level += 1
        # 周末复盘周期：推算至本周或下周末(周六晚20:00)
        weekday = now.weekday()  # 0=周一, 5=周六, 6=周日
        days_ahead = (5 - weekday) if weekday < 5 else (12 - weekday)
        self.next_review_at = (now + timedelta(days=days_ahead)).replace(hour=20, minute=0, second=0, microsecond=0)
        self.save()
