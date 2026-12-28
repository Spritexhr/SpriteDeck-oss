# -*- coding: utf-8 -*-
"""
清理历史废弃的三角色 Django 用户组（学科教研组、教务观察员组、备考学员组）。
仅移除 Group 记录及其多对多关系，不影响任何 User 账号与业务数据。
"""
from django.db import migrations

LEGACY_GROUP_NAMES = ("学科教研组", "教务观察员组", "备考学员组")


def cleanup_legacy_groups(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name__in=LEGACY_GROUP_NAMES).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("common", "0001_recycle_batch"),
        ("questions", "0009_student_paper_view"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(cleanup_legacy_groups, migrations.RunPython.noop),
    ]
