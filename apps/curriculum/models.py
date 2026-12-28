# -*- coding: utf-8 -*-
"""
课程体系模型：科目 (Subject)、章节与模块 (Chapter)、核心考点 (KnowledgePoint)
"""
import uuid
from django.conf import settings
from django.db import models


class Subject(models.Model):
    """科目模型 (UGC 私有学科，通过规范化 code 标签跨卡带聚合)"""
    uid = models.UUIDField(
        "全局稳定标识",
        default=uuid.uuid4,
        unique=True,
        editable=False,
        db_index=True,
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="owned_subjects",
        verbose_name="所属用户",
        db_index=True,
        help_text="学科归属用户，每位用户拥有独立的私有知识骨架",
    )
    name = models.CharField("科目名称", max_length=50, help_text="如: 数学一、408计算机基础综合、化工原理")
    code = models.CharField("科目代号/聚合标签", max_length=30, blank=True, null=True, help_text="如: math1, math2, cs408, politics, chem803")
    description = models.TextField("科目说明", blank=True, null=True)
    order = models.PositiveIntegerField("排序权重", default=0, help_text="数字越小越靠前")
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "exams_subject"
        verbose_name = "科目"
        verbose_name_plural = "科目列表"
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "name"],
                name="uniq_subject_owner_name",
            )
        ]

    @property
    def normalized_tag(self) -> str:
        """用于跨卡带聚合的标准学科标签（优先规范化小写 code，回退 name）"""
        raw = (self.code or "").strip().lower()
        if raw:
            return raw
        return (self.name or "").strip().lower()

    def __str__(self):
        return self.name


class Chapter(models.Model):
    """章节/模块模型 (支持多级层级树)"""
    uid = models.UUIDField(
        "全局稳定标识",
        default=uuid.uuid4,
        unique=True,
        editable=False,
        db_index=True,
    )
    forked_from_uid = models.UUIDField("复刻来源 UID", null=True, blank=True, db_index=True)
    subject = models.ForeignKey(
        Subject, on_delete=models.CASCADE, related_name="chapters", verbose_name="所属科目"
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="sub_chapters",
        verbose_name="父级章节",
        help_text="留空则为一级章，选择父级则为节/小节",
    )
    name = models.CharField("章节名称", max_length=100, help_text="如: 第一章 函数与极限 / 第一节 数列的极限")
    order = models.PositiveIntegerField("章节排序", default=0)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "exams_chapter"
        verbose_name = "章节与模块"
        verbose_name_plural = "章节列表"
        ordering = ["subject", "order", "id"]

    def __str__(self):
        if self.parent:
            return f"{self.subject.name} - {self.parent.name} -> {self.name}"
        return f"{self.subject.name} - {self.name}"


class KnowledgePoint(models.Model):
    """考点与命题分析模型"""
    IMPORTANCE_CHOICES = [
        (1, "★☆☆☆☆ (低频冷门)"),
        (2, "★★☆☆☆ (一般考点)"),
        (3, "★★★☆☆ (常考重点)"),
        (4, "★★★★☆ (核心高频)"),
        (5, "★★★★★ (必考压轴)"),
    ]

    chapter = models.ForeignKey(
        Chapter, on_delete=models.CASCADE, related_name="knowledge_points", verbose_name="所属章节"
    )
    uid = models.UUIDField(
        "全局稳定标识",
        default=uuid.uuid4,
        unique=True,
        editable=False,
        db_index=True,
    )
    forked_from_uid = models.UUIDField("复刻来源 UID", null=True, blank=True, db_index=True)
    name = models.CharField("考点名称", max_length=120, help_text="如: 泰勒公式求未定式极限、等价无穷小代换条件")
    importance = models.PositiveSmallIntegerField("重要程度", choices=IMPORTANCE_CHOICES, default=3)
    frequency = models.PositiveIntegerField("历年真题考频", default=0, help_text="由关联真题动态反向推算并自动同步的考查频次")
    
    examiner_style = models.TextField(
        "出题人命题风格与陷阱分析",
        blank=True,
        null=True,
        help_text="分析出题人的设问角度、常考伪装形式、常见命题陷阱及防范策略",
    )
    core_formulas = models.TextField(
        "核心公式与结论 (LaTeX/Markdown)",
        blank=True,
        null=True,
        help_text="核心解题定理、结论口诀、必背公式",
    )
    summary_notes = models.TextField(
        "知识点突破笔记",
        blank=True,
        null=True,
        help_text="复习要点归纳、破局关键套路",
    )

    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "exams_knowledgepoint"
        verbose_name = "核心考点"
        verbose_name_plural = "考点库"
        ordering = ["chapter", "-importance", "-frequency"]

    def __str__(self):
        return f"[{self.chapter.subject.name}] {self.name} ({self.get_importance_display()[:2]})"

    def calculate_exam_frequency(self):
        """
        从底层真题 (ExamQuestion) 动态反向推算考查频次：
        - 统计关联该考点的独立主真题数量（排除单纯的跨页接续片段，避免同一道大题重复计数）
        """
        from apps.curriculum.services.frequency_service import calculate_knowledge_point_frequency
        return calculate_knowledge_point_frequency(self.id)

    def get_exam_stats(self):
        """
        从真题库深度反向推算考查统计画像：
        包含：真实考查次数、历年考查年份列表、最近考查年份、考查题型分布等
        """
        from apps.curriculum.services.frequency_service import get_knowledge_point_exam_stats
        return get_knowledge_point_exam_stats(self.id)

    def sync_frequency_from_exams(self, save=True):
        """
        从真题库反推并同步更新当前考点的 frequency 字段
        """
        real_freq = self.calculate_exam_frequency()
        if self.frequency != real_freq:
            self.frequency = real_freq
            if save:
                self.save(update_fields=["frequency"])
        return real_freq


class MindMap(models.Model):
    """自定义思维导图模型 (支持知识板块划分与错题关联梳理)"""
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
        related_name="forked_mindmaps",
        verbose_name="复刻来源卡带版本",
    )
    forked_from_uid = models.UUIDField("复刻来源 UID", null=True, blank=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="mind_maps",
        verbose_name="所属用户",
        db_index=True,
        help_text="所属创建用户，留空代表系统公共考纲导图",
    )
    title = models.CharField("导图名称", max_length=120, help_text="如: 多元函数微分学攻坚梳理、化工传热大题通法")
    subject = models.ForeignKey(
        Subject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="mind_maps",
        verbose_name="所属学科",
        help_text="关联的考研学科，如考研数学2、化工原理",
    )
    description = models.TextField("导图说明与梳理目标", blank=True, null=True)
    is_default = models.BooleanField("是否为学科默认导图", default=False, help_text="系统默认全景大纲导图")
    structure_data = models.JSONField(
        "导图结构数据 (JSON)",
        default=dict,
        blank=True,
        help_text="包含节点层级、板块文字与挂接错题ID的完整树数据",
    )
    
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "exams_mindmap"
        verbose_name = "思维导图"
        verbose_name_plural = "思维导图列表"
        ordering = ["-is_default", "-updated_at"]

    def __str__(self):
        sub_name = f"[{self.subject.name}] " if self.subject else ""
        return f"{sub_name}{self.title}"


class SubjectQuestionType(models.Model):
    """学科专属题型配置模型 (支持不同学科配置增删不同的题目类型)"""
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="question_types",
        verbose_name="所属科目",
    )
    code = models.CharField(
        "题型代码",
        max_length=50,
        help_text="如: CHOICE, MULTIPLE, FILL_BLANK, CALCULATION, PROOF, TRUE_FALSE_CORRECTION, SHORT_ANSWER 等",
    )
    name = models.CharField(
        "题型名称",
        max_length=50,
        help_text="如: 单项选择题、多项选择题、填空题、是非改错题、计算解答题",
    )
    order = models.PositiveIntegerField("排序权重", default=0, help_text="数字越小越靠前")
    is_active = models.BooleanField("是否启用", default=True, help_text="关闭后前端筛选不展示")
    score_default = models.DecimalField(
        "默认分值",
        max_digits=5,
        decimal_places=1,
        default=10.0,
        blank=True,
        null=True,
        help_text="录入该题型时的建议默认分值",
    )
    description = models.TextField("题型考查规范/说明", blank=True, null=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "exams_subject_question_type"
        verbose_name = "学科题型"
        verbose_name_plural = "学科题型配置"
        ordering = ["subject", "order", "id"]
        unique_together = [("subject", "code")]

    def __str__(self):
        return f"{self.subject.name} - {self.name} ({self.code})"


