# -*- coding: utf-8 -*-
from django.urls import path
from . import views

urlpatterns = [
    path('sparks/', views.api_list_sparks, name='api_list_sparks'),
    path('sparks/create/', views.api_create_spark, name='api_create_spark'),
    path('sparks/save/', views.api_create_spark, name='api_save_spark'),
    path('sparks/<int:spark_id>/delete/', views.api_delete_spark, name='api_delete_spark'),
    path('sparks/mistake-brief/', views.api_get_mistake_brief, name='api_get_mistake_brief'),
]
