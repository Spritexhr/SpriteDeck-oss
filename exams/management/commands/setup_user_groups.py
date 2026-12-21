# -*- coding: utf-8 -*-
"""
向后兼容集中入口：setup_user_groups 管理命令
"""
from apps.common.management.commands.setup_user_groups import Command

__all__ = ["Command"]
