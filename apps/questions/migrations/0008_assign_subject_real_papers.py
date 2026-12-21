# -*- coding: utf-8 -*-
"""给其他科目尚未挂卷的在用真题补上真题类别。不改主键，不改 year，不重分已挂卷的政治题。"""

from django.db import migrations


def forwards(apps, schema_editor):
    from apps.questions.paper_assignment import assign_real_papers_by_year

    assign_real_papers_by_year(
        apps.get_model("curriculum", "Subject"),
        apps.get_model("questions", "ExamQuestion"),
        apps.get_model("questions", "ExamPaperCategory"),
        apps.get_model("questions", "ExamPaper"),
    )


def backwards(apps, schema_editor):
    """只撤掉这次为其他科目新建的真题类别。政治真题和肖8保留。"""
    from apps.questions.paper_assignment import (
        MOCK_CATEGORY_NAME,
        REAL_CATEGORY_NAME,
        is_workbook_subject_name,
        real_category_name,
    )

    subject_model = apps.get_model("curriculum", "Subject")
    category_model = apps.get_model("questions", "ExamPaperCategory")
    for subject in subject_model.objects.all():
        subject_name = subject.name or ""
        if is_workbook_subject_name(subject_name):
            continue
        category_name = real_category_name(subject_name)
        if category_name in {REAL_CATEGORY_NAME, MOCK_CATEGORY_NAME}:
            continue
        category_model.objects.filter(subject_id=subject.id, name=category_name).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("questions", "0007_assign_politics_papers"),
        ("curriculum", "0006_subjectquestiontype"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
