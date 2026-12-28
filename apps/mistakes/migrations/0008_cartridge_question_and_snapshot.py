# -*- coding: utf-8 -*-
"""
mistakes 增加卡带快照题目外键与保底快照 JSON 字段。
"""
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("mistakes", "0007_alter_mistakerecord_source"),
        ("cartridges", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="mistakerecord",
            name="cartridge_question",
            field=models.ForeignKey(
                blank=True,
                help_text="错题来自已插卡带时记录其快照外键；拔卡或卸载卡带后仍可通过 question_snapshot 完整读取",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="mistakes",
                to="cartridges.cartridgereleasequestion",
                verbose_name="关联卡带快照题目",
            ),
        ),
        migrations.AddField(
            model_name="mistakerecord",
            name="question_snapshot",
            field=models.JSONField(
                blank=True,
                default=dict,
                help_text="保存卡带原题题干、选项、小问、参考答案、解析、图片路径与来源卡带信息，拔卡永久保底不断链",
                verbose_name="卡带原题保底快照",
            ),
        ),
    ]
