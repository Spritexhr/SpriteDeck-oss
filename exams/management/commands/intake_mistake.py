import json
import os
import sys
from django.core.management.base import BaseCommand
from exams.services.intake_service import intake_mistake


class Command(BaseCommand):
    help = "智能错题与真题录入命令行工具 (供 AGY 自动化调用)"

    def add_arguments(self, parser):
        parser.add_argument("--json", type=str, help="直接传入 JSON 字符串")
        parser.add_argument("--file", type=str, help="传入包含提取数据的 JSON 文件路径")
        parser.add_argument("--image", type=str, help="原题或错题截图图片路径 (可选)")
        parser.add_argument("--rotate", type=int, default=0, help="图像旋转角度 (90, 180, 270)")
        parser.add_argument(
            "--crop",
            nargs=4,
            type=float,
            help="裁剪坐标 left top right bottom (像素绝对值或 0~1 比例)",
        )
        parser.add_argument(
            "--with-exam",
            action="store_true",
            default=False,
            help="同时沉淀到真题库 (默认关闭，仅录入错题库)",
        )
        parser.add_argument(
            "--source-category",
            type=str,
            default="",
            help="错题来源分类 (如: 考研数学660、李林880、自命题等)",
        )
        parser.add_argument(
            "--mistake-only",
            action="store_true",
            default=True,
            help="仅录入错题本，不沉淀到真题库 (默认行为)",
        )

    def handle(self, *args, **options):
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")

        payload = {}
        json_str = options.get("json")
        file_path = options.get("file")
        image_path = options.get("image")
        rotate_val = options.get("rotate", 0)
        crop_val = options.get("crop")
        with_exam = options.get("with_exam", False)

        if file_path:
            if not os.path.exists(file_path):
                self.stderr.write(self.style.ERROR(f"文件不存在: {file_path}"))
                return
            with open(file_path, "r", encoding="utf-8") as f:
                payload = json.load(f)
        elif json_str:
            try:
                payload = json.loads(json_str)
            except json.JSONDecodeError as e:
                self.stderr.write(self.style.ERROR(f"JSON 解析错误: {e}"))
                return
        else:
            self.stderr.write(self.style.ERROR("必须提供 --json 或 --file 参数"))
            return

        # 如果 JSON 中包含 image_path，优先使用命令行参数指定的，否则使用 JSON 中的
        final_image = image_path or payload.get("image_path") or payload.get("image")
        source_cat = options.get("source_category")
        if source_cat:
            payload["source_category"] = source_cat

        # 默认为纯错题录入模式，除非显式指定 --with-exam 或 payload 中 dual_write 为 True
        dual_write = with_exam or bool(payload.get("dual_write", False)) or bool(payload.get("with_exam", False))

        try:
            res = intake_mistake(
                payload=payload,
                image_source=final_image,
                dual_write_exam=dual_write,
                rotation=rotate_val,
                crop_box=crop_val,
            )
            if not res.get("success"):
                self.stderr.write(self.style.ERROR(res.get("error") or "入库失败"))
                self.stdout.write(f"JSON_RESULT: {json.dumps(res, ensure_ascii=False)}")
                sys.exit(1)
            self.stdout.write(self.style.SUCCESS("=" * 60))
            self.stdout.write(self.style.SUCCESS(res["message"]))
            self.stdout.write(f"错题 ID: {res['mistake_id']}")
            if res.get("question_id"):
                self.stdout.write(f"关联真题 ID: {res['question_id']}")
            self.stdout.write(f"错题分类: {res.get('source_category', '默认')}")
            self.stdout.write(f"归属科目与章节: {res['subject']} -> {res['chapter']}")
            self.stdout.write(f"关联考点: {', '.join(res['knowledge_points'])}")
            self.stdout.write(f"错误根因: {res['error_reason']}")
            self.stdout.write(f"下次复习时间: {res['next_review_at']}")
            self.stdout.write(f"后台复盘直达: {res['admin_mistake_url']}")
            self.stdout.write(self.style.SUCCESS("=" * 60))

            # 同时也以纯 JSON 输出最后一行便于脚本解析
            self.stdout.write(f"JSON_RESULT: {json.dumps(res, ensure_ascii=False)}")
        except Exception as e:
            self.stderr.write(self.style.ERROR(f"入库失败: {str(e)}"))
            sys.exit(1)
