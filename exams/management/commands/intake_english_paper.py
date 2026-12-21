# -*- coding: utf-8 -*-
"""
考研英语一真题试卷批量数字化入库管理命令
支持单年份录入与 2000–2025 全量 26 年一键全自动化入库
"""

import os
import sys
import json
from django.core.management.base import BaseCommand
from exams.services.db_backup import backup_default_sqlite
from exams.services.english_intake_service import (
    intake_english_paper,
    intake_all_english_papers,
    merge_cloze_questions_for_all_years,
)
from exams.services.exam_intake_service import CLEAR_OLD_MESSAGE


class Command(BaseCommand):
    help = "考研英语一（2000–2025）结构化真题批量数字化与排版入库命令"

    def add_arguments(self, parser):
        parser.add_argument(
            "--all",
            action="store_true",
            default=False,
            help="一键录入 2000–2025 全部 26 年真题试卷",
        )
        parser.add_argument(
            "--merge-cloze",
            action="store_true",
            default=False,
            help="一键将 2000–2025 全量完形填空小题目合并为单道大题并简化排版",
        )
        parser.add_argument(
            "--year",
            type=int,
            help="录入单一年份的真题试卷 (如 2010)",
        )
        parser.add_argument(
            "--dir",
            type=str,
            help="自定义源 Markdown 目录路径 (默认自动搜寻 data_extract/raw_data/考研英语试题MD)",
        )
        parser.add_argument(
            "--clear-old",
            action="store_true",
            default=False,
            help="已废除。传入后命令直接失败，避免整年删题。",
        )
        parser.add_argument(
            "--no-clear-old",
            action="store_true",
            default=False,
            help="兼容旧参数。现在默认就不删除。",
        )
        parser.add_argument(
            "--sync-paper",
            action="store_true",
            default=False,
            help="声明 Markdown 是该年完整卷。名单外的在用题标为停用，不删除。",
        )

    def handle(self, *args, **options):
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")

        is_all = options.get("all", False)
        is_merge_cloze = options.get("merge_cloze", False)
        target_year = options.get("year")
        raw_dir = options.get("dir")
        clear_old = options.get("clear_old", False)
        sync_paper = options.get("sync_paper", False)

        if not is_all and not target_year and not is_merge_cloze:
            self.stderr.write(self.style.ERROR("❌ 请指定 --all, --merge-cloze 或 --year <年份> 参数！"))
            sys.exit(1)
        if clear_old:
            self.stderr.write(self.style.ERROR(f"❌ {CLEAR_OLD_MESSAGE}"))
            sys.exit(1)

        try:
            backup_default_sqlite()
            if is_merge_cloze:
                self.stdout.write(self.style.NOTICE("🚀 开始合并 2000–2025 全量考研英语完形填空小题为单道大题..."))
                res = merge_cloze_questions_for_all_years(raw_dir=raw_dir)
                self.stdout.write(self.style.SUCCESS("=" * 65))
                self.stdout.write(self.style.SUCCESS(f"🎉 完形填空合并完成！覆盖 {res['years_count']} 个年份"))
                self.stdout.write(f"⏸ 停用旧完形碎片: {res.get('deleted_old_cloze', 0)} 道（未删除）")
                self.stdout.write(f"✅ 生成新合并大题: {res['created_new_cloze']} 道")
                self.stdout.write(f"📊 当前英语一题库总题量: {res['total_english_questions']} 道 (CLOZE 大题: {res['current_cloze_count']} 道)")
                self.stdout.write(self.style.SUCCESS("=" * 65))
                self.stdout.write(f"JSON_RESULT: {json.dumps(res, ensure_ascii=False)}")
                return
            elif is_all:
                self.stdout.write(self.style.NOTICE("🚀 开始执行考研英语一（2000–2025）全量 26 年真题数字化入库..."))
                res = intake_all_english_papers(raw_dir=raw_dir, clear_old=False, sync_paper=sync_paper)
                self.stdout.write(self.style.SUCCESS("=" * 65))
                self.stdout.write(self.style.SUCCESS(f"🎉 全量入库完成！成功录入 {res['years_count']} 个年份的试卷"))
                self.stdout.write(f"⏸ 停用缺席题: {res.get('total_retired', 0)} 道（未删除）")
                self.stdout.write(f"✅ 本次新建: {res['total_created']} 道题目")
                self.stdout.write(f"📊 当前英语一题库总题量: {res['total_questions_in_db']} 道")
                self.stdout.write(self.style.SUCCESS("=" * 65))
                self.stdout.write(f"JSON_RESULT: {json.dumps(res, ensure_ascii=False)}")
            else:
                self.stdout.write(self.style.NOTICE(f"🚀 开始录入 {target_year} 年考研英语一真题试卷..."))
                res = intake_english_paper(year=target_year, clear_old=False, sync_paper=sync_paper)
                self.stdout.write(self.style.SUCCESS("=" * 65))
                self.stdout.write(self.style.SUCCESS(f"🎉 成功录入 {target_year} 年考研英语一真题！"))
                if res.get("retired_count"):
                    self.stdout.write(f"⏸ 停用缺席题: {res['retired_count']} 道（未删除）")
                self.stdout.write(f"✅ 新建 {res['created_count']} 道，更新 {res.get('updated_count', 0)} 道")
                self.stdout.write(f"📊 数据库当前英语一总题数: {res['total_questions_in_db']} 道")
                self.stdout.write(f"🌐 Django Admin 快速筛选: /admin/exams/examquestion/?year={target_year}")
                self.stdout.write(self.style.SUCCESS("=" * 65))
                self.stdout.write(f"JSON_RESULT: {json.dumps(res, ensure_ascii=False)}")
        except Exception as e:
            self.stderr.write(self.style.ERROR(f"❌ 录入失败: {type(e).__name__}: {str(e)}"))
            import traceback
            traceback.print_exc()
            sys.exit(1)
