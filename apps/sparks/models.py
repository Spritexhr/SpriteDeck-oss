# -*- coding: utf-8 -*-
"""
学科 Spark 灵感与思维火花记录模型 (SubjectSpark)
"""
import uuid
from django.conf import settings
from django.db import models
from apps.curriculum.models import Subject, Chapter, KnowledgePoint


class SubjectSpark(models.Model):
    """学科 Spark 灵感与思维火花记录模型"""
    uid = models.UUIDField(
        "全局稳定标识",
        default=uuid.uuid4,
        unique=True,
        editable=False,
        db_index=True,
    )
    forked_from_release = models.ForeignKey(
        "cartridges.CartridgeRelease",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="forked_notes",
        verbose_name="复刻来源卡带版本",
    )
    forked_from_uid = models.UUIDField("复刻来源 UID", null=True, blank=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="sparks",
        verbose_name="所属用户",
        db_index=True,
        help_text="灵感记录归属用户",
    )
    SPARK_TYPE_CHOICES = [
        ("INTUITION", "💡 物理/几何直觉与生动图景"),
        ("ANALOGY", "🔄 跨学科类比与知识迁移"),
        ("MNEMONIC", "🧠 独门记忆口诀与解题心法"),
        ("TRICK", "⚡ 秒杀技巧与特值/构造奇招"),
        ("EUREKA", "🎯 长期卡点突然顿悟与突破"),
        ("QUESTION", "❓ 深度疑问与脑洞探究"),
    ]

    RATING_CHOICES = [
        (1, "⚡ (小启发)"),
        (2, "⚡⚡ (有收获)"),
        (3, "⚡⚡⚡ (很受用)"),
        (4, "⚡⚡⚡⚡ (核心妙招)"),
        (5, "⚡⚡⚡⚡⚡ (破局神级顿悟)"),
    ]

    STATUS_CHOICES = [
        ("DRAFT", "🌰 灵感萌芽 / 待验证"),
        ("VERIFIED", "🌿 已验证可行 / 实用性高"),
        ("CRYSTALLIZED", "💎 已沉淀入考点笔记 / 成熟方法"),
    ]

    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="sparks",
        verbose_name="所属学科",
        help_text="灵感归属学科 (如: 化工原理、考研数学二)",
    )
    chapter = models.ForeignKey(
        Chapter,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sparks",
        verbose_name="归属章节",
        help_text="可选：对应学科的具体章节",
    )
    knowledge_points = models.ManyToManyField(
        KnowledgePoint,
        related_name="sparks",
        blank=True,
        verbose_name="关联考点",
        help_text="可选：关联具体考点",
        db_table="exams_subjectspark_knowledge_points",
    )

    NOTE_TYPE_CHOICES = [
        ("ARTICLE", "📄 专题文章"),
        ("TIP", "💡 快速小贴士/Tip"),
    ]

    title = models.CharField("笔记标题", max_length=150, help_text="如: 从电路欧姆定律类比理解传热热阻与并联导热 / 做选题不要无中生有")
    note_type = models.CharField(
        "笔记形式",
        max_length=20,
        choices=NOTE_TYPE_CHOICES,
        default="ARTICLE",
        db_index=True,
        help_text="笔记形式：长篇专题文章 (ARTICLE) 或 简短防错小贴士 (TIP)",
    )
    spark_type = models.CharField("灵感类型(兼容保留)", max_length=20, choices=SPARK_TYPE_CHOICES, default="INTUITION")

    content = models.TextField(
        "笔记内容 (支持 Markdown / LaTeX)",
        help_text="详细记录做题笔记、思维推导、通俗理解、避坑心法或公式推演",
    )
    image = models.ImageField(
        "手绘草图 / 笔记配图 / 思维导图",
        upload_to="sparks/images/%Y/%m/",
        blank=True,
        null=True,
        help_text="草稿纸手绘示意图、图解或截图",
    )

    related_mistakes = models.ManyToManyField(
        "mistakes.MistakeRecord",
        related_name="notes",
        blank=True,
        verbose_name="关联错题实例",
        db_table="exams_subjectspark_related_mistakes",
        help_text="通过错题 ID 绑定典型的实战错题例子，作为本条笔记的实战案例",
    )
    related_questions = models.ManyToManyField(
        "questions.ExamQuestion",
        related_name="notes",
        blank=True,
        verbose_name="关联个人题目",
        db_table="exams_subjectspark_related_questions",
        help_text="绑定个人题库/试卷中的典型题目作为本条笔记的实战案例",
    )
    related_cartridge_questions = models.ManyToManyField(
        "cartridges.CartridgeReleaseQuestion",
        related_name="notes",
        blank=True,
        verbose_name="关联卡带快照题目",
        db_table="exams_subjectspark_related_cartridge_questions",
        help_text="绑定已插卡带试卷中的只读快照题目；若日后拔卡仍保留引用并标记未挂载",
    )

    spark_rating = models.PositiveSmallIntegerField("闪光指数(兼容保留)", choices=RATING_CHOICES, default=3)
    status = models.CharField("沉淀状态(兼容保留)", max_length=20, choices=STATUS_CHOICES, default="VERIFIED")

    created_at = models.DateTimeField("记录时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "exams_subjectspark"
        verbose_name = "学科笔记"
        verbose_name_plural = "学科笔记库"
        ordering = ["-updated_at", "-created_at"]

    def __str__(self):
        type_icon = "📄" if self.note_type == "ARTICLE" else "💡"
        return f"[{self.subject.name}] {type_icon} {self.title}"


# 别名导出
SubjectNote = SubjectSpark

