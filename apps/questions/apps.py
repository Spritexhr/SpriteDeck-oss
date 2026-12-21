# -*- coding: utf-8 -*-
from django.apps import AppConfig

class QuestionsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.questions'
    verbose_name = '真题与考题库'

    def ready(self):
        from .signals import register_exam_question_signals
        register_exam_question_signals()
