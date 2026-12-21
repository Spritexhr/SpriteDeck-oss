# -*- coding: utf-8 -*-
"""
初始化各学科专属题型配置管理命令
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from apps.curriculum.models import Subject, SubjectQuestionType
from apps.questions.models import ExamQuestion


class Command(BaseCommand):
    help = "初始化各学科专属题型配置 (SubjectQuestionType) 并平滑清洗历史题型数据"

    def handle(self, *args, **options):
        self.stdout.write("🚀 开始初始化学科题型体系...")

        # 预设学科题型蓝图配置（通用考研公共课示例）
        SUBJECT_TYPES_PRESET = {
            "考研数学1": [
                {"code": "CHOICE", "name": "单项选择题", "order": 1, "score_default": 5.0, "desc": "高数、线代与概率论单项选择题"},
                {"code": "FILL_BLANK", "name": "填空题", "order": 2, "score_default": 5.0, "desc": "高数、线代与概率论填空题"},
                {"code": "CALCULATION", "name": "解答计算题", "order": 3, "score_default": 10.0, "desc": "综合解答与计算大题"},
                {"code": "PROOF", "name": "推导证明题", "order": 4, "score_default": 10.0, "desc": "中值定理、不等式与线性代数证明题"},
            ],
            "考研数学2": [
                {"code": "CHOICE", "name": "单项选择题", "order": 1, "score_default": 5.0, "desc": "高数与线代单项选择题"},
                {"code": "FILL_BLANK", "name": "填空题", "order": 2, "score_default": 5.0, "desc": "高数与线代填空题"},
                {"code": "CALCULATION", "name": "解答计算题", "order": 3, "score_default": 10.0, "desc": "极限、导数应用、积分、微分方程、线性方程组、二次型大题"},
                {"code": "PROOF", "name": "推导证明题", "order": 4, "score_default": 10.0, "desc": "中值定理、不等式、向量空间推导证明大题"},
                {"code": "COMPREHENSIVE", "name": "综合应用题", "order": 5, "score_default": 12.0, "desc": "几何物理综合压轴题"},
            ],
            "考研政治": [
                {"code": "SINGLE", "name": "单项选择题", "order": 1, "score_default": 1.0, "desc": "第1-16题，每题1分"},
                {"code": "MULTIPLE", "name": "多项选择题", "order": 2, "score_default": 2.0, "desc": "第17-33题，每题2分"},
                {"code": "CALCULATION", "name": "分析题", "order": 3, "score_default": 10.0, "desc": "马原、毛中特、史纲、思修、当代大题，每题10分"},
            ],
            "考研英语1": [
                {"code": "CLOZE", "name": "完形填空", "order": 1, "score_default": 10.0, "desc": "知识运用 (完形填空20题)"},
                {"code": "READING", "name": "阅读理解", "order": 2, "score_default": 40.0, "desc": "Part A 传统阅读 (4篇共40分)"},
                {"code": "TRANSLATION", "name": "英译汉", "order": 3, "score_default": 10.0, "desc": "Part C 划线句子英译汉"},
                {"code": "WRITING", "name": "写作", "order": 4, "score_default": 30.0, "desc": "Part A 应用文小作文 + Part B 图画大作文"},
            ],
            "考研英语2": [
                {"code": "CLOZE", "name": "完形填空", "order": 1, "score_default": 10.0, "desc": "知识运用 (完形填空20题)"},
                {"code": "READING", "name": "阅读理解", "order": 2, "score_default": 40.0, "desc": "Part A 传统阅读 (4篇共40分)"},
                {"code": "TRANSLATION", "name": "英译汉", "order": 3, "score_default": 15.0, "desc": "Part C 段落英译汉"},
                {"code": "WRITING", "name": "写作", "order": 4, "score_default": 25.0, "desc": "Part A 应用文小作文 + Part B 图表大作文"},
            ],
        }

        with transaction.atomic():
            # 1. 平滑清洗考研数学2中历史录入的 5 道 SINGLE 题 -> 统一合并至 CHOICE
            math2_single_qs = ExamQuestion.objects.filter(subject__name="考研数学2", question_type="SINGLE")
            single_cnt = math2_single_qs.count()
            if single_cnt > 0:
                math2_single_qs.update(question_type="CHOICE")
                self.stdout.write(self.style.SUCCESS(f"  ✓ 成功将考研数学2中 {single_cnt} 道历史 SINGLE 题规范化为 CHOICE (选择题)"))

            # 2. 为各学科初始化题型配置
            created_count = 0
            updated_count = 0

            for sub_name, type_list in SUBJECT_TYPES_PRESET.items():
                subject = Subject.objects.filter(name=sub_name).first()
                if not subject:
                    continue

                for t_conf in type_list:
                    obj, created = SubjectQuestionType.objects.update_or_create(
                        subject=subject,
                        code=t_conf["code"],
                        defaults={
                            "name": t_conf["name"],
                            "order": t_conf["order"],
                            "score_default": t_conf.get("score_default", 10.0),
                            "description": t_conf.get("desc", ""),
                            "is_active": True,
                        }
                    )
                    if created:
                        created_count += 1
                    else:
                        updated_count += 1

                self.stdout.write(f"  ✓ 已同步学科 [{subject.name}] 的题型配置 ({len(type_list)} 项)")

            # 3. 扫描真实数据库中未在配置内的题型进行智能兜底补齐
            existing_pairs = set(
                ExamQuestion.objects.values_list("subject_id", "question_type").distinct()
            )
            type_dict = dict(ExamQuestion.TYPE_CHOICES)

            for sub_id, q_type in existing_pairs:
                if not sub_id or not q_type:
                    continue
                if not SubjectQuestionType.objects.filter(subject_id=sub_id, code=q_type).exists():
                    sub = Subject.objects.filter(id=sub_id).first()
                    if not sub:
                        continue
                    disp_name = type_dict.get(q_type, q_type)
                    if " (" in disp_name:
                        disp_name = disp_name.split(" (")[0]
                    SubjectQuestionType.objects.create(
                        subject=sub,
                        code=q_type,
                        name=disp_name,
                        order=99,
                        is_active=True,
                    )
                    created_count += 1
                    self.stdout.write(f"  ⚡ 自动兜底补充学科 [{sub.name}] 真实存在题型: {disp_name} ({q_type})")

        self.stdout.write(self.style.SUCCESS(
            f"🎉 学科专属题型体系初始化完成！新增 {created_count} 项配置，更新 {updated_count} 项配置。"
        ))
