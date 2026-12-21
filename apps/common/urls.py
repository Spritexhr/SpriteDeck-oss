# -*- coding: utf-8 -*-
from django.urls import path
from . import views

urlpatterns = [
    path('meta/', views.api_get_meta, name='api_get_meta'),
    path('dashboard/stats/', views.api_dashboard_stats, name='api_dashboard_stats'),
    path('search/global/', views.api_global_search, name='api_global_search'),
]
