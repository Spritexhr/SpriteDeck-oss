# -*- coding: utf-8 -*-
from django.urls import path
from . import views

urlpatterns = [
    path('questions/', views.api_list_questions, name='api_list_questions'),
    path('questions/<int:q_id>/', views.api_get_question_detail, name='api_get_question_detail'),
]
