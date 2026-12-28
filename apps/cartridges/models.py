# -*- coding: utf-8 -*-
"""
卡带系统 (Cartridges) 核心数据模型

采用“不可变版本快照 (CartridgeRelease) + 内容寻址媒体仓 (MediaBlob) + 用户热插拔卡槽”架构，
且不通过 ForeignKey 反向依赖 curriculum/questions/sparks/mistakes，避免循环迁移依赖。
所有快照均携带 source_uid，原生兼容二期 .spritedeck 离线包导入导出规范 (spritedeck-cartridge/v1)。
"""
import uuid
from django.conf import settings
from django.db import models


class MediaBlob(models.Model):
    """SHA-256 内容寻址不可变媒体仓：多版本、多卡带、多用户零拷贝共享图片"""

    sha256 = models.CharField("SHA-256 校验值", max_length=64, unique=True, db_index=True)
    file_path = models.CharField(
        "媒体库相对路径",
        max_length=300,
        help_text="相对于 MEDIA_ROOT 的路径，如 cartridges/blobs/ab/ab12...png",
    )
    ext = models.CharField("扩展名", max_length=16, help_text="含前导点，如 .png / .jpg")
    size_bytes = models.PositiveBigIntegerField("字节大小", default=0)
    width = models.PositiveIntegerField("宽度(px)", default=0)
    height = models.PositiveIntegerField("高度(px)", default=0)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "cartridges_mediablob"
        verbose_name = "卡带媒体对象"
        verbose_name_plural = "卡带媒体仓"
        ordering = ["-created_at"]

    @property
    def url(self) -> str:
        base = settings.MEDIA_URL if settings.MEDIA_URL.endswith("/") else f"{settings.MEDIA_URL}/"
        return f"{base}{self.file_path.lstrip('/')}"

    def __str__(self):
        return f"{self.sha256[:12]} ({self.ext}, {self.size_bytes}B)"


class Cartridge(models.Model):
    """卡带主体（元数据、配方与可见性控制）"""

    VISIBILITY_CHOICES = [
        ("PRIVATE", "仅自己可见（私有收纳）"),
        ("UNLISTED", "凭口令/短链访问（不公开检索）"),
        ("PUBLIC", "公开上架卡带广场"),
    ]
    ORIGIN_TYPE_CHOICES = [
        ("AUTHORED", "原创制作"),
        ("IMPORTED", "离线包导入"),
    ]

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
        related_name="authored_cartridges",
        verbose_name="卡带作者",
        db_index=True,
    )
    title = models.CharField("卡带标题", max_length=120)
    summary = models.TextField("卡带简介", blank=True, default="")
    subject_tag = models.CharField(
        "学科聚合标签",
        max_length=50,
        db_index=True,
        blank=True,
        default="",
        help_text="标准化学科代号，如 math2、chem803、politics、english1、cs408",
    )
    subject_name = models.CharField("学科展示名", max_length=80, blank=True, default="")
    cover_icon = models.CharField("封面图标", max_length=32, default="🎴")
    cover_color = models.CharField("封面主题色", max_length=30, default="#2563eb")
    visibility = models.CharField(
        "可见性",
        max_length=16,
        choices=VISIBILITY_CHOICES,
        default="PRIVATE",
        db_index=True,
    )
    allow_fork = models.BooleanField(
        "允许复刻",
        default=True,
        help_text="是否允许插卡用户将笔记/导图/试卷复刻到个人库自由编辑",
    )
    origin_type = models.CharField(
        "卡带来源类型",
        max_length=16,
        choices=ORIGIN_TYPE_CHOICES,
        default="AUTHORED",
        db_index=True,
    )
    origin_uid = models.UUIDField(
        "外部源卡带 UID",
        null=True,
        blank=True,
        db_index=True,
    )
    origin_author_label = models.CharField(
        "外部作者署名",
        max_length=80,
        blank=True,
        default="",
    )
    latest_release = models.ForeignKey(
        "CartridgeRelease",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name="最新发布版本",
    )
    install_count = models.PositiveIntegerField("安装人数", default=0)
    is_archived = models.BooleanField("是否归档", default=False, db_index=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "cartridges_cartridge"
        verbose_name = "卡带"
        verbose_name_plural = "卡带列表"
        ordering = ["-updated_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "origin_uid"],
                condition=models.Q(origin_type="IMPORTED", origin_uid__isnull=False),
                name="uniq_imported_cartridge_owner_origin",
            )
        ]

    def __str__(self):
        ver = f" v{self.latest_release.version}" if self.latest_release_id else ""
        return f"{self.cover_icon} {self.title}{ver} ({self.owner.username})"


class CartridgeRecipeItem(models.Model):
    """卡带草稿配方项：记录作者勾选了哪些私有试卷类别/试卷/笔记/导图，便于后续一键发新版"""

    ITEM_TYPE_CHOICES = [
        ("PAPER_CATEGORY", "整套试卷类别"),
        ("PAPER", "单张试卷"),
        ("NOTE", "学科笔记"),
        ("MINDMAP", "思维导图"),
    ]

    cartridge = models.ForeignKey(
        Cartridge,
        on_delete=models.CASCADE,
        related_name="recipe_items",
        verbose_name="所属卡带",
    )
    item_type = models.CharField("配方项类型", max_length=24, choices=ITEM_TYPE_CHOICES)
    object_id = models.PositiveBigIntegerField("源对象主键")
    sort_order = models.PositiveIntegerField("排序", default=0)
    created_at = models.DateTimeField("添加时间", auto_now_add=True)

    class Meta:
        db_table = "cartridges_recipeitem"
        verbose_name = "卡带配方项"
        verbose_name_plural = "卡带配方项"
        ordering = ["sort_order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cartridge", "item_type", "object_id"],
                name="uniq_cartridge_recipe_item",
            )
        ]

    def __str__(self):
        return f"{self.cartridge_id}: {self.item_type}#{self.object_id}"


class CartridgeRelease(models.Model):
    """不可变卡带发版快照（原生对齐二期 .spritedeck manifest.json 契约）"""

    uid = models.UUIDField(
        "发版全局标识",
        default=uuid.uuid4,
        unique=True,
        editable=False,
        db_index=True,
    )
    cartridge = models.ForeignKey(
        Cartridge,
        on_delete=models.CASCADE,
        related_name="releases",
        verbose_name="所属卡带",
    )
    version = models.CharField("版本号", max_length=32, help_text="语义版本号，如 1.0.0")
    changelog = models.TextField("更新日志", blank=True, default="")
    schema_version = models.CharField(
        "清单契约版本",
        max_length=32,
        default="spritedeck-cartridge/v1",
    )
    origin_release_uid = models.UUIDField(
        "外部源发版 UID",
        null=True,
        blank=True,
        db_index=True,
    )
    manifest_json = models.JSONField("卡带清单 (manifest.json)", default=dict, blank=True)
    stats_json = models.JSONField("统计摘要", default=dict, blank=True)
    checksum_sha256 = models.CharField("快照内容校验和", max_length=64, blank=True, default="")
    created_at = models.DateTimeField("发布时间", auto_now_add=True)

    class Meta:
        db_table = "cartridges_release"
        verbose_name = "卡带版本快照"
        verbose_name_plural = "卡带版本历史"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cartridge", "version"],
                name="uniq_cartridge_release_version",
            )
        ]

    def __str__(self):
        return f"{self.cartridge.title} v{self.version}"


class CartridgeReleaseChapter(models.Model):
    """快照中的章节节点"""

    release = models.ForeignKey(
        CartridgeRelease,
        on_delete=models.CASCADE,
        related_name="chapters",
        verbose_name="所属版本",
    )
    source_uid = models.UUIDField("源章节 UID", db_index=True)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="sub_chapters",
        verbose_name="父章节",
    )
    name = models.CharField("章节名称", max_length=100)
    order = models.PositiveIntegerField("排序", default=0)

    class Meta:
        db_table = "cartridges_release_chapter"
        verbose_name = "快照章节"
        verbose_name_plural = "快照章节"
        ordering = ["release", "order", "id"]

    def __str__(self):
        return self.name


class CartridgeReleaseKnowledgePoint(models.Model):
    """快照中的考点节点"""

    release = models.ForeignKey(
        CartridgeRelease,
        on_delete=models.CASCADE,
        related_name="knowledge_points",
        verbose_name="所属版本",
    )
    source_uid = models.UUIDField("源考点 UID", db_index=True)
    chapter = models.ForeignKey(
        CartridgeReleaseChapter,
        on_delete=models.CASCADE,
        related_name="knowledge_points",
        verbose_name="所属章节",
    )
    name = models.CharField("考点名称", max_length=120)
    importance = models.PositiveSmallIntegerField("重要程度", default=3)
    frequency = models.PositiveIntegerField("卡带内考频", default=0)
    examiner_style = models.TextField("命题风格与陷阱分析", blank=True, default="")
    core_formulas = models.TextField("核心公式与结论", blank=True, default="")
    summary_notes = models.TextField("知识点突破笔记", blank=True, default="")

    class Meta:
        db_table = "cartridges_release_kp"
        verbose_name = "快照考点"
        verbose_name_plural = "快照考点"
        ordering = ["chapter", "-importance", "-frequency", "id"]

    def __str__(self):
        return self.name


class CartridgeReleasePaper(models.Model):
    """快照中的试卷"""

    release = models.ForeignKey(
        CartridgeRelease,
        on_delete=models.CASCADE,
        related_name="papers",
        verbose_name="所属版本",
    )
    source_uid = models.UUIDField("源试卷 UID", db_index=True)
    category_uid = models.UUIDField("源类别 UID", db_index=True)
    category_name = models.CharField("试卷类别", max_length=100)
    sequence = models.CharField("卷次", max_length=20)
    order = models.PositiveIntegerField("排序", default=0)

    class Meta:
        db_table = "cartridges_release_paper"
        verbose_name = "快照试卷"
        verbose_name_plural = "快照试卷"
        ordering = ["release", "category_name", "order", "id"]

    def __str__(self):
        return f"{self.category_name} / {self.sequence}"


class CartridgeReleaseQuestion(models.Model):
    """快照中的题目"""

    release = models.ForeignKey(
        CartridgeRelease,
        on_delete=models.CASCADE,
        related_name="questions",
        verbose_name="所属版本",
    )
    source_uid = models.UUIDField("源题目 UID", db_index=True)
    paper = models.ForeignKey(
        CartridgeReleasePaper,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="questions",
        verbose_name="所属快照试卷",
    )
    chapter = models.ForeignKey(
        CartridgeReleaseChapter,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="questions",
        verbose_name="所属快照章节",
    )
    knowledge_points = models.ManyToManyField(
        CartridgeReleaseKnowledgePoint,
        blank=True,
        related_name="questions",
        verbose_name="关联快照考点",
    )
    year = models.PositiveIntegerField("年份", null=True, blank=True, db_index=True)
    source = models.CharField("题目来源", max_length=100, blank=True, default="")
    question_type = models.CharField("题型代码", max_length=30, db_index=True)
    question_type_display = models.CharField("题型显示名", max_length=50, blank=True, default="")
    question_number = models.CharField("题号", max_length=30, blank=True, default="")
    page = models.PositiveIntegerField("页码", null=True, blank=True)
    score = models.DecimalField("分值", max_digits=5, decimal_places=1, default=10.0)
    difficulty = models.PositiveSmallIntegerField("难度", default=3, db_index=True)
    truncation_type = models.CharField("截断标注", max_length=10, default="NONE")
    content = models.TextField("题干")
    options = models.JSONField("选项", default=dict, blank=True)
    sub_questions = models.JSONField("小问拆解", default=list, blank=True)
    answer = models.TextField("参考答案", blank=True, default="")
    analysis = models.TextField("解析", blank=True, default="")
    trap_analysis = models.TextField("易错陷阱", blank=True, default="")
    raw_image_blob = models.ForeignKey(
        MediaBlob, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    image_blob = models.ForeignKey(
        MediaBlob, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    answer_image_blob = models.ForeignKey(
        MediaBlob, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        db_table = "cartridges_release_question"
        verbose_name = "快照题目"
        verbose_name_plural = "快照题目"
        ordering = ["release", "-year", "page", "id"]

    def __str__(self):
        return f"CRQ#{self.id} ({self.question_number or '题'})"


class CartridgeReleaseNote(models.Model):
    """快照中的学科笔记（已剥离作者私人错题关联）"""

    release = models.ForeignKey(
        CartridgeRelease,
        on_delete=models.CASCADE,
        related_name="notes",
        verbose_name="所属版本",
    )
    source_uid = models.UUIDField("源笔记 UID", db_index=True)
    chapter = models.ForeignKey(
        CartridgeReleaseChapter,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="notes",
        verbose_name="所属快照章节",
    )
    knowledge_points = models.ManyToManyField(
        CartridgeReleaseKnowledgePoint,
        blank=True,
        related_name="notes",
        verbose_name="关联快照考点",
    )
    related_questions = models.ManyToManyField(
        CartridgeReleaseQuestion,
        blank=True,
        related_name="referenced_by_notes",
        verbose_name="关联同包快照题目",
    )
    title = models.CharField("笔记标题", max_length=150)
    note_type = models.CharField("笔记形式", max_length=20, default="ARTICLE")
    spark_type = models.CharField("灵感类型", max_length=20, default="INTUITION")
    content = models.TextField("笔记内容")
    image_blob = models.ForeignKey(
        MediaBlob, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        db_table = "cartridges_release_note"
        verbose_name = "快照笔记"
        verbose_name_plural = "快照笔记"
        ordering = ["release", "id"]

    def __str__(self):
        return self.title


class CartridgeReleaseMindMap(models.Model):
    """快照中的思维导图（已脱敏，剥离作者私人 mistake_ids）"""

    release = models.ForeignKey(
        CartridgeRelease,
        on_delete=models.CASCADE,
        related_name="mindmaps",
        verbose_name="所属版本",
    )
    source_uid = models.UUIDField("源导图 UID", db_index=True)
    title = models.CharField("导图标题", max_length=120)
    description = models.TextField("导图说明", blank=True, default="")
    structure_data = models.JSONField("脱敏导图结构数据", default=dict, blank=True)

    class Meta:
        db_table = "cartridges_release_mindmap"
        verbose_name = "快照思维导图"
        verbose_name_plural = "快照思维导图"
        ordering = ["release", "id"]

    def __str__(self):
        return self.title


class CartridgeShareCode(models.Model):
    """口令 / 邀请码分发控制"""

    cartridge = models.ForeignKey(
        Cartridge,
        on_delete=models.CASCADE,
        related_name="share_codes",
        verbose_name="所属卡带",
    )
    code = models.CharField("分享口令", max_length=32, unique=True, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_share_codes",
        verbose_name="创建者",
    )
    label = models.CharField("备注标签", max_length=80, blank=True, default="")
    max_uses = models.PositiveIntegerField("最大可用次数", null=True, blank=True)
    used_count = models.PositiveIntegerField("已使用次数", default=0)
    expires_at = models.DateTimeField("过期时间", null=True, blank=True)
    is_revoked = models.BooleanField("是否已撤销", default=False, db_index=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "cartridges_sharecode"
        verbose_name = "卡带分享口令"
        verbose_name_plural = "卡带分享口令"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.code} -> {self.cartridge.title}"


class UserCartridgeInstall(models.Model):
    """用户热插拔卡带槽位"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="cartridge_installs",
        verbose_name="用户",
    )
    cartridge = models.ForeignKey(
        Cartridge,
        on_delete=models.CASCADE,
        related_name="installs",
        verbose_name="卡带",
    )
    installed_release = models.ForeignKey(
        CartridgeRelease,
        on_delete=models.PROTECT,
        related_name="active_installs",
        verbose_name="当前安装版本",
    )
    is_mounted = models.BooleanField("是否插卡生效", default=True, db_index=True)
    redeemed_via_code = models.ForeignKey(
        CartridgeShareCode,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        verbose_name="兑换口令",
    )
    installed_at = models.DateTimeField("安装时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "cartridges_install"
        verbose_name = "用户卡带槽位"
        verbose_name_plural = "用户卡带槽位"
        ordering = ["-updated_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "cartridge"],
                name="uniq_user_cartridge_install",
            )
        ]

    def __str__(self):
        state = "已插卡" if self.is_mounted else "已拔出"
        return f"[{state}] {self.user.username} <- {self.cartridge.title} v{self.installed_release.version}"
