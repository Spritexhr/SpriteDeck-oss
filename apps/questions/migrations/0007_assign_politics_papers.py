# -*- coding: utf-8 -*-
"""把已有考研政治题目挂到试卷类别上。不改主键，不改 year。"""

from django.db import migrations


def forwards(apps, schema_editor):
    from apps.questions.paper_assignment import assign_politics_papers

    assign_politics_papers(
        apps.get_model("curriculum", "Subject"),
        apps.get_model("questions", "ExamQuestion"),
        apps.get_model("questions", "ExamPaperCategory"),
        apps.get_model("questions", "ExamPaper"),
    )


def backwards(apps, schema_editor):
    category_model = apps.get_model("questions", "ExamPaperCategory")
    category_model.objects.filter(name__in=["政治真题", "2027肖秀荣8套模拟卷"]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("questions", "0006_exam_paper_category"),
        ("curriculum", "0006_subjectquestiontype"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
