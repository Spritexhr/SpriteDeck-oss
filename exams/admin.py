# -*- coding: utf-8 -*-
"""
exams 管理后台兼容层
各个模型的 ModelAdmin 已解耦并注册于对应的 apps.* 子应用内：
- apps.curriculum.admin: SubjectAdmin, ChapterAdmin, KnowledgePointAdmin
- apps.questions.admin: ExamQuestionAdmin
- apps.mistakes.admin: MistakeRecordAdmin
- apps.study_logs.admin: StudyDailyLogAdmin
- apps.sparks.admin: SubjectSparkAdmin
"""

# 此处无需重复注册，各子应用在其自身的 admin.py 中注册
