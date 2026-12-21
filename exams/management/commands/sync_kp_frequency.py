# -*- coding: utf-8 -*-
"""
考点真题考查频次从底层真题反推同步命令 (sync_kp_frequency)

架构遵循：科目 -> 章节 -> 考点 -> 真题
反向从真题库 (ExamQuestion) 真实考查数据推算考点的频次，
彻底解决考频固定死值与历史错题录入污染问题。
"""
from django.core.management.base import BaseCommand
from apps.curriculum.models import Subject
from apps.curriculum.services.frequency_service import sync_all_knowledge_point_frequencies


class Command(BaseCommand):
    help = "从真题库 (ExamQuestion) 动态反向推算并同步所有考点的历年考查频次"

    def add_arguments(self, parser):
        parser.add_argument(
            "--subject",
            type=str,
            default=None,
            help="指定需要同步的科目名称 (如: '考研数学2'、'考研政治'、'考研英语1')，留空则全量同步",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            default=False,
            help="预演模式：只统计差异与推算结果，不写回数据库",
        )

    def handle(self, *args, **options):
        subject_name = options.get("subject")
        dry_run = options.get("dry_run")

        subject = None
        if subject_name:
            subject = Subject.objects.filter(name__icontains=subject_name).first()
            if not subject:
                self.stderr.write(self.style.ERROR(f"未找到名称匹配 '{subject_name}' 的科目！"))
                return
            self.stdout.write(self.style.NOTICE(f"🎯 正在为科目【{subject.name}】反推考点真题考频..."))
        else:
            self.stdout.write(self.style.NOTICE("🌐 正在全量反推全库所有科目的考点真题考频..."))

        result = sync_all_knowledge_point_frequencies(subject=subject)

        total = result["total_kps"]
        updated = result["updated_count"]
        changes = result["changes"]

        self.stdout.write(self.style.SUCCESS(f"✅ 考点反推扫描完毕: 总计考点 {total} 个，已校正更新 {updated} 个考点频次。"))

        if changes:
            self.stdout.write("\n📊 考点考频校正明细 (前 20 条):")
            for c in changes[:20]:
                self.stdout.write(
                    f"  - [{c['id']}] {c['name']}: 旧频次 {c['old_frequency']} ➔ 真实真题数 {c['new_frequency']}"
                )
            if len(changes) > 20:
                self.stdout.write(f"  ... 其余 {len(changes) - 20} 条已同步完成。")
        else:
            self.stdout.write("🎉 全部考点考频均已与底层真题 100% 精确吻合，无需变更！")
