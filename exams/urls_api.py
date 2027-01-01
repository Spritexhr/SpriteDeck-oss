from django.urls import include, path
from exams import views_api

urlpatterns = [
    # 系统健康检查 (无需认证，用于 Docker 探活)
    path('health/', views_api.api_health, name='api_health'),

    # 用户认证体系 (与 Django 后台账号一致)
    path('auth/status/', views_api.api_auth_status, name='api_auth_status'),
    path('auth/setup/', views_api.api_auth_setup, name='api_auth_setup'),
    path('auth/login/', views_api.api_auth_login, name='api_auth_login'),
    path('auth/register/', views_api.api_auth_register, name='api_auth_register'),
    path('auth/logout/', views_api.api_auth_logout, name='api_auth_logout'),
    path('auth/me/', views_api.api_auth_me, name='api_auth_me'),
    path('auth/mcp-token/', views_api.api_auth_mcp_token, name='api_auth_mcp_token'),
    path('auth/admin-sso-ticket/', views_api.api_create_admin_sso_ticket, name='api_create_admin_sso_ticket'),

    # 卡带系统（发版、插拔、分享口令、复刻）
    path('cartridges/', include('apps.cartridges.urls')),

    # 动态元数据与选项
    path('meta/', views_api.api_get_meta, name='api_get_meta'),

    # 仪表盘统计
    path('dashboard/stats/', views_api.api_dashboard_stats, name='api_dashboard_stats'),

    # 考研目标倒计时与周数进度
    path('countdown/', views_api.api_get_countdown, name='api_get_countdown'),

    # 考题库（具体路径置于动态 <int:q_id> 之前）
    path('questions/', views_api.api_list_questions, name='api_list_questions'),
    path('questions/crq-<int:crq_id>/', views_api.api_get_cartridge_question_detail, name='api_get_cartridge_question_detail'),
    path('questions/manage/', views_api.api_manage_questions, name='api_manage_questions_create'),
    path('questions/manage/<int:q_id>/', views_api.api_manage_questions, name='api_manage_questions_detail'),
    path('questions/<int:q_id>/', views_api.api_get_question_detail, name='api_get_question_detail'),

    # 私有试卷类别与试卷管理
    path('paper-categories/', views_api.api_manage_paper_categories, name='api_manage_paper_categories'),
    path('paper-categories/<int:cat_id>/', views_api.api_manage_paper_categories, name='api_manage_paper_category_detail'),
    path('papers/', views_api.api_manage_papers, name='api_manage_papers'),
    path('papers/<int:paper_id>/', views_api.api_manage_papers, name='api_manage_paper_detail'),

    # 错题本与错题来源（具体路径置于动态 <int:m_id> 之前）
    path('mistakes/', views_api.api_list_mistakes, name='api_list_mistakes'),
    path('mistakes/from-question/', views_api.api_create_mistake_from_question, name='api_create_mistake_from_question'),
    path('mistakes/sources/', views_api.api_list_mistake_sources, name='api_list_mistake_sources'),
    path('mistakes/sources/create/', views_api.api_create_mistake_source, name='api_create_mistake_source'),
    path('mistakes/sources/<int:s_id>/', views_api.api_manage_mistake_source, name='api_manage_mistake_source'),
    path('mistakes/intake/', views_api.api_intake_mistake, name='api_intake_mistake'),
    path('mistakes/<int:m_id>/', views_api.api_get_mistake_detail, name='api_get_mistake_detail'),
    path('mistakes/<int:m_id>/review/', views_api.api_review_mistake, name='api_review_mistake'),
    path('mistakes/<int:m_id>/toggle-star/', views_api.api_toggle_star_mistake, name='api_toggle_star_mistake'),
    path('mistakes/<int:m_id>/toggle-resolve/', views_api.api_toggle_resolve_mistake, name='api_toggle_resolve_mistake'),

    # 知识图谱、私有课程体系管理与考点
    path('knowledge-tree/', views_api.api_knowledge_tree, name='api_knowledge_tree'),
    path('knowledge-points/', views_api.api_list_knowledge_points, name='api_list_knowledge_points'),
    path('knowledge-points/crk-<int:crk_id>/', views_api.api_get_cartridge_knowledge_point_detail, name='api_get_cartridge_knowledge_point_detail'),
    path('knowledge-points/manage/', views_api.api_manage_knowledge_points, name='api_manage_knowledge_points_create'),
    path('knowledge-points/manage/<int:kp_id>/', views_api.api_manage_knowledge_points, name='api_manage_knowledge_points_detail'),
    path('knowledge-points/<int:kp_id>/', views_api.api_get_knowledge_point_detail, name='api_get_knowledge_point_detail'),
    path('subjects/', views_api.api_manage_subjects, name='api_manage_subjects'),
    path('subjects/<int:s_id>/', views_api.api_manage_subjects, name='api_manage_subject_detail'),
    path('chapters/', views_api.api_manage_chapters, name='api_manage_chapters'),
    path('chapters/<int:c_id>/', views_api.api_manage_chapters, name='api_manage_chapter_detail'),

    # 交互式学科思维导图与错题脉络（使用 str:map_id 以统一拦截 crm- / system- 只读导图）
    path('mindmap/list/', views_api.api_mindmap_list, name='api_mindmap_list'),
    path('mindmap/create/', views_api.api_mindmap_create, name='api_mindmap_create'),
    path('mindmap/tree/', views_api.api_mindmap_tree, name='api_mindmap_tree'),
    path('mindmap/<str:map_id>/save/', views_api.api_mindmap_save, name='api_mindmap_save'),
    path('mindmap/<str:map_id>/delete/', views_api.api_mindmap_delete, name='api_mindmap_delete'),
    path('mindmap/node-mistakes/', views_api.api_mindmap_node_mistakes, name='api_mindmap_node_mistakes'),
    path('mindmap/link-mistake/', views_api.api_mindmap_link_mistake, name='api_mindmap_link_mistake'),
    path('mindmap/candidate-mistakes/', views_api.api_mindmap_candidate_mistakes, name='api_mindmap_candidate_mistakes'),

    # 学习日记
    path('daily-logs/', views_api.api_list_daily_logs, name='api_list_daily_logs'),
    path('daily-logs/save/', views_api.api_save_daily_log, name='api_save_daily_log'),
    path('daily-logs/stats/', views_api.api_study_time_stats, name='api_study_time_stats'),

    # 番茄钟专注上报 (自动汇总进学习日记)
    path('pomodoro/subjects/', views_api.api_pomodoro_subjects, name='api_pomodoro_subjects'),
    path('pomodoro/sessions/', views_api.api_record_pomodoro_session, name='api_record_pomodoro_session'),
    path('pomodoro/today/', views_api.api_pomodoro_day, name='api_pomodoro_day'),

    # 学科笔记 / Spark 灵感
    path('sparks/', views_api.api_list_sparks, name='api_list_sparks'),
    path('sparks/create/', views_api.api_create_spark, name='api_create_spark'),
    path('sparks/save/', views_api.api_create_spark, name='api_save_spark'),
    path('sparks/<int:spark_id>/delete/', views_api.api_delete_spark, name='api_delete_spark'),
    path('sparks/mistake-brief/', views_api.api_get_mistake_brief, name='api_get_mistake_brief'),

    # 跨模块全局极速搜索
    path('search/global/', views_api.api_global_search, name='api_global_search'),
]
