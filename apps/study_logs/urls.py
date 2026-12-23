# -*- coding: utf-8 -*-
from django.urls import path
from . import views

urlpatterns = [
    path('daily-logs/', views.api_list_daily_logs, name='api_list_daily_logs'),
    path('daily-logs/save/', views.api_save_daily_log, name='api_save_daily_log'),
    path('daily-logs/stats/', views.api_study_time_stats, name='api_study_time_stats'),
    path('pomodoro/subjects/', views.api_pomodoro_subjects, name='api_pomodoro_subjects'),
    path('pomodoro/sessions/', views.api_record_pomodoro_session, name='api_record_pomodoro_session'),
    path('pomodoro/today/', views.api_pomodoro_day, name='api_pomodoro_day'),
]
