# -*- coding: utf-8 -*-
"""
Django 管理命令：清理历史废弃用户组并审计二元用户角色 (setup_user_groups)

系统已精简为二元角色模型（超级管理员 / 普通用户），无需再给用户分配三角色用户组。
用法示例：
  1. 清理历史废弃用户组并查看当前二元角色分布：
     python manage.py setup_user_groups
  2. 查看剩余用户组（通常为空）与角色统计：
     python manage.py setup_user_groups --list
  3. 仅开启指定用户的后台登录状态 (is_staff)：
     python manage.py setup_user_groups --assign <username> --group user
"""
from django.core.management.base import BaseCommand

from apps.common.services.group_service import (
    assign_user_to_group,
    cleanup_legacy_groups,
    get_binary_role_stats,
    get_groups_summary,
)


class Command(BaseCommand):
    help = "清理历史废弃的三角色用户组，并展示管理员/普通用户二元角色状态"

    def add_arguments(self, parser):
        parser.add_argument(
            "--list",
            action="store_true",
            help="展示当前二元角色统计及残留用户组清单",
        )
        parser.add_argument(
            "--assign",
            type=str,
            metavar="USERNAME",
            help="指定用户名（仅在需要时开启 is_staff，不再写入历史用户组）",
        )
        parser.add_argument(
            "--group",
            type=str,
            metavar="GROUP",
            default="user",
            help="兼容参数，历史角色均视为普通用户 ('user')",
        )
        parser.add_argument(
            "--no-staff",
            action="store_true",
            help="不自动设置 is_staff=True",
        )

    def handle(self, *args, **options):
        if options["list"]:
            stats = get_binary_role_stats()
            self.stdout.write(self.style.MIGRATE_HEADING("🔍 当前系统二元角色统计："))
            self.stdout.write(
                f"  总用户数: {stats['total_users']} 人 "
                f"(活跃: {stats['active_users']} / 超级管理员: {stats['superusers']} / 普通用户: {stats['normal_users']})"
            )
            summaries = get_groups_summary()
            if summaries:
                self.stdout.write(self.style.WARNING("  仍存在的 Django 用户组："))
                for g in summaries:
                    self.stdout.write(f"    - [{g['id']}] {g['name']} (成员 {g['member_count']} 人)")
            else:
                self.stdout.write(self.style.SUCCESS("  ✅ 无残留废弃用户组"))
            return

        if options["assign"]:
            username = options["assign"].strip()
            group_key = (options.get("group") or "user").strip()
            set_staff = not options["no_staff"]
            success, msg = assign_user_to_group(username, group_key, set_staff=set_staff)
            if success:
                self.stdout.write(self.style.SUCCESS(f"✅ {msg}"))
            else:
                self.stderr.write(self.style.ERROR(f"❌ {msg}"))
            return

        self.stdout.write(self.style.MIGRATE_HEADING("🧹 正在清理历史废弃的三角色用户组..."))
        cleaned = cleanup_legacy_groups()
        if cleaned["removed_count"]:
            self.stdout.write(
                self.style.SUCCESS(
                    f"✅ 已清理 {cleaned['removed_count']} 个废弃用户组: {', '.join(cleaned['removed_names'])}"
                )
            )
        else:
            self.stdout.write(self.style.SUCCESS("✅ 无需清理，未发现历史废弃用户组。"))

        stats = get_binary_role_stats()
        self.stdout.write(
            f"\n当前角色分布：超级管理员 {stats['superusers']} 人 / 普通用户 {stats['normal_users']} 人"
            f"（普通用户零用户组即可使用全部个人业务与卡带功能）。"
        )
