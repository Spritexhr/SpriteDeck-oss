# -*- coding: utf-8 -*-
"""给学员补上试卷与试卷类别的查看权限。不授予新增、修改或删除。"""

from django.db import migrations

VIEW_MODELS = ("exampaper", "exampapercategory")
STUDENT_GROUPS = ("备考学员组", "教务观察员组")


def forwards(apps, schema_editor):
    Permission = apps.get_model("auth", "Permission")
    Group = apps.get_model("auth", "Group")
    ContentType = apps.get_model("contenttypes", "ContentType")

    perms = []
    for model_name in VIEW_MODELS:
        content_type = ContentType.objects.filter(app_label="questions", model=model_name).first()
        if content_type is None:
            continue
        perm = Permission.objects.filter(
            content_type=content_type,
            codename=f"view_{model_name}",
        ).first()
        if perm is not None:
            perms.append(perm)
    if not perms:
        return

    for name in STUDENT_GROUPS:
        group = Group.objects.filter(name=name).first()
        if group is not None:
            group.permissions.add(*perms)


def backwards(apps, schema_editor):
    Permission = apps.get_model("auth", "Permission")
    Group = apps.get_model("auth", "Group")
    ContentType = apps.get_model("contenttypes", "ContentType")

    perms = []
    for model_name in VIEW_MODELS:
        content_type = ContentType.objects.filter(app_label="questions", model=model_name).first()
        if content_type is None:
            continue
        perm = Permission.objects.filter(
            content_type=content_type,
            codename=f"view_{model_name}",
        ).first()
        if perm is not None:
            perms.append(perm)
    if not perms:
        return

    for name in STUDENT_GROUPS:
        group = Group.objects.filter(name=name).first()
        if group is not None:
            group.permissions.remove(*perms)


class Migration(migrations.Migration):

    dependencies = [
        ("questions", "0008_assign_subject_real_papers"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
