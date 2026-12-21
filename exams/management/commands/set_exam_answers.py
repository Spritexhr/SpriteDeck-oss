# -*- coding: utf-8 -*-
"""只更新真题答案、解析和陷阱，不改题干、切图和题号。"""
import json
import os
import sys

from django.core.management.base import BaseCommand

from exams.services.db_backup import backup_default_sqlite
from exams.services.exam_intake_service import set_exam_answers


class Command(BaseCommand):
    help = "按这一张卷、题型、题号更新答案。命中不是恰好一道在用题时拒绝。"

    def add_arguments(self, parser):
        parser.add_argument("--subject", type=str, required=True, help="科目名称")
        parser.add_argument("--year", type=int, help="年份。政治真题的卷次就是年份。")
        parser.add_argument("--paper-category", type=str, help="试卷类别，如 政治真题、2027肖秀荣8套模拟卷")
        parser.add_argument("--paper-sequence", type=str, help="卷次。肖8填第一套到第八套。")
        parser.add_argument("--question-number", type=str, help="题号")
        parser.add_argument("--question-type", type=str, help="题型。同一题号有多道题时必须给出。")
        parser.add_argument("--question-id", type=int, help="直接按题目 ID 更新")
        parser.add_argument("--answer", type=str, help="参考答案")
        parser.add_argument("--analysis", type=str, help="解析")
        parser.add_argument("--trap-analysis", type=str, help="易错陷阱")
        parser.add_argument("--file", type=str, help="批量 JSON 文件，元素含 question_number 与答案字段")

    def handle(self, *args, **options):
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")

        answers = None
        file_path = options.get("file")
        if file_path:
            if not os.path.exists(file_path):
                self.stderr.write(self.style.ERROR(f"❌ 找不到答案文件: {file_path}"))
                sys.exit(1)
            with open(file_path, "r", encoding="utf-8") as handle:
                answers = json.load(handle)

        try:
            backup_default_sqlite()
            result = set_exam_answers(
                subject_name=options.get("subject"),
                year=options.get("year"),
                paper_category=options.get("paper_category"),
                paper_sequence=options.get("paper_sequence"),
                question_number=options.get("question_number"),
                question_type=options.get("question_type"),
                question_id=options.get("question_id"),
                answer=options.get("answer"),
                analysis=options.get("analysis"),
                trap_analysis=options.get("trap_analysis"),
                answers=answers,
            )
        except Exception as exc:
            self.stderr.write(self.style.ERROR(f"❌ 答案更新失败: {exc}"))
            sys.exit(1)

        self.stdout.write(self.style.SUCCESS(json.dumps(result, ensure_ascii=False)))
