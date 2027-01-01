# -*- coding: utf-8 -*-
"""
exams 向后兼容 API 视图层
所有 API 视图与序列化方法已模块化拆分至 apps.* 命名空间：
- apps.common.views: api_get_meta, api_dashboard_stats, api_global_search
- apps.curriculum.views: api_knowledge_tree, api_get_knowledge_point_detail, api_get_cartridge_knowledge_point_detail, api_list_knowledge_points, api_manage_subjects, api_manage_chapters, api_manage_knowledge_points
- apps.questions.views: _serialize_question, _serialize_cartridge_question, api_list_questions, api_get_question_detail, api_get_cartridge_question_detail, api_manage_paper_categories, api_manage_papers, api_manage_questions
- apps.mistakes.views: _serialize_mistake, api_list_mistakes, api_get_mistake_detail, api_create_mistake_from_question, api_review_mistake, api_toggle_star_mistake, api_toggle_resolve_mistake, api_intake_mistake
- apps.study_logs.views: _serialize_daily_log, api_list_daily_logs, api_save_daily_log, api_study_time_stats, api_record_pomodoro_session, api_pomodoro_day
- apps.sparks.views: _serialize_spark, _serialize_cartridge_note, api_list_sparks, api_create_spark
"""

from apps.common.views import api_get_meta, api_dashboard_stats, api_global_search
from apps.common.views_auth import (
    api_auth_status,
    api_auth_setup,
    api_auth_login,
    api_auth_register,
    api_auth_logout,
    api_auth_me,
    api_auth_mcp_token,
    api_health,
    login_required_api,
)
from apps.common.views_sso import api_create_admin_sso_ticket
from apps.curriculum.views import (
    api_knowledge_tree,
    api_get_knowledge_point_detail,
    api_get_cartridge_knowledge_point_detail,
    api_list_knowledge_points,
    api_manage_subjects,
    api_manage_chapters,
    api_manage_knowledge_points,
)
from apps.questions.views import (
    _serialize_question,
    _serialize_cartridge_question,
    api_list_questions,
    api_get_question_detail,
    api_get_cartridge_question_detail,
    api_manage_paper_categories,
    api_manage_papers,
    api_manage_questions,
)
from apps.mistakes.views import (
    _serialize_mistake,
    api_list_mistakes,
    api_get_mistake_detail,
    api_create_mistake_from_question,
    api_review_mistake,
    api_toggle_star_mistake,
    api_toggle_resolve_mistake,
    api_intake_mistake,
    api_list_mistake_sources,
    api_create_mistake_source,
    api_manage_mistake_source,
)
from apps.curriculum.views_mindmap import (
    api_mindmap_list,
    api_mindmap_create,
    api_mindmap_tree,
    api_mindmap_save,
    api_mindmap_delete,
    api_mindmap_node_mistakes,
    api_mindmap_link_mistake,
    api_mindmap_candidate_mistakes,
)
from apps.study_logs.views import (
    _serialize_daily_log,
    api_list_daily_logs,
    api_save_daily_log,
    api_study_time_stats,
    api_pomodoro_subjects,
    api_record_pomodoro_session,
    api_pomodoro_day,
    api_get_countdown,
)
from apps.sparks.views import (
    _serialize_spark,
    _serialize_cartridge_note,
    api_list_sparks,
    api_create_spark,
    api_delete_spark,
    api_get_mistake_brief,
)

__all__ = [
    "api_auth_status",
    "api_auth_setup",
    "api_auth_login",
    "api_auth_register",
    "api_auth_logout",
    "api_auth_me",
    "api_auth_mcp_token",
    "api_create_admin_sso_ticket",
    "api_health",
    "login_required_api",
    "api_get_meta",
    "api_dashboard_stats",
    "api_get_countdown",
    "api_global_search",
    "api_knowledge_tree",
    "api_get_knowledge_point_detail",
    "api_get_cartridge_knowledge_point_detail",
    "api_list_knowledge_points",
    "api_manage_subjects",
    "api_manage_chapters",
    "api_manage_knowledge_points",
    "_serialize_question",
    "_serialize_cartridge_question",
    "api_list_questions",
    "api_get_question_detail",
    "api_get_cartridge_question_detail",
    "api_manage_paper_categories",
    "api_manage_papers",
    "api_manage_questions",
    "_serialize_mistake",
    "api_list_mistakes",
    "api_get_mistake_detail",
    "api_create_mistake_from_question",
    "api_review_mistake",
    "api_toggle_star_mistake",
    "api_toggle_resolve_mistake",
    "api_intake_mistake",
    "api_list_mistake_sources",
    "api_create_mistake_source",
    "api_manage_mistake_source",
    "_serialize_daily_log",
    "api_list_daily_logs",
    "api_save_daily_log",
    "api_study_time_stats",
    "api_pomodoro_subjects",
    "api_record_pomodoro_session",
    "api_pomodoro_day",
    "_serialize_spark",
    "_serialize_cartridge_note",
    "api_list_sparks",
    "api_create_spark",
    "api_delete_spark",
    "api_get_mistake_brief",
    "api_mindmap_list",
    "api_mindmap_create",
    "api_mindmap_tree",
    "api_mindmap_save",
    "api_mindmap_delete",
    "api_mindmap_node_mistakes",
    "api_mindmap_link_mistake",
    "api_mindmap_candidate_mistakes",
]
