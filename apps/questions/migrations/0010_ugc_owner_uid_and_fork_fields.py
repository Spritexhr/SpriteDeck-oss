# -*- coding: utf-8 -*-
"""
questions 私有化与可移植标识迁移。
采用 SQLite 安全的 UUID 三步回填法。
"""
import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def populate_question_uids(apps, schema_editor):
    for model_name in ("ExamPaperCategory", "ExamPaper", "ExamQuestion"):
        Model = apps.get_model("questions", model_name)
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
        ("questions", "0009_student_paper_view"),
        ("cartridges", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="exampapercategory",
            name="uid",
            field=models.UUIDField(null=True, editable=False, verbose_name="全局稳定标识"),
        ),
        migrations.AddField(
            model_name="exampapercategory",
            name="owner",
            field=models.ForeignKey(
                blank=True,
                db_index=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="owned_paper_categories",
                to=settings.AUTH_USER_MODEL,
                verbose_name="所属用户",
            ),
        ),
        migrations.AddField(
            model_name="exampapercategory",
            name="is_hidden_in_workspace",
            field=models.BooleanField(
                db_index=True,
                default=False,
                help_text="作者收纳自己暂不刷的旧卷类别，降低索引负担，不影响已发布卡带",
                verbose_name="在工作台收纳隐藏",
            ),
        ),
        migrations.AddField(
            model_name="exampaper",
            name="uid",
            field=models.UUIDField(null=True, editable=False, verbose_name="全局稳定标识"),
        ),
        migrations.AddField(
            model_name="exampaper",
            name="owner",
            field=models.ForeignKey(
                blank=True,
                db_index=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="owned_papers",
                to=settings.AUTH_USER_MODEL,
                verbose_name="所属用户",
            ),
        ),
        migrations.AddField(
            model_name="exampaper",
            name="forked_from_release",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="forked_papers",
                to="cartridges.cartridgerelease",
                verbose_name="复刻来源卡带版本",
            ),
        ),
        migrations.AddField(
            model_name="exampaper",
            name="forked_from_uid",
            field=models.UUIDField(blank=True, db_index=True, null=True, verbose_name="复刻来源 UID"),
        ),
        migrations.AddField(
            model_name="examquestion",
            name="uid",
            field=models.UUIDField(null=True, editable=False, verbose_name="全局稳定标识"),
        ),
        migrations.AddField(
            model_name="examquestion",
            name="owner",
            field=models.ForeignKey(
                blank=True,
                db_index=True,
                help_text="题目归属用户，保存时默认对齐所属科目或试卷归属人",
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="owned_questions",
                to=settings.AUTH_USER_MODEL,
                verbose_name="所属用户",
            ),
        ),
        migrations.AddField(
            model_name="examquestion",
            name="forked_from_release",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="forked_questions",
                to="cartridges.cartridgerelease",
                verbose_name="复刻来源卡带版本",
            ),
        ),
        migrations.AddField(
            model_name="examquestion",
            name="forked_from_uid",
            field=models.UUIDField(blank=True, db_index=True, null=True, verbose_name="复刻来源 UID"),
        ),
        migrations.RunPython(populate_question_uids, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="exampapercategory",
            name="uid",
            field=models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, unique=True, verbose_name="全局稳定标识"),
        ),
        migrations.AlterField(
            model_name="exampaper",
            name="uid",
            field=models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, unique=True, verbose_name="全局稳定标识"),
        ),
        migrations.AlterField(
            model_name="examquestion",
            name="uid",
            field=models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, unique=True, verbose_name="全局稳定标识"),
        ),
    ]
