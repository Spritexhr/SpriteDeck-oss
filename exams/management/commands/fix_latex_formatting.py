# -*- coding: utf-8 -*-
"""
Django 管理命令：全库 LaTeX 公式排版健康扫描与自动化修复工具
Usage:
    python manage.py fix_latex_formatting [--dry-run]
"""
from django.core.management.base import BaseCommand
from exams.models import ExamQuestion, MistakeRecord


class Command(BaseCommand):
    help = "扫描并修复全库题目与错题中的 LaTeX 格式异常 (如控制字符 \\f、未成对美元符号等)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="仅执行扫描与报告，不真正修改数据库",
        )

    def handle(self, *args, **options):
        dry_run = options.get("dry_run", False)
        self.stdout.write(self.style.NOTICE("🔍 开始扫描全库 LaTeX 公式排版质量..."))
        if dry_run:
            self.stdout.write(self.style.WARNING("⚠️ 当前为 Dry-run 模拟模式，将不会执行保存修改。"))

        # 1. 扫描与修复 MistakeRecord
        mistakes = MistakeRecord.objects.all()
        mistake_fixed_count = 0
        mistake_issues_count = 0

        for m in mistakes:
            changed = False
            for field_name in ["custom_content", "custom_answer", "my_mistake_detail", "takeaway_notes"]:
                val = getattr(m, field_name) or ""
                if not val:
                    continue
                # 检测与修复 \x0c
                if "\x0c" in val:
                    mistake_issues_count += 1
                    self.stdout.write(
                        self.style.WARNING(f"  [MistakeRecord #{m.id}] 字段 {field_name} 包含换页符 (\\x0c)，执行自动修复...")
                    )
                    val = val.replace("\x0c", "\\f")
                    setattr(m, field_name, val)
                    changed = True

            if changed:
                if not dry_run:
                    m.save()
                    mistake_fixed_count += 1

        # 2. 扫描与修复 ExamQuestion
        questions = ExamQuestion.objects.all()
        question_fixed_count = 0
        question_issues_count = 0

        import re

        for q in questions:
            changed = False
            for field_name in ["content", "answer", "analysis", "trap_analysis"]:
                val = getattr(q, field_name) or ""
                if not val:
                    continue
                orig_val = val
                if "\x0c" in val:
                    question_issues_count += 1
                    self.stdout.write(
                        self.style.WARNING(f"  [ExamQuestion #{q.id}] 字段 {field_name} 包含换页符 (\\x0c)，执行自动修复...")
                    )
                    val = val.replace("\x0c", "\\f")

                # 检测与修复末尾未转义的选择题答题括号（如 (\quad), （\quad）, (\qquad), （\qquad） 等）
                if re.search(r'[（(]\s*\\(?:quad|qquad)+\s*[）)]', val):
                    question_issues_count += 1
                    self.stdout.write(
                        self.style.WARNING(f"  [ExamQuestion #{q.id}] 字段 {field_name} 包含未转义选择题占位符 (\\quad/\\qquad)，规范化为标准答题括号...")
                    )
                    val = re.sub(r'(=|\s)\s*([（(]\s*\\(?:quad|qquad)+\s*[）)])\s*\$', r'\1$ （　　）', val)
                    val = re.sub(r'[（(]\s*\\(?:quad|qquad)+\s*[）)]', '（　　）', val)

                if val != orig_val:
                    setattr(q, field_name, val)
                    changed = True

            if changed:
                if not dry_run:
                    q.save()
                    question_fixed_count += 1

        self.stdout.write(self.style.SUCCESS("=" * 50))
        self.stdout.write(self.style.SUCCESS("✅ 全库扫描完成！"))
        self.stdout.write(f"  - 错题记录: 发现 {mistake_issues_count} 处异常，已修复 {mistake_fixed_count} 条记录")
        self.stdout.write(f"  - 真题记录: 发现 {question_issues_count} 处异常，已修复 {question_fixed_count} 条记录")
        self.stdout.write(self.style.SUCCESS("=" * 50))
