# -*- coding: utf-8 -*-
"""
番茄钟专注计时与学习日记联动服务

- 支持通过 PomodoroSubject 在 Django Admin 中按用户独立配置科目（默认预置：英语 / 政治 / 专业课1 / 专业课2）；
- 每完成一轮专注，前端上报一条 PomodoroSession，归属日期为该轮结束时的本地日期；
- 当天有效学习时长只随番茄钟累计刷新，不接受手填；
- 考研阶段累计按天合计：仍标记为手填的历史日记取原值，其余取番茄钟累计。
"""
import datetime
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone

from .models import (
    DEFAULT_POMODORO_SUBJECTS,
    LEGACY_POMODORO_SUBJECTS,
    PomodoroSession,
    PomodoroSubject,
    StudyDailyLog,
)

SUBJECT_LABELS = {
    item["key"]: item["name"]
    for item in (*DEFAULT_POMODORO_SUBJECTS, *LEGACY_POMODORO_SUBJECTS)
}
SUBJECT_ORDER = [item["key"] for item in DEFAULT_POMODORO_SUBJECTS]
MAX_SESSION_MINUTES = 180
MAX_DAY_MINUTES = 24 * 60


def _user_id_of(user):
    if user is None:
        return None
    return user.pk if hasattr(user, "pk") else user


def _serialize_pomodoro_subject(obj):
    return {
        "key": obj.key,
        "name": obj.name,
        "short_label": obj.short_label or obj.name[:4],
        "color": obj.color or "blue",
        "order": obj.order,
        "linked_subject_id": obj.linked_subject_id,
    }


def _default_subject_items():
    return [{**item, "linked_subject_id": None} for item in DEFAULT_POMODORO_SUBJECTS]


def ensure_user_pomodoro_subjects(user):
    """若用户名下尚无任何番茄钟科目配置，则自动初始化个人默认四科（英语 / 政治 / 专业课1 / 专业课2）"""
    user_id = _user_id_of(user)
    if not user_id:
        return
    if PomodoroSubject.objects.filter(user_id=user_id).exists():
        return
    for item in DEFAULT_POMODORO_SUBJECTS:
        PomodoroSubject.objects.get_or_create(
            user_id=user_id,
            key=item["key"],
            defaults={
                "name": item["name"],
                "short_label": item["short_label"],
                "color": item["color"],
                "order": item["order"],
                "is_active": True,
            },
        )


def get_active_pomodoro_subjects(user=None):
    """
    获取当前用户生效的启用番茄钟科目列表（账户私有，互不影响）。
    :return: (items, is_custom)
    """
    user_id = _user_id_of(user)
    if user_id:
        ensure_user_pomodoro_subjects(user_id)
        user_qs = list(
            PomodoroSubject.objects.filter(user_id=user_id, is_active=True).order_by("order", "id")
        )
        if user_qs:
            return [_serialize_pomodoro_subject(obj) for obj in user_qs], True

    return _default_subject_items(), False


def get_pomodoro_subject_catalog(user=None):
    """
    获取当前用户可见的完整科目元信息字典（包含停用与历史默认科目，用于历史统计保留名称与配色）。
    :return: (ordered_keys, meta_by_key)
    """
    user_id = _user_id_of(user)
    meta_by_key = {item["key"]: dict(item) for item in LEGACY_POMODORO_SUBJECTS}
    for item in DEFAULT_POMODORO_SUBJECTS:
        meta_by_key[item["key"]] = dict(item)

    user_rows = []
    if user_id:
        user_rows = list(PomodoroSubject.objects.filter(user_id=user_id).order_by("order", "id"))
        for obj in user_rows:
            meta_by_key[obj.key] = _serialize_pomodoro_subject(obj)

    ordered_keys = []
    seen = set()

    def _push(key):
        if key not in seen:
            seen.add(key)
            ordered_keys.append(key)

    for obj in user_rows:
        if obj.is_active:
            _push(obj.key)
    for obj in user_rows:
        _push(obj.key)
    for item in DEFAULT_POMODORO_SUBJECTS:
        _push(item["key"])
    for item in LEGACY_POMODORO_SUBJECTS:
        _push(item["key"])

    return ordered_keys, meta_by_key


def resolve_subject_label(key, user=None):
    """解析科目标识对应的显示名称，兼容停用与历史科目"""
    _, meta_by_key = get_pomodoro_subject_catalog(user)
    meta = meta_by_key.get(key)
    if meta:
        return meta["name"]
    return key


def is_valid_pomodoro_subject(key, user=None):
    """校验科目标识是否属于当前用户可用且已启用的科目列表"""
    items, _ = get_active_pomodoro_subjects(user)
    return key in {item["key"] for item in items}


def empty_day():
    """没有任何番茄钟记录的一天"""
    return {"minutes": 0, "rounds": 0, "by_subject": {}}


def pomodoro_by_date(user, dates=None):
    """
    按日期汇总番茄钟专注数据
    :param user: 用户对象或用户主键
    :param dates: 只统计这些日期；为 None 时统计全部
    :return: {date: {"minutes": 总分钟, "rounds": 轮数, "by_subject": {科目键: 分钟}}}
    """
    qs = PomodoroSession.objects.filter(user=user)
    if dates is not None:
        qs = qs.filter(date__in=list(dates))
    result = {}
    rows = qs.values("date", "subject").annotate(total=Sum("minutes"), rounds=Count("id"))
    for row in rows:
        day = result.setdefault(row["date"], empty_day())
        day["minutes"] += row["total"]
        day["rounds"] += row["rounds"]
        day["by_subject"][row["subject"]] = day["by_subject"].get(row["subject"], 0) + row["total"]
    return result


def subject_breakdown(by_subject, user=None, catalog=None):
    """把 {科目键: 分钟} 转为按科目配置顺序排列的列表，省略 0 分钟的科目并保留历史停用/自定义科目"""
    if not by_subject:
        return []
    ordered_keys, meta_by_key = catalog if catalog is not None else get_pomodoro_subject_catalog(user)
    items = []
    seen = set()
    for key in ordered_keys:
        minutes = by_subject.get(key, 0)
        if minutes > 0:
            meta = meta_by_key.get(key)
            items.append({
                "key": key,
                "label": meta["name"] if meta else key,
                "short_label": meta["short_label"] if meta else key[:4],
                "color": meta["color"] if meta else "gray",
                "minutes": minutes,
            })
            seen.add(key)

    for key in sorted(by_subject):
        if key in seen:
            continue
        minutes = by_subject.get(key, 0)
        if minutes > 0:
            meta = meta_by_key.get(key)
            items.append({
                "key": key,
                "label": meta["name"] if meta else key,
                "short_label": meta["short_label"] if meta else key[:4],
                "color": meta["color"] if meta else "gray",
                "minutes": minutes,
            })
    return items


def minutes_to_hours(minutes):
    """分钟转为保留一位小数的小时数 (与 duration_hours 字段精度一致)"""
    capped = min(max(int(minutes), 0), MAX_DAY_MINUTES)
    return (Decimal(capped) / Decimal(60)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def sync_auto_duration(log, day=None):
    """日记处于自动统计模式时，用当天番茄钟累计覆盖有效学习时长 (只改内存，不落库)"""
    if not log.duration_auto:
        return
    if day is None:
        day = pomodoro_by_date(log.user_id, [log.date]).get(log.date, empty_day())
    log.duration_hours = minutes_to_hours(day["minutes"])


@transaction.atomic
def record_pomodoro_session(user, *, client_id, subject, minutes, ended_at, date):
    """
    记录一轮完成的专注，并确保当天学习日记已建档
    同一 client_id 重复上报只记一次 (多标签页 / 断网重试安全)
    :return: (session, created, log)
    """
    session, created = PomodoroSession.objects.get_or_create(
        user=user,
        client_id=client_id,
        defaults={"subject": subject, "minutes": minutes, "ended_at": ended_at, "date": date},
    )
    log, _ = StudyDailyLog.objects.get_or_create(
        user=user,
        date=session.date,
        defaults={"duration_auto": True, "duration_hours": Decimal("0")},
    )
    if log.duration_auto:
        sync_auto_duration(log)
        # 只写时长字段，避免覆盖用户同时在编辑保存的正文
        log.save(update_fields=["duration_hours", "updated_at"])
    return session, created, log


def study_time_stats(user, today=None):
    """
    考研阶段学习时长累计统计
    每天的有效学习时长：手动填写过的日记取手填值，否则取番茄钟累计；
    分科时长只来自番茄钟，手填多出的部分计入 unassigned_minutes。
    """
    today = today or timezone.localdate()
    week_start = today - datetime.timedelta(days=today.weekday())

    pomodoro = {d: v for d, v in pomodoro_by_date(user).items() if d <= today}
    manual = {
        row["date"]: round(float(row["duration_hours"] or 0) * 60)
        for row in StudyDailyLog.objects.filter(user=user, duration_auto=False, date__lte=today)
        .values("date", "duration_hours")
    }

    daily = {}
    unassigned = 0
    for date in set(pomodoro) | set(manual):
        pomo_minutes = pomodoro.get(date, empty_day())["minutes"]
        day_minutes = manual[date] if date in manual else pomo_minutes
        daily[date] = day_minutes
        unassigned += max(0, day_minutes - pomo_minutes)

    by_subject = defaultdict(int)
    rounds = 0
    for day in pomodoro.values():
        rounds += day["rounds"]
        for key, minutes in day["by_subject"].items():
            by_subject[key] += minutes

    studied_days = sorted(date for date, minutes in daily.items() if minutes > 0)
    total = sum(daily.values())
    return {
        "total_minutes": total,
        "study_days": len(studied_days),
        "first_date": studied_days[0].isoformat() if studied_days else None,
        "avg_minutes_per_day": round(total / len(studied_days)) if studied_days else 0,
        "today_minutes": daily.get(today, 0),
        "week_minutes": sum(m for d, m in daily.items() if week_start <= d <= today),
        "pomodoro_minutes": sum(by_subject.values()),
        "pomodoro_rounds": rounds,
        "by_subject": subject_breakdown(by_subject, user=user),
        "unassigned_minutes": unassigned,
    }
