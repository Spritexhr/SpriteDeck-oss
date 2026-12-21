# -*- coding: utf-8 -*-
from django.urls import path
from . import views

urlpatterns = [
    path('knowledge-tree/', views.api_knowledge_tree, name='api_knowledge_tree'),
    path('knowledge-points/<int:kp_id>/', views.api_get_knowledge_point_detail, name='api_get_knowledge_point_detail'),
    path('knowledge-points/', views.api_list_knowledge_points, name='api_list_knowledge_points'),
]
