# -*- coding: utf-8 -*-
"""
物理删除回收站。

删除前用 Django Collector 收齐级联对象和会被置空的外键，写入回收批次后再真正删除。
恢复时按原主键插回，父级先于子级；主键已被占用、外键目标不在或唯一约束冲突时整批回滚。
"""
import datetime
import logging
from collections import defaultdict, deque
from decimal import Decimal

from django.apps import apps
from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.db import IntegrityError, models, transaction
from django.db.models import Count
from django.db.models.deletion import Collector
from django.utils import timezone

from apps.common.models import RecycleBatch, RecycleItem

logger = logging.getLogger(__name__)

RETENTION_DAYS = 30
SUMMARY_LIMIT = 180

# 个人学习档案。恢复时只允许归属人，不能按学科授权扩给其他教研账号。
PERSONAL_ROOT_MODELS = frozenset({
    "mistakes.MistakeRecord",
    "mistakes.MistakeSource",
    "sparks.SubjectSpark",
    "study_logs.StudyDailyLog",
    "study_logs.ExamCountdownConfig",
    "curriculum.MindMap",
})
SUBJECT_ROOT_MODEL = "curriculum.Subject"
ALLOWED_SOURCES = {
    RecycleBatch.SOURCE_MCP_MUTATE,
    RecycleBatch.SOURCE_MINDMAP,
    RecycleBatch.SOURCE_WEB,
}


class RecycleError(Exception):
    """回收或恢复无法完成。调用方应把消息直接返回给操作者。"""


def recycle_delete(instance, user, source):
    """
    快照 instance 及其级联删除图，然后物理删除。

    删除被 PROTECT 拦住时不留批次。快照和删除在同一个事务里，失败则一起回滚。
    """
    if source not in ALLOWED_SOURCES:
        raise RecycleError(f"未知删除来源 '{source}'")

    with transaction.atomic():
        collector = Collector(using=instance._state.db, origin=instance)
        # ProtectedError 在写入快照之前抛出，事务里还没有回收记录。
        collector.collect([instance])
        batch = _write_snapshot(collector, instance, user, source)
        instance.delete()
        logger.info(
            "回收批次 %s 已删除 %s#%s，共 %s 条",
            batch.pk,
            batch.root_model,
            batch.root_pk,
            batch.items.count(),
        )
        return batch


def purge_expired_batches():
    """清掉已过期的批次。列表查询时调用，避免再做一个定时命令。"""
    deleted, _detail = RecycleBatch.objects.filter(expires_at__lt=timezone.now()).delete()
    return deleted


def list_recycle_batches(user, limit=10, offset=0):
    """返回当前用户可见的回收批次摘要，不含快照正文。"""
    purge_expired_batches()
    limit = min(max(int(limit or 10), 1), 20)
    offset = max(int(offset or 0), 0)
    queryset = (
        _visible_batches(user)
        .select_related("actor")
        .annotate(item_count=Count("items"))
        .order_by("-created_at")
    )
    total = queryset.count()
    batches = []
    for batch in queryset[offset:offset + limit]:
        batches.append({
            "batch_id": batch.pk,
            "model": _short_model_name(batch.root_model),
            "object_id": _public_pk(batch.root_pk),
            "summary": batch.summary[:80],
            "actor": batch.actor.username if batch.actor_id else None,
            "created_at": batch.created_at.isoformat(),
            "restored": bool(batch.restored_at),
            "item_count": batch.item_count,
        })
    return {
        "success": True,
        "total": total,
        "limit": limit,
        "offset": offset,
        "batches": batches,
    }


def restore_batch(batch_id, user):
    """按原主键恢复整批数据。任一冲突都会让本次恢复全部回滚。"""
    warnings = []
    with transaction.atomic():
        try:
            batch = RecycleBatch.objects.select_for_update().get(pk=batch_id)
        except RecycleBatch.DoesNotExist as exc:
            raise RecycleError("回收批次不存在或已过期") from exc

        if batch.expires_at <= timezone.now():
            raise RecycleError("该回收批次已过期")
        if batch.restored_at:
            raise RecycleError("该批次已经恢复过，不能重复恢复")

        allowed, reason = _can_restore(user, batch)
        if not allowed:
            raise RecycleError(reason)

        items = list(batch.items.order_by("sort_order", "id"))
        if not items:
            raise RecycleError("该批次没有可恢复的记录")

        _ensure_primary_keys_free(items)
        _ensure_foreign_keys_exist(items)
        restored_objects = {}
        restored_rows = []
        for item in items:
            model = apps.get_model(item.model_label)
            pk = _coerce_pk(model, item.object_pk)
            field_values = _field_values_for_restore(model, item.payload, warnings, item.model_label, pk)
            obj = _insert_instance(model, pk, field_values)
            restored_objects[(item.model_label, str(pk))] = obj
            restored_rows.append({"model": _short_model_name(item.model_label), "id": _public_pk(pk)})

        for item in items:
            pk = _coerce_pk(apps.get_model(item.model_label), item.object_pk)
            obj = restored_objects[(item.model_label, str(pk))]
            _apply_m2m(obj, item.payload or {}, warnings)

        _apply_relinks(batch.relink_payload or [], warnings)
        batch.restored_at = timezone.now()
        batch.save(update_fields=["restored_at"])

    logger.info("回收批次 %s 已恢复", batch_id)
    return {
        "success": True,
        "batch_id": batch.pk,
        "model": _short_model_name(batch.root_model),
        "object_id": _public_pk(batch.root_pk),
        "summary": batch.summary,
        "restored": restored_rows,
        "warnings": warnings,
    }


def _write_snapshot(collector, instance, user, source):
    """把 Collector 的结果写成一个批次。排序失败时不落库。"""
    objects = _gather_objects(collector)
    ordered = _topological_order(objects)
    root_key = (instance._meta.label, str(instance.pk))
    if not any((obj._meta.label, str(obj.pk)) == root_key for obj in ordered):
        raise RecycleError("删除图未包含被删对象本身，已取消删除")
    actor = _authenticated_user(user)
    owner_id = _extract_owner_id(instance)
    batch = RecycleBatch.objects.create(
        actor=actor,
        owner_id=owner_id,
        source=source,
        root_model=instance._meta.label,
        root_pk=str(instance.pk),
        summary=_summary(instance),
        subject_id=_extract_subject_id(instance),
        relink_payload=_capture_relinks(collector),
        expires_at=timezone.now() + datetime.timedelta(days=RETENTION_DAYS),
    )
    RecycleItem.objects.bulk_create([
        RecycleItem(
            batch=batch,
            model_label=obj._meta.label,
            object_pk=str(obj.pk),
            summary=_summary(obj),
            sort_order=index,
            payload=_serialize_instance(obj),
        )
        for index, obj in enumerate(ordered)
    ])
    return batch


def _gather_objects(collector):
    """合并普通收集结果和 fast delete 查询集，跳过多对多中间表。"""
    objects = []
    seen = set()

    def push(obj):
        if obj is None or obj._meta.auto_created:
            return
        key = (obj._meta.label, str(obj.pk))
        if key in seen:
            return
        seen.add(key)
        if obj.get_deferred_fields():
            obj.refresh_from_db()
        objects.append(obj)

    for model, instances in collector.data.items():
        if model._meta.auto_created:
            continue
        for obj in instances:
            push(obj)

    for queryset in collector.fast_deletes:
        if queryset.model._meta.auto_created:
            continue
        for obj in queryset.iterator(chunk_size=200):
            push(obj)
    return objects


def _topological_order(objects):
    """父级外键所在对象排在前面，保证恢复时子行的外键已经存在。"""
    index = {(obj._meta.label, str(obj.pk)): obj for obj in objects}
    dependencies = {key: set() for key in index}
    for key, obj in index.items():
        for field in obj._meta.concrete_fields:
            if not getattr(field, "many_to_one", False):
                continue
            target_pk = getattr(obj, field.attname)
            if not target_pk:
                continue
            target_key = (field.related_model._meta.label, str(target_pk))
            if target_key in index and target_key != key:
                dependencies[key].add(target_key)

    indegree = {key: len(parents) for key, parents in dependencies.items()}
    children = defaultdict(set)
    for key, parents in dependencies.items():
        for parent in parents:
            children[parent].add(key)

    ready = deque([key for key, degree in indegree.items() if degree == 0])
    ordered_keys = []
    while ready:
        key = ready.popleft()
        ordered_keys.append(key)
        for child in children[key]:
            indegree[child] -= 1
            if indegree[child] == 0:
                ready.append(child)

    if len(ordered_keys) != len(index):
        raise RecycleError("删除图存在循环依赖，已取消删除，没有写入回收站")
    return [index[key] for key in ordered_keys]


def _serialize_instance(obj):
    fields = {}
    for field in obj._meta.concrete_fields:
        if field.primary_key:
            continue
        fields[field.attname] = _serialize_value(field, obj)

    m2m = {}
    for field in obj._meta.many_to_many:
        m2m[field.name] = list(getattr(obj, field.name).values_list("pk", flat=True))

    reverse_m2m = []
    for rel in obj._meta.get_fields():
        if not (getattr(rel, "many_to_many", False) and getattr(rel, "auto_created", False)):
            continue
        if getattr(rel, "hidden", False):
            continue
        accessor = rel.get_accessor_name()
        if not accessor:
            continue
        related_ids = list(getattr(obj, accessor).values_list("pk", flat=True))
        if not related_ids:
            continue
        reverse_m2m.append({
            "model": rel.related_model._meta.label,
            "field": rel.field.name,
            "pks": related_ids,
        })

    return {"fields": fields, "m2m": m2m, "reverse_m2m": reverse_m2m}


def _serialize_value(field, obj):
    if isinstance(field, models.FileField):
        file_value = getattr(obj, field.name)
        name = getattr(file_value, "name", "") or ""
        return name or None

    value = getattr(obj, field.attname)
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        return value.isoformat()
    if isinstance(value, datetime.date):
        return value.isoformat()
    if isinstance(value, datetime.time):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime.timedelta):
        return value.total_seconds()
    return value


def _capture_relinks(collector):
    """记录被 SET_NULL 的外部行，恢复后把仍为空的外键挂回原对象。"""
    relinks = []
    for (field, value), groups in collector.field_updates.items():
        if value is not None or not getattr(field, "attname", None):
            continue
        if not getattr(field, "related_model", None):
            continue
        pairs = []
        seen = set()
        for group in groups:
            if hasattr(group, "values_list"):
                rows = group.values_list("pk", field.attname)
            else:
                rows = ((obj.pk, getattr(obj, field.attname)) for obj in group)
            for pk, old in rows:
                if pk is None or old is None or pk in seen:
                    continue
                seen.add(pk)
                pairs.append({"pk": pk, "old": old})
        if pairs:
            relinks.append({
                "model": field.model._meta.label,
                "field": field.attname,
                "target_model": field.related_model._meta.label,
                "pairs": pairs,
            })
    return relinks


def _ensure_primary_keys_free(items):
    conflicts = []
    for item in items:
        model = apps.get_model(item.model_label)
        pk = _coerce_pk(model, item.object_pk)
        if model._base_manager.filter(pk=pk).exists():
            conflicts.append(f"{_short_model_name(item.model_label)}#{pk}")
    if conflicts:
        raise RecycleError("原主键已被占用，未恢复任何数据：" + "、".join(conflicts))


def _ensure_foreign_keys_exist(items):
    present = set()
    prepared = []
    for item in items:
        model = apps.get_model(item.model_label)
        pk = _coerce_pk(model, item.object_pk)
        present.add((item.model_label, str(pk)))
        prepared.append((item, model, pk))

    for item, model, pk in prepared:
        payload_fields = (item.payload or {}).get("fields") or {}
        concrete = {
            field.attname: field
            for field in model._meta.concrete_fields
            if getattr(field, "many_to_one", False)
        }
        for attname, field in concrete.items():
            if attname not in payload_fields:
                continue
            raw_value = payload_fields.get(attname)
            if raw_value in (None, ""):
                continue
            target_pk = _coerce_pk(field.related_model, raw_value)
            target_key = (field.related_model._meta.label, str(target_pk))
            if target_key in present:
                continue
            if field.related_model._base_manager.filter(pk=target_pk).exists():
                continue
            raise RecycleError(
                f"外键目标已不存在：{_short_model_name(item.model_label)}#{pk} 的 {field.name}={target_pk}，未恢复任何数据"
            )


def _field_values_for_restore(model, payload, warnings, label, pk):
    payload_fields = (payload or {}).get("fields") or {}
    concrete = {
        field.attname: field
        for field in model._meta.concrete_fields
        if not field.primary_key
    }
    values = {}
    for attname, field in concrete.items():
        if attname not in payload_fields:
            continue
        values[attname] = _deserialize_value(field, payload_fields.get(attname), warnings, label, pk)
    return values


def _deserialize_value(field, raw, warnings, label, pk):
    if isinstance(field, models.FileField):
        if not raw:
            return None if field.null else ""
        if not default_storage.exists(raw):
            warnings.append(f"{_short_model_name(label)}#{pk} 的文件 {raw} 已不在媒体库，已清空该字段")
            return None if field.null else ""
        return raw
    if raw is None:
        return None
    if isinstance(field, models.DateTimeField):
        parsed = datetime.datetime.fromisoformat(raw)
        if timezone.is_naive(parsed) and timezone.is_aware(timezone.now()):
            parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
        return parsed
    if isinstance(field, models.DateField):
        return datetime.date.fromisoformat(raw)
    if isinstance(field, models.TimeField):
        return datetime.time.fromisoformat(raw)
    if isinstance(field, models.DecimalField):
        return Decimal(str(raw))
    if isinstance(field, models.DurationField):
        return datetime.timedelta(seconds=float(raw))
    if isinstance(field, models.UUIDField):
        import uuid
        return uuid.UUID(str(raw))
    return raw


def _insert_instance(model, pk, field_values):
    obj = model()
    obj.pk = pk
    for attname, value in field_values.items():
        setattr(obj, attname, value)
    try:
        obj.save(force_insert=True)
        if field_values:
            model._base_manager.filter(pk=pk).update(**field_values)
    except (IntegrityError, ValidationError) as exc:
        raise RecycleError(f"恢复失败，数据约束未通过：{exc}") from exc
    return obj


def _apply_m2m(obj, payload, warnings):
    for field_name, raw_ids in (payload.get("m2m") or {}).items():
        try:
            field = obj._meta.get_field(field_name)
        except Exception:
            continue
        _link_m2m(obj, field.name, field.related_model, raw_ids or [], warnings, obj._meta.label, obj.pk)

    for entry in payload.get("reverse_m2m") or []:
        try:
            other_model = apps.get_model(entry["model"])
        except (LookupError, KeyError, ValueError):
            warnings.append(f"无法回挂多对多，模型 {entry.get('model')} 不存在")
            continue
        field_name = entry.get("field")
        for other_pk in entry.get("pks") or []:
            other = other_model._base_manager.filter(pk=other_pk).first()
            if other is None:
                warnings.append(
                    f"{other_model.__name__}#{other_pk} 已不存在，跳过与 {obj.__class__.__name__}#{obj.pk} 的关联"
                )
                continue
            try:
                getattr(other, field_name).add(obj)
            except Exception as exc:
                warnings.append(
                    f"回挂 {other_model.__name__}#{other_pk}.{field_name} 失败：{exc}"
                )


def _link_m2m(obj, field_name, related_model, raw_ids, warnings, label, pk):
    existing = []
    missing = []
    for raw_pk in raw_ids:
        if related_model._base_manager.filter(pk=raw_pk).exists():
            existing.append(raw_pk)
        else:
            missing.append(raw_pk)
    getattr(obj, field_name).set(existing)
    if missing:
        warnings.append(
            f"{_short_model_name(label)}#{pk} 的 {field_name} 有 {len(missing)} 个关联目标已不存在，已跳过"
        )


def _apply_relinks(relink_payload, warnings):
    for entry in relink_payload or []:
        try:
            model = apps.get_model(entry["model"])
            target_model = apps.get_model(entry["target_model"])
        except (LookupError, KeyError, ValueError):
            warnings.append("外键回挂失败：模型已不存在")
            continue
        field_name = entry.get("field")
        grouped = defaultdict(list)
        for pair in entry.get("pairs") or []:
            old = pair.get("old")
            row_pk = pair.get("pk")
            if old is None or row_pk is None:
                continue
            grouped[old].append(row_pk)
        for old, row_pks in grouped.items():
            if not target_model._base_manager.filter(pk=old).exists():
                warnings.append(f"{target_model.__name__}#{old} 未能恢复，相关外键保持为空")
                continue
            # 只填回仍然为空的外键，避免覆盖删除之后人工改过的归属。
            model._base_manager.filter(
                pk__in=row_pks,
                **{f"{field_name}__isnull": True},
            ).update(**{field_name: old})


def _visible_batches(user):
    """
    超级管理员看全部。其他账号只看自己作为操作者删除的批次。
    记录归属人不是操作者时，看不到管理员或其他人删掉的批次。
    """
    if user.is_superuser:
        return RecycleBatch.objects.all()
    return RecycleBatch.objects.filter(actor_id=user.id)


def _can_restore(user, batch):
    """恢复与列表同一可见性：非超级管理员只能恢复自己删除的批次。"""
    if not getattr(user, "is_authenticated", False):
        return False, "用户未登录或身份凭证无效"

    if not user.is_superuser and batch.actor_id != user.id:
        return False, "无权恢复该批次。只能恢复自己删除的批次，管理员或其他人删除的批次不会写入。"

    model = apps.get_model(batch.root_model)
    perm_code = f"{model._meta.app_label}.delete_{model._meta.model_name}"
    if not user.is_superuser and not user.has_perm(perm_code):
        return False, f"【权限拒绝】用户 '{user.username}' 缺少 '{perm_code}'，不能恢复该批次"

    if user.is_superuser:
        return True, ""

    if batch.root_model in PERSONAL_ROOT_MODELS:
        if batch.owner_id and batch.owner_id == user.id:
            return True, ""
        return False, "无权恢复不属于自己的记录"

    if batch.root_model == SUBJECT_ROOT_MODEL:
        return False, "恢复科目仅限超级管理员"

    if not batch.subject_id:
        return False, "无法确认学科管辖，仅超级管理员可恢复该批次"

    from apps.curriculum.models import Subject
    from apps.curriculum.services.subject_permission_service import check_user_subject_permission

    subject = Subject.objects.filter(pk=batch.subject_id).first()
    if subject is None:
        return False, "学科已不存在，仅超级管理员可恢复该批次"
    allowed, reason = check_user_subject_permission(user, subject)
    if not allowed:
        return False, reason or "无权恢复该学科下的数据"
    return True, ""


def _extract_owner_id(instance):
    for attr in ("user_id", "created_by_id"):
        if not hasattr(instance, attr):
            continue
        value = getattr(instance, attr)
        if value:
            return value
    return None


def _extract_subject_id(instance):
    if instance._meta.label == SUBJECT_ROOT_MODEL:
        return instance.pk
    subject_id = getattr(instance, "subject_id", None)
    if subject_id:
        return subject_id
    chapter_id = getattr(instance, "chapter_id", None)
    if chapter_id:
        from apps.curriculum.models import Chapter
        return Chapter.objects.filter(pk=chapter_id).values_list("subject_id", flat=True).first()
    return None


def _authenticated_user(user):
    if user is None or not getattr(user, "is_authenticated", False) or not getattr(user, "pk", None):
        return None
    return user


def _summary(obj):
    try:
        text = str(obj).replace("\n", " ").strip()
    except Exception:
        text = f"{obj.__class__.__name__}#{obj.pk}"
    if not text:
        text = f"{obj.__class__.__name__}#{obj.pk}"
    return text[:SUMMARY_LIMIT]


def _coerce_pk(model, raw):
    return model._meta.pk.to_python(raw)


def _public_pk(raw):
    text = str(raw)
    if text.isdigit():
        return int(text)
    return text


def _short_model_name(label):
    return str(label).rsplit(".", 1)[-1]
