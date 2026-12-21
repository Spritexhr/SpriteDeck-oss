# -*- coding: utf-8 -*-
"""
exams/services/mindmap_service.py
向后兼容转发层，引用 apps.curriculum.services.mindmap_service
"""
from apps.curriculum.services.mindmap_service import (
    build_subject_default_tree,
    compact_tree_node,
    create_mindmap,
    delete_mindmap,
    find_node_by_id_or_text,
    get_mindmap_detail,
    get_mindmap_list,
    get_mistake_summary,
    get_node_mistakes,
    hydrate_custom_tree,
    link_mistake_to_kp,
    save_mindmap,
)

__all__ = [
    "build_subject_default_tree",
    "compact_tree_node",
    "create_mindmap",
    "delete_mindmap",
    "find_node_by_id_or_text",
    "get_mindmap_detail",
    "get_mindmap_list",
    "get_mistake_summary",
    "get_node_mistakes",
    "hydrate_custom_tree",
    "link_mistake_to_kp",
    "save_mindmap",
]
