# Generated for ExamQuestion.is_active

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("questions", "0004_alter_examquestion_question_type"),
    ]

    operations = [
        migrations.AddField(
            model_name="examquestion",
            name="is_active",
            field=models.BooleanField(
                db_index=True,
                default=True,
                help_text="停用后仍保留记录与错题外键。学员列表、导出和考频默认不统计停用题。",
                verbose_name="在用",
            ),
        ),
    ]
