# -*- coding: utf-8 -*-
"""
通用支撑模型。

回收站不往业务表加删除标记，而是把一次物理删除涉及的整批对象快照到独立表。
业务查询、导出和唯一约束因此不用改动。
"""
from django.conf import settings
from django.db import models


class RecycleBatch(models.Model):
    """一次物理删除对应的回收批次。恢复与过期都按批次进行。"""

    SOURCE_MCP_MUTATE = "mcp_mutate"
    SOURCE_MINDMAP = "mindmap"
    SOURCE_WEB = "web"
    SOURCE_CHOICES = [
        (SOURCE_MCP_MUTATE, "MCP 原子删除"),
        (SOURCE_MINDMAP, "思维导图删除"),
        (SOURCE_WEB, "页面删除"),
    ]

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recycle_batches_acted",
        verbose_name="操作者",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recycle_batches_owned",
        verbose_name="数据归属人",
        help_text="个人学习档案的归属用户。公共真题、章节、考点留空。",
    )
    source = models.CharField("删除来源", max_length=32, choices=SOURCE_CHOICES)
    root_model = models.CharField(
        "根模型",
        max_length=120,
        help_text="本次删除的入口模型，如 mistakes.MistakeRecord",
    )
    root_pk = models.CharField("根对象主键", max_length=64)
    summary = models.CharField("摘要", max_length=200)
    subject_id = models.PositiveBigIntegerField(
        "学科 ID",
        null=True,
        blank=True,
        help_text="公共数据的学科管辖依据。不用外键，避免学科本身被删时批次被级联清掉。",
    )
    relink_payload = models.JSONField(
        "置空外键回挂",
        default=list,
        blank=True,
        help_text="删除时被 SET_NULL 的外部记录，恢复后按原主键重新挂回。",
    )
    created_at = models.DateTimeField("删除时间", auto_now_add=True)
    restored_at = models.DateTimeField("恢复时间", null=True, blank=True)
    expires_at = models.DateTimeField("过期时间", db_index=True)

    class Meta:
        verbose_name = "回收批次"
        verbose_name_plural = "回收站"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["actor", "-created_at"]),
            models.Index(fields=["owner", "-created_at"]),
            models.Index(fields=["root_model", "root_pk"]),
        ]

    def __str__(self):
        state = "已恢复" if self.restored_at else "待恢复"
        return f"[{state}] {self.root_model}#{self.root_pk} {self.summary}"


class RecycleItem(models.Model):
    """批次中的一条被删记录。sort_order 保证恢复时先写父级再写子级。"""

    batch = models.ForeignKey(
        RecycleBatch,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="所属批次",
    )
    model_label = models.CharField("模型", max_length=120)
    object_pk = models.CharField("原主键", max_length=64)
    summary = models.CharField("摘要", max_length=200, blank=True, default="")
    sort_order = models.PositiveIntegerField("恢复顺序", default=0)
    payload = models.JSONField("快照", default=dict)

    class Meta:
        verbose_name = "回收条目"
        verbose_name_plural = "回收条目"
        ordering = ["sort_order", "id"]
        indexes = [
            models.Index(fields=["batch", "sort_order"]),
            models.Index(fields=["model_label", "object_pk"]),
        ]

    def __str__(self):
        return f"{self.model_label}#{self.object_pk}"


class AdminSSOTicket(models.Model):
    """前端跳转 Django Admin 的一次性短期交接票据（仅存 SHA-256 哈希）。"""

    token_hash = models.CharField("票据哈希", max_length=64, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="admin_sso_tickets",
        verbose_name="所属用户",
    )
    next_path = models.CharField("跳转路径", max_length=300, default="/admin/")
    created_at = models.DateTimeField("签发时间", auto_now_add=True)
    expires_at = models.DateTimeField("过期时间", db_index=True)
    used_at = models.DateTimeField("消费时间", null=True, blank=True)

    class Meta:
        verbose_name = "后台跳转票据"
        verbose_name_plural = "后台跳转票据"
        ordering = ["-created_at"]

    def __str__(self):
        state = "已消费" if self.used_at else "待消费"
        return f"[{state}] user#{self.user_id} -> {self.next_path}"


class MCPAccessToken(models.Model):
    """用户个人长期 MCP 访问凭证（仅存 SHA-256 哈希，明文仅生成/重置时返回一次）。"""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="mcp_access_token",
        verbose_name="所属用户",
    )
    token_hash = models.CharField("凭证哈希", max_length=64, unique=True, db_index=True)
    token_prefix = models.CharField("凭证前缀", max_length=24)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    rotated_at = models.DateTimeField("最近重置时间", auto_now=True)
    last_used_at = models.DateTimeField("最近使用时间", null=True, blank=True)

    class Meta:
        verbose_name = "MCP 个人令牌"
        verbose_name_plural = "MCP 个人令牌"
        ordering = ["-rotated_at"]

    def __str__(self):
        return f"{self.user.username} ({self.token_prefix})"
