# -*- coding: utf-8 -*-
"""
移除已废弃的 Subject.managed_by 教研授权多对多字段。
系统已精简为超级管理员 / 普通用户二元模型，学科归属统一由 Subject.owner 决定。
"""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("curriculum", "0007_ugc_owner_uid_and_fork_fields"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="subject",
            name="managed_by",
        ),
    ]
