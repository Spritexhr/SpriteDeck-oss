# -*- coding: utf-8 -*-
"""
curriculum 私有化与可移植标识迁移。
采用 SQLite 安全的 UUID 三步回填法：先加可空 -> 逐行赋唯一 uuid4 -> 置为非空唯一。
"""
import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def populate_curriculum_uids(apps, schema_editor):
    for model_name in ("Subject", "Chapter", "KnowledgePoint", "MindMap"):
        Model = apps.get_model("curriculum", model_name)
        to_update = []
        for obj in Model.objects.filter(uid__isnull=True).iterator(chunk_size=500):
            obj.uid = uuid.uuid4()
            to_update.append(obj)
            if len(to_update) >= 500:
                Model.objects.bulk_update(to_update, ["uid"])
                to_update = []
        if to_update:
            Model.objects.bulk_update(to_update, ["uid"])


class Migration(migrations.Migration):

    dependencies = [
        ("curriculum", "0006_subjectquestiontype"),
        ("cartridges", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        # 1. 添加可空 uid / owner / forked_from_*
        migrations.AddField(
            model_name="subject",
            name="uid",
            field=models.UUIDField(null=True, editable=False, verbose_name="全局稳定标识"),
        ),
        migrations.AddField(
            model_name="subject",
            name="owner",
            field=models.ForeignKey(
                blank=True,
                db_index=True,
                help_text="学科归属用户，每位用户拥有独立的私有知识骨架",
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="owned_subjects",
                to=settings.AUTH_USER_MODEL,
                verbose_name="所属用户",
            ),
        ),
        migrations.AddField(
            model_name="chapter",
            name="uid",
            field=models.UUIDField(null=True, editable=False, verbose_name="全局稳定标识"),
        ),
        migrations.AddField(
            model_name="chapter",
            name="forked_from_uid",
            field=models.UUIDField(blank=True, db_index=True, null=True, verbose_name="复刻来源 UID"),
        ),
        migrations.AddField(
            model_name="knowledgepoint",
            name="uid",
            field=models.UUIDField(null=True, editable=False, verbose_name="全局稳定标识"),
        ),
        migrations.AddField(
            model_name="knowledgepoint",
            name="forked_from_uid",
            field=models.UUIDField(blank=True, db_index=True, null=True, verbose_name="复刻来源 UID"),
        ),
        migrations.AddField(
            model_name="mindmap",
            name="uid",
            field=models.UUIDField(null=True, editable=False, verbose_name="全局稳定标识"),
        ),
        migrations.AddField(
            model_name="mindmap",
            name="forked_from_release",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="forked_mindmaps",
                to="cartridges.cartridgerelease",
                verbose_name="复刻来源卡带版本",
            ),
        ),
        migrations.AddField(
            model_name="mindmap",
            name="forked_from_uid",
            field=models.UUIDField(blank=True, db_index=True, null=True, verbose_name="复刻来源 UID"),
        ),
        # 2. 逐行生成唯一 UUID
        migrations.RunPython(populate_curriculum_uids, migrations.RunPython.noop),
        # 3. 收紧 uid 为非空唯一，并调整 Subject 唯一约束为 (owner, name)
        migrations.AlterField(
            model_name="subject",
            name="uid",
            field=models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, unique=True, verbose_name="全局稳定标识"),
        ),
        migrations.AlterField(
            model_name="subject",
            name="name",
            field=models.CharField(help_text="如: 数学一、408计算机基础综合、化工原理", max_length=50, verbose_name="科目名称"),
        ),
        migrations.AlterField(
            model_name="subject",
            name="code",
            field=models.CharField(blank=True, help_text="如: math1, math2, cs408, politics, chem803", max_length=30, null=True, verbose_name="科目代号/聚合标签"),
        ),
        migrations.AddConstraint(
            model_name="subject",
            constraint=models.UniqueConstraint(fields=("owner", "name"), name="uniq_subject_owner_name"),
        ),
        migrations.AlterField(
            model_name="chapter",
            name="uid",
            field=models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, unique=True, verbose_name="全局稳定标识"),
        ),
        migrations.AlterField(
            model_name="knowledgepoint",
            name="uid",
            field=models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, unique=True, verbose_name="全局稳定标识"),
        ),
        migrations.AlterField(
            model_name="mindmap",
            name="uid",
            field=models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, unique=True, verbose_name="全局稳定标识"),
        ),
    ]
