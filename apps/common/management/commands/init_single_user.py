# -*- coding: utf-8 -*-
"""
单用户模式唯一所有者账号幂等初始化命令。

用法：
  1. 环境变量模式（容器启动 entrypoint 使用）：
     INIT_ADMIN_USERNAME=owner INIT_ADMIN_PASSWORD='...' python manage.py init_single_user --from-env
  2. 显式命令行模式：
     python manage.py init_single_user --username owner --password '...' --email owner@example.com
"""
import getpass
import os
import sys

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.common.services.single_user_service import (
    can_create_more_users,
    create_initial_owner,
    needs_initial_setup,
)


class Command(BaseCommand):
    help = "幂等初始化单用户模式唯一所有者账号（支持 --from-env 或 CLI 参数）"

    def add_arguments(self, parser):
        parser.add_argument("--username", type=str, default="", help="唯一所有者用户名")
        parser.add_argument("--password", type=str, default="", help="唯一所有者登录密码")
        parser.add_argument("--email", type=str, default="", help="可选邮箱地址")
        parser.add_argument(
            "--from-env",
            action="store_true",
            help="从 INIT_ADMIN_USERNAME / INIT_ADMIN_PASSWORD / INIT_ADMIN_EMAIL 环境变量读取",
        )
        parser.add_argument(
            "--if-not-exists",
            action="store_true",
            help="若数据库已存在账号则静默跳过（退出码 0）",
        )

    def handle(self, *args, **options):
        User = get_user_model()
        from_env = bool(options.get("from_env"))
        if_not_exists = bool(options.get("if_not_exists"))

        if from_env:
            if not needs_initial_setup():
                self.stdout.write("ℹ️ 系统已存在账号，跳过 INIT_ADMIN_* 自动初始化。")
                return
            username = os.environ.get("INIT_ADMIN_USERNAME", "").strip()
            password = os.environ.get("INIT_ADMIN_PASSWORD", "")
            email = os.environ.get("INIT_ADMIN_EMAIL", "").strip()
            if not username or not password:
                self.stdout.write(
                    "ℹ️ 未检测到完整的 INIT_ADMIN_USERNAME / INIT_ADMIN_PASSWORD，未创建默认账号。\n"
                    "   请首次打开 Web 页面 (/login) 完成初始化，或执行：\n"
                    "   python manage.py init_single_user --username <name> --password <strong-password>"
                )
                return
        else:
            if not needs_initial_setup():
                if if_not_exists:
                    self.stdout.write("ℹ️ 系统已完成初始化，跳过重复创建。")
                    return
                allowed, reason = can_create_more_users()
                if not allowed:
                    raise CommandError(reason)
                raise CommandError("系统已存在账号；如需在多用户模式下新增账号，请使用 createsuperuser。")

            username = (options.get("username") or "").strip()
            password = options.get("password") or ""
            email = (options.get("email") or "").strip()

            if not username and sys.stdin.isatty():
                username = input("请输入唯一所有者用户名: ").strip()
            if not password and sys.stdin.isatty():
                password = getpass.getpass("请输入登录密码: ")
                confirm = getpass.getpass("请再次输入密码确认: ")
                if password != confirm:
                    raise CommandError("两次输入的密码不一致。")

            if not username or not password:
                raise CommandError("必须提供 --username 和 --password（或使用 --from-env）。")

        try:
            owner = create_initial_owner(username=username, password=password, email=email)
        except ValidationError as exc:
            raise CommandError("密码校验未通过: " + "；".join(exc.messages)) from exc
        except ValueError as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(
            self.style.SUCCESS(
                f"✅ 已初始化唯一所有者账号: {owner.username} (is_superuser={owner.is_superuser}, total_users={User.objects.count()})"
            )
        )
