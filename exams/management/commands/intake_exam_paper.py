import os
import sys
import json
from django.core.management.base import BaseCommand
from exams.services.db_backup import backup_default_sqlite
from exams.services.exam_intake_service import CLEAR_OLD_MESSAGE, intake_exam_questions


class Command(BaseCommand):
    help = "考研真题批量数字化入库。默认按自然键更新，不删除旧题，不在运行时盲猜底图。"

    def add_arguments(self, parser):
        parser.add_argument("--json", type=str, help="直接传入 JSON 字符串")
        parser.add_argument("--file", type=str, help="传入包含提取题目列表的 JSON 文件路径")
        parser.add_argument("--year", type=int, help="目标真题考试年份 (如 2007)。政治真题的卷次就是这个年份。")
        parser.add_argument("--subject", type=str, default="化工原理", help="科目名称 (默认 化工原理)。练习册名不能填在这里。")
        parser.add_argument("--paper-category", type=str, help="试卷类别，如 政治真题、2027肖秀荣8套模拟卷")
        parser.add_argument("--paper-sequence", type=str, help="卷次。政治真题可省略并使用 --year；肖8填第一套到第八套。")
        parser.add_argument(
            "--clear-old",
            action="store_true",
            default=False,
            help="已废除。传入后命令直接失败，避免整年删题。",
        )
        parser.add_argument(
            "--sync-paper",
            action="store_true",
            default=False,
            help="声明本 JSON 是这一张卷的完整题单。这张卷里名单外的在用题标为停用，不删除，也不波及其他类别。",
        )
        parser.add_argument(
            "--crop",
            action="store_true",
            default=False,
            help="先按 question_box 切图。必须同时提供 --raw-dir，切图失败则不写数据库。",
        )
        parser.add_argument(
            "--raw-dir",
            type=str,
            help="本次切图唯一允许搜索的底图目录，必须由调用方显式给出。",
        )
        parser.add_argument(
            "--no-crop",
            action="store_true",
            default=False,
            help="兼容旧参数。现在默认就不切图。",
        )

    def handle(self, *args, **options):
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")

        if options.get("clear_old"):
            self.stderr.write(self.style.ERROR(f"❌ {CLEAR_OLD_MESSAGE}"))
            sys.exit(1)

        file_path = options.get("file")
        json_str = options.get("json")
        target_year = options.get("year")
        subject_name = options.get("subject", "化工原理")
        sync_paper = options.get("sync_paper", False)
        auto_crop = bool(options.get("crop")) and not options.get("no_crop")
        raw_dir = options.get("raw_dir")

        questions_data = []
        if file_path:
            if not os.path.exists(file_path):
                self.stderr.write(self.style.ERROR(f"❌ 找不到 JSON 文件: {file_path}"))
                return
            with open(file_path, "r", encoding="utf-8") as f:
                questions_data = json.load(f)
        elif json_str:
            try:
                questions_data = json.loads(json_str)
            except json.JSONDecodeError as e:
                self.stderr.write(self.style.ERROR(f"❌ JSON 解析错误: {e}"))
                return
        else:
            self.stderr.write(self.style.ERROR("❌ 必须提供 --file 或 --json 参数"))
            return

        if isinstance(questions_data, dict):
            questions_data = [questions_data]

        try:
            backup_default_sqlite()
            res = intake_exam_questions(
                questions_list=questions_data,
                target_year=target_year,
                subject_name=subject_name,
                auto_crop=auto_crop,
                clear_old=False,
                raw_dir=raw_dir,
                sync_paper=sync_paper,
                paper_category=options.get("paper_category"),
                paper_sequence=options.get("paper_sequence"),
            )

            self.stdout.write(self.style.SUCCESS("=" * 60))
            self.stdout.write(self.style.SUCCESS(f"🎉 成功录入/更新 {res.get('year')} 年《{subject_name}》真题！"))
            self.stdout.write(f"✅ 新建 {res['created_count']} 道，更新 {res.get('updated_count', 0)} 道")
            if res.get("retired_count"):
                self.stdout.write(f"⏸ 完整卷同步：停用缺席题 {res['retired_count']} 道（未删除）")
            self.stdout.write(f"📊 当前数据库中在用题目: {res['total_questions_in_db']} 道")
            self.stdout.write(f"🌐 Django Admin 真题库直达: /admin/exams/examquestion/?year={res.get('year', '')}")
            self.stdout.write(self.style.SUCCESS("=" * 60))
            self.stdout.write(f"JSON_RESULT: {json.dumps(res, ensure_ascii=False)}")
        except Exception as e:
            self.stderr.write(self.style.ERROR(f"❌ 入库失败: {str(e)}"))
            sys.exit(1)
