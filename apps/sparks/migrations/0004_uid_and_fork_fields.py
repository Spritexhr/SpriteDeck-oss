# -*- coding: utf-8 -*-
"""
sparks 稳定标识与卡带复刻溯源字段迁移。
"""
import uuid
import django.db.models.deletion
from django.db import migrations, models


def populate_spark_uids(apps, schema_editor):
    SubjectSpark = apps.get_model("sparks", "SubjectSpark")
    to_update = []
    for obj in SubjectSpark.objects.filter(uid__isnull=True).iterator(chunk_size=500):
        obj.uid = uuid.uuid4()
        to_update.append(obj)
        if len(to_update) >= 500:
            SubjectSpark.objects.bulk_update(to_update, ["uid"])
            to_update = []
    if to_update:
        SubjectSpark.objects.bulk_update(to_update, ["uid"])


class Migration(migrations.Migration):

    dependencies = [
        ("sparks", "0003_alter_subjectspark_options_subjectspark_note_type_and_more"),
        ("cartridges", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="subjectspark",
            name="uid",
            field=models.UUIDField(null=True, editable=False, verbose_name="全局稳定标识"),
        ),
        migrations.AddField(
            model_name="subjectspark",
            name="forked_from_release",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="forked_notes",
                to="cartridges.cartridgerelease",
                verbose_name="复刻来源卡带版本",
            ),
        ),
        migrations.AddField(
            model_name="subjectspark",
            name="forked_from_uid",
            field=models.UUIDField(blank=True, db_index=True, null=True, verbose_name="复刻来源 UID"),
        ),
        migrations.RunPython(populate_spark_uids, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="subjectspark",
            name="uid",
            field=models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, unique=True, verbose_name="全局稳定标识"),
        ),
    ]
