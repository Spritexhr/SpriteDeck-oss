# -*- coding: utf-8 -*-
"""
真题模型信号监听器：
当真题与考点发生关联变化（添加关联、解除关联、删除真题等）时，
自动触发考点的真题考查频次反向推算与同步更新，保证考频实时与真题对齐。
采用批量聚合与 bulk_update，彻底消除 N+1 慢查询与写锁冲突。
"""
from django.db.models.signals import m2m_changed, post_delete, pre_delete
from django.dispatch import receiver
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)


def _batch_sync_kp_frequencies(kp_ids):
    """高效批量重新计算并更新考点频次 (仅需 3 次 SELECT + 1 次 bulk_update)"""
    if not kp_ids:
        return
    from apps.curriculum.models import KnowledgePoint
    from apps.questions.models import ExamQuestion

    kp_ids = list(set(kp_ids))
    kp_to_questions = defaultdict(set)

    # 1. 扫描考点关联真题
    through_records = (
        ExamQuestion.knowledge_points.through.objects.filter(
            knowledgepoint_id__in=kp_ids,
        ).values_list("knowledgepoint_id", "examquestion_id")
    )
    for kp_id, q_id in through_records:
        kp_to_questions[kp_id].add(q_id)

    # 3. 对比差异并批量写回
    to_update = []
    for kp in KnowledgePoint.objects.filter(id__in=kp_ids).only("id", "frequency"):
        real_freq = len(kp_to_questions[kp.id])
        if kp.frequency != real_freq:
            kp.frequency = real_freq
            to_update.append(kp)

    if to_update:
        KnowledgePoint.objects.bulk_update(to_update, ["frequency"], batch_size=200)


def register_exam_question_signals():
    """注册真题关联考点变动的信号"""
    from apps.questions.models import ExamQuestion
    from apps.curriculum.models import KnowledgePoint

    @receiver(m2m_changed, sender=ExamQuestion.knowledge_points.through)
    def handle_question_kp_m2m_changed(sender, instance, action, pk_set, **kwargs):
        """
        监听真题的 knowledge_points 多对多变更：
        无论是后台编辑、API 录入还是脚本操作，只要关联变动，立即批量反向推算相关考点频次
        """
        if action in ["post_add", "post_remove", "post_clear"]:
            try:
                target_kp_ids = set()
                if pk_set:
                    target_kp_ids.update(pk_set)

                # 若为 post_clear，pk_set 可能为空，获取该题所在科目下可能受影响的考点
                if action == "post_clear" and hasattr(instance, "subject_id"):
                    target_kp_ids.update(
                        KnowledgePoint.objects.filter(chapter__subject_id=instance.subject_id).values_list("id", flat=True)
                    )

                if target_kp_ids:
                    _batch_sync_kp_frequencies(target_kp_ids)
            except Exception as e:
                logger.warning(f"真题考点 m2m_changed 信号批量处理异常: {e}")

    @receiver(pre_delete, sender=ExamQuestion)
    def handle_question_pre_delete(sender, instance, **kwargs):
        """真题被物理删除前，安全记录其关联的考点 ID 于实例局部变量（杜绝全局字典内存泄露）"""
        try:
            instance._deleted_kp_ids = list(instance.knowledge_points.values_list("id", flat=True))
        except Exception:
            instance._deleted_kp_ids = []

    @receiver(post_delete, sender=ExamQuestion)
    def handle_question_post_delete(sender, instance, **kwargs):
        """真题被删除后，批量反推相关考点的考查频次"""
        try:
            kp_ids = getattr(instance, "_deleted_kp_ids", [])
            if kp_ids:
                _batch_sync_kp_frequencies(kp_ids)
        except Exception as e:
            logger.warning(f"真题删除后 post_delete 批量同步异常: {e}")
