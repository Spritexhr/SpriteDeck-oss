# -*- coding: utf-8 -*-
"""
真题与经典考题模型 (ExamQuestion)
"""
import uuid
from django.conf import settings
from django.db import models
from apps.curriculum.models import Subject, Chapter, KnowledgePoint


class ExamPaperCategory(models.Model):
    """科目下的试卷类别。练习册名放在这里，不新建 Subject。"""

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
        related_name="owned_paper_categories",
        verbose_name="所属用户",
        db_index=True,
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="paper_categories",
        verbose_name="所属科目",
    )
    name = models.CharField(
        "类别名称",
        max_length=100,
        help_text="如: 政治真题、2027肖秀荣8套模拟卷",
    )
    is_hidden_in_workspace = models.BooleanField(
        "在工作台收纳隐藏",
        default=False,
        db_index=True,
        help_text="作者收纳自己暂不刷的旧卷类别，降低索引负担，不影响已发布卡带",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "exams_exampapercategory"
        verbose_name = "试卷类别"
        verbose_name_plural = "试卷类别"
        ordering = ["subject", "id"]
        unique_together = [("subject", "name")]

    def save(self, *args, **kwargs):
        if self.owner_id is None and self.subject_id:
            subj_owner_id = getattr(self.subject, "owner_id", None)
            if subj_owner_id is not None:
                self.owner_id = subj_owner_id
                if kwargs.get("update_fields") is not None:
                    uf = set(kwargs["update_fields"])
                    uf.add("owner")
                    kwargs["update_fields"] = list(uf)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.subject.name} / {self.name}"


class ExamPaper(models.Model):
    """一张卷。政治真题的卷次是年份，肖8的卷次是第一套到第八套。"""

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
        related_name="owned_papers",
        verbose_name="所属用户",
        db_index=True,
    )
    forked_from_release = models.ForeignKey(
        "cartridges.CartridgeRelease",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="forked_papers",
        verbose_name="复刻来源卡带版本",
    )
    forked_from_uid = models.UUIDField("复刻来源 UID", null=True, blank=True, db_index=True)
    category = models.ForeignKey(
        ExamPaperCategory,
        on_delete=models.CASCADE,
        related_name="papers",
        verbose_name="试卷类别",
    )
    sequence = models.CharField(
        "卷次",
        max_length=20,
        help_text="政治真题填年份，如 2026；2027肖秀荣8套模拟卷填第一套到第八套",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "exams_exampaper"
        verbose_name = "试卷"
        verbose_name_plural = "试卷"
        ordering = ["category", "sequence", "id"]
        unique_together = [("category", "sequence")]

    def save(self, *args, **kwargs):
        if self.owner_id is None and self.category_id:
            cat_owner_id = getattr(self.category, "owner_id", None)
            if cat_owner_id is not None:
                self.owner_id = cat_owner_id
                if kwargs.get("update_fields") is not None:
                    uf = set(kwargs["update_fields"])
                    uf.add("owner")
                    kwargs["update_fields"] = list(uf)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.category.name} / {self.sequence}"


class ExamQuestion(models.Model):
    """真题与经典题目模型 (针对考研及化工原理等工科专业课深度优化)"""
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
        related_name="owned_questions",
        verbose_name="所属用户",
        db_index=True,
        help_text="题目归属用户，保存时默认对齐所属科目或试卷归属人",
    )
    forked_from_release = models.ForeignKey(
        "cartridges.CartridgeRelease",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="forked_questions",
        verbose_name="复刻来源卡带版本",
    )
    forked_from_uid = models.UUIDField("复刻来源 UID", null=True, blank=True, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="custom_questions",
        verbose_name="创建者",
        help_text="题目录入者，留空代表系统公共标准真题",
    )
    TYPE_CHOICES = [
        ("CHOICE", "选择题 (单选/多选)"),
        ("SINGLE", "单选题"),
        ("MULTIPLE", "多选题"),
        ("FILL_BLANK", "填空题"),
        ("TRUE_FALSE_CORRECTION", "是非改错题 (判断对错并说明理由)"),
        ("SHORT_ANSWER", "简答题/概念题"),
        ("CALCULATION", "计算解答题"),
        ("PROOF", "推导与证明题"),
        ("COMPREHENSIVE", "综合设计与分析大题"),
        # 英语与文科专属题型
        ("CLOZE", "完形填空 (英语知识运用)"),
        ("READING_A", "阅读理解 Part A (传统阅读)"),
        ("SEVEN_CHOOSE_FIVE", "新题型: 七选五 (Part B)"),
        ("ORDERING", "新题型: 排序题 (Part B)"),
        ("HEADINGS", "新题型: 小标题匹配 (Part B)"),
        ("MATCHING", "新题型: 信息匹配 (Part B)"),
        ("TRANSLATION", "英译汉 (Part C)"),
        ("WRITING_A", "应用文写作 (小作文 Part A)"),
        ("WRITING_B", "短文写作 (大作文 Part B)"),
    ]

    TRUNCATION_CHOICES = [
        ("NONE", "正常完整 (无截断)"),
        ("BOTTOM", "底部截断 (待续下一页)"),
        ("TOP", "顶部截断 (续自上一页)"),
        ("BOTH", "上下均截断 (跨多页中间段)"),
    ]

    DIFFICULTY_CHOICES = [
        (1, "★☆☆☆☆ (基础送分题)"),
        (2, "★★☆☆☆ (中等偏易)"),
        (3, "★★★☆☆ (标准真题难度)"),
        (4, "★★★★☆ (综合压轴难题)"),
        (5, "★★★★★ (超纲/极高区分度)"),
    ]

    subject = models.ForeignKey(
        Subject, on_delete=models.CASCADE, related_name="questions", verbose_name="所属科目"
    )
    paper = models.ForeignKey(
        ExamPaper,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="questions",
        verbose_name="所属试卷",
        help_text="这一张卷。由试卷类别和卷次确定，同一年份的真题和模拟卷不是同一张卷。",
    )
    year = models.PositiveIntegerField("年份", null=True, blank=True, help_text="如: 2021。肖8的年份是版本年，卷次看所属试卷。")
    source = models.CharField(
        "题目来源",
        max_length=100,
        default="全国统考/自命题真题",
        help_text="如: 2021年化工原理考研真题 / 880题",
    )
    source_file = models.CharField(
        "来源文件及页码",
        max_length=150,
        blank=True,
        null=True,
        help_text="如: 2018年化工原理真题扫描件.pdf 第3页",
    )
    question_type = models.CharField("题型", max_length=30, choices=TYPE_CHOICES, default="CALCULATION")
    question_number = models.CharField("题号/标识", max_length=30, blank=True, null=True, help_text="只需注明题号数字即可，如: 1 / 2 / 3")
    page = models.PositiveIntegerField("试卷页码", null=True, blank=True, help_text="如: 第1页")
    chapter = models.ForeignKey(
        Chapter,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="questions",
        verbose_name="归属标准章节",
        help_text="关联的标准教材章节/节",
    )
    chapter_name = models.CharField("归属章节快照", max_length=100, blank=True, null=True, help_text="如: 1.3 流体流动的基本方程")
    score = models.DecimalField("分值", max_digits=5, decimal_places=1, default=10.0)

    # 版面截断标注 (零模型修饰，单字段标识版面截断状态)
    truncation_type = models.CharField(
        "截断标注",
        max_length=10,
        choices=TRUNCATION_CHOICES,
        default="NONE",
        db_index=True,
        help_text="AI或人工识别该题目在版面是否存在顶部或底部截断",
    )

    # 1. 扫描原件截图片段 (整题高清原图)
    raw_image = models.ImageField(
        "原题扫描切片图",
        upload_to="questions/raw_scans/%Y/%m/",
        blank=True,
        null=True,
        help_text="整题原题扫描截图",
    )
    crop_coords = models.JSONField("像素坐标 (可选)", default=dict, blank=True)

    # 2. 结构化文本与独立示意图
    content = models.TextField(
        "题干内容 (支持 Markdown / LaTeX / 占位符)",
        help_text="题目文本。若含示意图可使用 Markdown `![示意图](url)` 或配合下方题干配图",
    )
    options = models.JSONField(
        "选择题选项 (可选)",
        default=dict,
        blank=True,
        help_text="选择题专用，如 {'A': '...', 'B': '...', 'C': '...', 'D': '...'}",
    )
    sub_questions = models.JSONField(
        "计算题小问拆解 (可选)",
        default=list,
        blank=True,
        help_text="计算大题小问，如 [{'num': '(1)', 'content': '求泵的工作点流量', 'score': 5}, ...]",
    )
    image = models.ImageField(
        "题干示意图/工艺流程图",
        upload_to="questions/images/%Y/%m/",
        blank=True,
        null=True,
        help_text="从PDF中单独提取的示意图 (如离心泵管路图、填料塔塔板示意图)",
    )

    # 3. 答案与深度解析
    answer = models.TextField("参考答案与计算步骤 (支持 Markdown / LaTeX)", blank=True, null=True)
    answer_image = models.ImageField("答案配图/手写详细演算图", upload_to="answers/images/%Y/%m/", blank=True, null=True)

    analysis = models.TextField(
        "解题突破口与物料/能量衡算思路",
        blank=True,
        null=True,
        help_text="如: 本题关键在于选取 1-1 截面与 2-2 截面列柏努利方程，注意基准面与表压/绝压换算",
    )
    trap_analysis = models.TextField(
        "易错陷阱与单位换算警示",
        blank=True,
        null=True,
        help_text="如: 粘度单位是否换算为 Pa·s、摩擦阻力系数是否落在层流区、精馏物料衡算摩尔分率 vs 质量分率",
    )

    difficulty = models.PositiveSmallIntegerField("难度评级", choices=DIFFICULTY_CHOICES, default=3)
    knowledge_points = models.ManyToManyField(
        KnowledgePoint,
        related_name="questions",
        blank=True,
        verbose_name="关联考点",
        help_text="可关联多个考点 (如: 柏努利方程 + 离心泵特性曲线 + 管路阻力)",
        db_table="exams_examquestion_knowledge_points",
    )

    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)
    is_active = models.BooleanField(
        "在用",
        default=True,
        db_index=True,
        help_text="停用后仍保留记录与错题外键。学员列表、导出和考频默认不统计停用题。",
    )

    class Meta:
        db_table = "exams_examquestion"
        verbose_name = "真题/考题"
        verbose_name_plural = "真题库"
        ordering = ["-year", "subject", "id"]
        # 写入自然键是这一张卷（试卷类别 + 卷次）再加题型、题号，不再只按科目 + 年份。
        # 暂不加部分唯一约束。部分历史自命题真题可能存在同号不同题的情况，
        # 它们是不同题目，不能为了加约束而停用其中一题。
        # 写入时若在用命中数不是 1，直接拒绝，禁止 .first() 或物理删除。

    def __str__(self):
        year_str = f"{self.year}年 " if self.year else ""
        return f"{year_str}{self.source} - {self.get_question_type_display()} ({self.question_number or ('ID:' + str(self.id))})"

    def get_question_type_display(self):
        """优先从当前所属学科已配置的题型中获取定制显示名称，若无则使用系统默认映射"""
        if self.subject_id:
            cached = getattr(self.subject, "_prefetched_objects_cache", {}).get("question_types")
            if cached is not None:
                for sqt in cached:
                    if sqt.code == self.question_type and sqt.is_active:
                        return sqt.name
            else:
                sqt = self.subject.question_types.filter(code=self.question_type, is_active=True).first()
                if sqt:
                    return sqt.name
        default_mapping = dict(self.TYPE_CHOICES)
        return default_mapping.get(self.question_type, self.question_type)

    def clean_fields(self, exclude=None):
        """支持学科定制专属题型，若当前学科已配置该题型代码，跳过默认 choices 强制白名单校验"""
        exclude = list(exclude or [])
        if self.subject_id and self.question_type:
            if self.subject.question_types.filter(code=self.question_type).exists():
                exclude.append("question_type")
        super().clean_fields(exclude=exclude)

    def clean(self):
        """保存前自动校验 LaTeX 公式完整度与非法控制字符"""
        super().clean()
        from django.core.exceptions import ValidationError
        errors = {}
        for field_name in ["content", "answer", "analysis", "trap_analysis"]:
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

    @property
    def is_truncated(self) -> bool:
        """是否存在任何截断"""
        return self.truncation_type != "NONE"

    @property
    def is_truncated_at_bottom(self) -> bool:
        """向后兼容属性：是否底部截断"""
        return self.truncation_type in ("BOTTOM", "BOTH")

    @property
    def is_truncated_at_top(self) -> bool:
        """向后兼容属性：是否顶部截断"""
        return self.truncation_type in ("TOP", "BOTH")

    def save(self, *args, **kwargs):
        if self.owner_id is None:
            resolved_owner_id = None
            if self.subject_id:
                resolved_owner_id = getattr(self.subject, "owner_id", None)
            if resolved_owner_id is None and self.paper_id:
                resolved_owner_id = getattr(self.paper, "owner_id", None)
            if resolved_owner_id is not None:
                self.owner_id = resolved_owner_id
                if kwargs.get("update_fields") is not None:
                    uf = set(kwargs["update_fields"])
                    uf.add("owner")
                    kwargs["update_fields"] = list(uf)
        super().save(*args, **kwargs)

    def content_preview(self):
        """用于后台列表简要预览题干"""
        return self.content[:60] + "..." if len(self.content) > 60 else self.content
    content_preview.short_description = "题干预览"
