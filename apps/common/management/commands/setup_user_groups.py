# -*- coding: utf-8 -*-
"""
Django 管理命令：一键初始化配置用户组与 RBAC 权限 (setup_user_groups)
用法示例：
  1. 初始化或同步所有系统预设用户组权限：
     python manage.py setup_user_groups
  2. 查看系统当前所有用户组及其权限与成员：
     python manage.py setup_user_groups --list
  3. 将用户加入指定用户组：
     python manage.py setup_user_groups --assign <username> --group students
     python manage.py setup_user_groups --assign <username> --group 学科教研组
"""
from django.core.management.base import BaseCommand
from apps.common.services.group_service import (
    ROLE_GROUPS,
    setup_all_groups,
    assign_user_to_group,
    get_groups_summary,
)


class Command(BaseCommand):
    help = "一键初始化与配置系统用户组与 RBAC 权限体系"

    def add_arguments(self, parser):
        parser.add_argument(
            "--list",
            action="store_true",
            help="列出当前系统所有用户组及其分配的权限与成员清单",
        )
        parser.add_argument(
            "--assign",
            type=str,
            metavar="USERNAME",
            help="指定要分配权限组的用户名",
        )
        parser.add_argument(
            "--group",
            type=str,
            metavar="GROUP",
            help="目标用户组名称或代码 (如: students, curriculum_editors, observers)",
        )
        parser.add_argument(
            "--no-staff",
            action="store_true",
            help="分配用户组时不自动授予 is_staff 权限 (默认会自动赋予 is_staff=True 以便访问后台)",
        )

    def handle(self, *args, **options):
        # 1. 查看概览列表模式
        if options["list"]:
            self.stdout.write(self.style.MIGRATE_HEADING("🔍 当前系统用户组及成员统计："))
            summaries = get_groups_summary()
            for g in summaries:
                self.stdout.write(
                    f"  👥 [{g['id']}] {self.style.SUCCESS(g['name'])} "
                    f"- 权限项: {g['permission_count']} 条, 成员数: {g['member_count']} 人"
                )
                if g["members"]:
                    self.stdout.write(f"     成员名单: {', '.join(g['members'])}")
                else:
                    self.stdout.write(self.style.WARNING("     成员名单: (暂无成员)"))
            return

        # 2. 分配用户至用户组模式
        if options["assign"]:
            username = options["assign"].strip()
            group_key = (options.get("group") or "").strip()
            if not group_key:
                self.stderr.write(self.style.ERROR("错误: 使用 --assign 时必须同时指定 --group <组名或代码>！"))
                return

            set_staff = not options["no_staff"]
            success, msg = assign_user_to_group(username, group_key, set_staff=set_staff)
            if success:
                self.stdout.write(self.style.SUCCESS(f"✅ {msg}"))
            else:
                self.stderr.write(self.style.ERROR(f"❌ {msg}"))
            return

        # 3. 默认模式：初始化/同步全量预设用户组权限
        self.stdout.write(self.style.MIGRATE_HEADING("🚀 开始初始化/同步系统预设用户组及权限..."))
        results = setup_all_groups()

        for res in results:
            status_text = "✨ [新增]" if res["created"] else "🔄 [更新]"
            self.stdout.write(
                f"{status_text} 用户组: {self.style.SUCCESS(res['name'])} ({res['code']})\n"
                f"   说明: {res['description']}\n"
                f"   已关联模型权限: {res['assigned_permissions_count']} 项\n"
                f"   现有组内成员数: {res['member_count']} 人"
            )
            if res["missing_permissions"]:
                self.stdout.write(
                    self.style.WARNING(f"   ⚠️ 未找到的权限项: {res['missing_permissions']}")
                )

        self.stdout.write(self.style.SUCCESS("\n🎉 用户组及权限体系同步完成！管理员可在 Django 后台便捷分配。"))
