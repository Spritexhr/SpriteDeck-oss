# -*- coding: utf-8 -*-
"""
覆写内置 createsuperuser 命令：
在 SINGLE_USER_MODE=True 且已达到 MAX_USERS 上限时拦截创建额外账号。
"""
from django.contrib.auth.management.commands.createsuperuser import (
    Command as DjangoCreateSuperUserCommand,
)
from django.core.management.base import CommandError

from apps.common.services.single_user_service import can_create_more_users


class Command(DjangoCreateSuperUserCommand):
    def handle(self, *args, **options):
        allowed, reason = can_create_more_users()
        if not allowed:
            raise CommandError(reason)
        return super().handle(*args, **options)
