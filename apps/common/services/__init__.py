# -*- coding: utf-8 -*-
from .group_service import (
    ROLE_GROUPS,
    setup_all_groups,
    assign_user_to_group,
    get_groups_summary,
    normalize_group_key,
)

__all__ = [
    "ROLE_GROUPS",
    "setup_all_groups",
    "assign_user_to_group",
    "get_groups_summary",
    "normalize_group_key",
]
