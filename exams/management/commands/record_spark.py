import json
import os
import sys
from django.core.management.base import BaseCommand
from django.db import transaction
from exams.models import SubjectSpark
from exams.services.intake_service import (
    resolve_or_create_subject,
    resolve_or_create_chapter,
    resolve_or_create_knowledge_points,
    save_image_from_source,
)


class Command(BaseCommand):
    help = "学科 Spark 灵感与思维火花录入管理工具 (供自动化与 CLI 快捷录入)"

    def add_arguments(self, parser):
        parser.add_argument("--json", type=str, help="直接传入 JSON 字符串")
        parser.add_argument("--file", type=str, help="包含灵感信息的 JSON 文件路径")
        parser.add_argument("--image", type=str, help="手写草图、图解或题目图片路径")
        parser.add_argument("--rotate", type=int, default=0, help="图像旋转角度 (90, 180, 270)")

    @transaction.atomic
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

        final_image = image_path or payload.get("image_path") or payload.get("image")
        final_rotation = rotate_val or payload.get("rotate", 0)

        subject_name = payload.get("subject_name") or payload.get("subject") or "考研数学2"
        chapter_name = payload.get("chapter_name") or payload.get("chapter") or "第二章 一元函数微分学"
        kp_names = payload.get("knowledge_points") or []

        subject = resolve_or_create_subject(subject_name)
        chapter = resolve_or_create_chapter(subject, chapter_name)
        matched_kps = resolve_or_create_knowledge_points(chapter, kp_names)

        # 图像处理与正向旋转
        image_file, img_filename = save_image_from_source(
            final_image,
            subfolder="sparks",
            rotation=final_rotation,
        )

        title = payload.get("title", "思维火花顿悟记录")
        spark_type = payload.get("spark_type", "EUREKA")
        content = payload.get("content", "")
        spark_rating = int(payload.get("spark_rating", 5))
        status = payload.get("status", "VERIFIED")

        from apps.common.services.single_user_service import get_owner_user

        spark = SubjectSpark.objects.create(
            user=get_owner_user(),
            subject=subject,
            chapter=chapter,
            title=title,
            spark_type=spark_type,
            content=content,
            spark_rating=spark_rating,
            status=status,
        )

        if image_file:
            spark.image.save(img_filename, image_file, save=True)

        if matched_kps:
            spark.knowledge_points.set(matched_kps)

        admin_url = f"/admin/exams/subjectspark/{spark.id}/change/"

        self.stdout.write(self.style.SUCCESS("=" * 60))
        self.stdout.write(self.style.SUCCESS(f"✨ 成功录入学科灵感 #{spark.id}【{spark.get_spark_type_display()}】！"))
        self.stdout.write(f"灵感标题: {spark.title}")
        self.stdout.write(f"所属学科与章节: {subject.name} -> {chapter.name}")
        if matched_kps:
            self.stdout.write(f"关联考点: {', '.join([k.name for k in matched_kps])}")
        self.stdout.write(f"闪光指数: {spark.get_spark_rating_display()}")
        self.stdout.write(f"沉淀状态: {spark.get_status_display()}")
        self.stdout.write(f"后台管理直达: {admin_url}")
        self.stdout.write(self.style.SUCCESS("=" * 60))

        result_data = {
            "success": True,
            "spark_id": spark.id,
            "title": spark.title,
            "spark_type": spark.spark_type,
            "subject": subject.name,
            "chapter": chapter.name,
            "admin_url": admin_url,
        }
        self.stdout.write(f"JSON_RESULT: {json.dumps(result_data, ensure_ascii=False)}")
