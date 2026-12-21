# -*- coding: utf-8 -*-
from django.urls import path
from . import views

urlpatterns = [
    path('mistakes/', views.api_list_mistakes, name='api_list_mistakes'),
    path('mistakes/sources/', views.api_list_mistake_sources, name='api_list_mistake_sources'),
    path('mistakes/sources/create/', views.api_create_mistake_source, name='api_create_mistake_source'),
    path('mistakes/sources/<int:s_id>/', views.api_manage_mistake_source, name='api_manage_mistake_source'),
    path('mistakes/<int:m_id>/', views.api_get_mistake_detail, name='api_get_mistake_detail'),
    path('mistakes/<int:m_id>/review/', views.api_review_mistake, name='api_review_mistake'),
    path('mistakes/<int:m_id>/toggle-star/', views.api_toggle_star_mistake, name='api_toggle_star_mistake'),
    path('mistakes/<int:m_id>/toggle-resolve/', views.api_toggle_resolve_mistake, name='api_toggle_resolve_mistake'),
    path('mistakes/intake/', views.api_intake_mistake, name='api_intake_mistake'),
]
