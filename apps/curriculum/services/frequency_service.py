# -*- coding: utf-8 -*-
"""
考点真题考查频次反推与同步服务 (Exam Frequency Service)

系统架构核心链路：
科目 (Subject) -> 章节 (Chapter) -> 考点 (KnowledgePoint) -> 真题 (ExamQuestion)

真题是底层承载实体，考点的考查频次 (frequency) 严格由关联的真题真实数据反向推算得出，
杜绝静态固定数值或录入时的随意累加。
"""
from django.db import models, transaction
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)


def calculate_knowledge_point_frequency(kp_or_id, owner=None):
    """
    单个考点真题考查频次反推计算：
    - 统计关联该考点的独立真题数量（可按 owner 过滤私有隔离）
    """
    from apps.curriculum.models import KnowledgePoint
    from apps.questions.models import ExamQuestion

    if isinstance(kp_or_id, KnowledgePoint):
        kp_id = kp_or_id.id
    else:
        kp_id = int(kp_or_id)

    qs = ExamQuestion.objects.filter(knowledge_points__id=kp_id, is_active=True)
    if owner is not None:
        qs = qs.filter(owner=owner)
    return qs.distinct().count()


def get_knowledge_point_exam_stats(kp_or_id, owner=None):
    """
    获取单个考点深度真题考查画像（从真题反推）：
    - frequency: 真实考查次数
    - years: 历年考查年份列表 (去重升序)
    - recent_year: 最近考查年份
    - question_types: 题型分布字典
    - total_questions: 关联题目总数
    """
    from apps.curriculum.models import KnowledgePoint
    from apps.questions.models import ExamQuestion

    if isinstance(kp_or_id, KnowledgePoint):
        kp_id = kp_or_id.id
    else:
        kp_id = int(kp_or_id)

    qs = ExamQuestion.objects.filter(knowledge_points__id=kp_id, is_active=True)
    if owner is not None:
        qs = qs.filter(owner=owner)
    qs = qs.distinct()
    count = qs.count()

    if not count:
        return {
            "frequency": 0,
            "years": [],
            "recent_year": None,
            "question_types": {},
            "total_questions": 0,
        }

    years = sorted(list(set(qs.exclude(year__isnull=True).values_list("year", flat=True))))
    
    types = {}
    for q_type in qs.values_list("question_type", flat=True):
        types[q_type] = types.get(q_type, 0) + 1

    return {
        "frequency": count,
        "years": years,
        "recent_year": years[-1] if years else None,
        "question_types": types,
        "total_questions": count,
    }


def sync_all_knowledge_point_frequencies(subject=None, chapter=None, owner=None):
    """
    批量从真题库反向推算并同步所有考点的 frequency 字段：
    - 支持按科目 (Subject)、章节 (Chapter) 或所属用户 (owner) 过滤；
    - 使用字典快速聚合所有真题关联的主考题，避免 N+1 查询，极速完成；
    - 仅对有数值差异的考点进行 bulk_update；
    - 返回统计结果字典。
    """
    from apps.curriculum.models import KnowledgePoint
    from apps.questions.models import ExamQuestion

    kp_qs = KnowledgePoint.objects.all()
    if owner is not None:
        kp_qs = kp_qs.filter(chapter__subject__owner=owner)
    if subject:
        kp_qs = kp_qs.filter(chapter__subject=subject)
    if chapter:
        kp_qs = kp_qs.filter(chapter=chapter)

    # 构建考点 ID 到其独立主考题 ID 集合的映射
    kp_to_questions = defaultdict(set)

    # 扫描所有真题与考点的关联
    through_qs = ExamQuestion.knowledge_points.through.objects.filter(
        examquestion__is_active=True
    )
    if owner is not None:
        through_qs = through_qs.filter(examquestion__owner=owner)
    through_records = through_qs.values_list("knowledgepoint_id", "examquestion_id")
    for kp_id, q_id in through_records:
        kp_to_questions[kp_id].add(q_id)

    # 3. 对比并收集需要更新的考点
    to_update = []
    changes = []
    all_kps = list(kp_qs.only("id", "name", "frequency"))

    for kp in all_kps:
        real_freq = len(kp_to_questions[kp.id])
        if kp.frequency != real_freq:
            old_freq = kp.frequency
            kp.frequency = real_freq
            to_update.append(kp)
            changes.append({
                "id": kp.id,
                "name": kp.name,
                "old_frequency": old_freq,
                "new_frequency": real_freq,
            })

    # 4. 批量保存
    if to_update:
        KnowledgePoint.objects.bulk_update(to_update, ["frequency"], batch_size=200)

    logger.info(
        f"考点频次反算同步完成: 总计考点 {len(all_kps)} 个，更新 {len(to_update)} 个。"
    )
    return {
        "total_kps": len(all_kps),
        "updated_count": len(to_update),
        "changes": changes,
    }
