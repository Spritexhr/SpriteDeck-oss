# -*- coding: utf-8 -*-
"""
学习日记 API 视图与序列化器 (Daily Logs)
"""
import datetime
import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.core.paginator import Paginator
from django.db import models

from .models import StudyDailyLog, ExamCountdownConfig
from .services import (
    MAX_SESSION_MINUTES,
    empty_day,
    get_active_pomodoro_subjects,
    get_pomodoro_subject_catalog,
    is_valid_pomodoro_subject,
    pomodoro_by_date,
    record_pomodoro_session,
    study_time_stats,
    subject_breakdown,
    sync_auto_duration,
)


def _serialize_daily_log(log, pomodoro_day=None, subject_catalog=None):
    """序列化学习日记 (含当天番茄钟分科专注统计；pomodoro_day 为空时单独查询)"""
    if pomodoro_day is None:
        pomodoro_day = pomodoro_by_date(log.user_id, [log.date]).get(log.date, empty_day())
    date_str = log.date.strftime("%Y-%m-%d") if hasattr(log.date, "strftime") else str(log.date)
    created_at_str = log.created_at.strftime("%Y-%m-%d %H:%M") if hasattr(log.created_at, "strftime") else str(log.created_at)
    effective_content = log.get_effective_content() if hasattr(log, "get_effective_content") else (log.content or log.completed_tasks or "")
    return {
        "id": log.id,
        "date": date_str,
        "title": log.title or f"{date_str} 学习日常记",
        "duration_hours": float(log.duration_hours) if log.duration_hours is not None else 6.0,
        "duration_auto": log.duration_auto,
        "pomodoro_minutes": pomodoro_day["minutes"],
        "pomodoro_rounds": pomodoro_day["rounds"],
        "pomodoro_by_subject": subject_breakdown(
            pomodoro_day["by_subject"],
            user=log.user_id,
            catalog=subject_catalog,
        ),
        "content": effective_content,
        "efficiency_score": log.efficiency_score,
        "mood": log.mood,
        "mood_display": log.get_mood_display(),
        "subjects": [
            {"id": sub.id, "name": sub.name}
            for sub in log.subjects.all()
        ],
        "subject_ids": [sub.id for sub in log.subjects.all()],
        "completed_tasks": log.completed_tasks or effective_content,
        "blockers_and_questions": log.blockers_and_questions or "",
        "tomorrow_plan": log.tomorrow_plan or "",
        "summary_notes": log.summary_notes or "",
        "created_at": created_at_str,
    }


def _get_request_user(request):
    """获取当前已认证用户"""
    u = getattr(request, 'user', None)
    if u and u.is_authenticated:
        return u
    return None


@require_http_methods(["GET"])
def api_list_daily_logs(request):
    """获取学习日记列表 (支持搜索、心态、学科、月份与指定日期，用户强隔离)"""
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"total": 0, "page": 1, "num_pages": 1, "results": []})

    qs = StudyDailyLog.objects.prefetch_related("subjects").filter(user=user)

    search = request.GET.get("search", "").strip()
    if search:
        qs = qs.filter(
            models.Q(title__icontains=search) |
            models.Q(content__icontains=search) |
            models.Q(completed_tasks__icontains=search) |
            models.Q(blockers_and_questions__icontains=search) |
            models.Q(tomorrow_plan__icontains=search) |
            models.Q(summary_notes__icontains=search)
        ).distinct()

    mood = request.GET.get("mood")
    if mood:
        qs = qs.filter(mood=mood)

    subject_id = request.GET.get("subject")
    if subject_id:
        qs = qs.filter(subjects__id=subject_id).distinct()

    month = request.GET.get("month")  # 如: '2026-09'
    if month:
        try:
            parts = month.split("-")
            qs = qs.filter(date__year=int(parts[0]), date__month=int(parts[1]))
        except Exception:
            pass

    # 日期选择器可能落到当前分页之外，按整天精确读取，避免把已有日记当成空白草稿
    exact_date = (request.GET.get("date") or "").strip()
    if exact_date:
        try:
            qs = qs.filter(date=datetime.date.fromisoformat(exact_date))
        except ValueError:
            pass

    qs = qs.order_by("-date")
    
    page = int(request.GET.get("page", 1))
    page_size = int(request.GET.get("page_size", 30))
    paginator = Paginator(qs, page_size)
    curr_page = paginator.get_page(page)
    page_logs = list(curr_page)
    pomodoro = pomodoro_by_date(user, {l.date for l in page_logs})
    subject_catalog = get_pomodoro_subject_catalog(user)

    return JsonResponse({
        "total": paginator.count,
        "page": page,
        "num_pages": paginator.num_pages,
        "results": [
            _serialize_daily_log(l, pomodoro.get(l.date, empty_day()), subject_catalog=subject_catalog)
            for l in page_logs
        ],
    })


@csrf_exempt
@require_http_methods(["POST"])
def api_save_daily_log(request):
    """创建或更新学习日记 (用户强隔离，支持极简一框式保存)"""
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    try:
        payload = json.loads(request.body.decode("utf-8"))
        raw_date = payload.get("date")
        if not raw_date:
            log_date = timezone.localdate()
        elif isinstance(raw_date, str):
            try:
                log_date = datetime.date.fromisoformat(raw_date)
            except ValueError:
                log_date = timezone.localdate()
        else:
            log_date = raw_date
        
        # 1. 核心文字内容解析
        content_val = payload.get("content")
        if content_val is None:
            content_val = payload.get("completed_tasks") or payload.get("summary_notes") or ""
        content_val = content_val.strip()

        # 2. 标题智能派生 (若未提供标题则根据内容第一行自动生成)
        raw_title = (payload.get("title") or "").strip()
        if raw_title and raw_title not in ("今日专注攻坚日记", f"{log_date} 专注攻坚日记"):
            title_val = raw_title
        elif content_val:
            first_line = content_val.splitlines()[0][:40].strip().lstrip("#- *[x] ")
            title_val = first_line or f"{log_date} 学习日常记"
        else:
            title_val = f"{log_date} 学习日常记"

        # 3. 学习时长只由番茄钟累计。请求里的 duration_hours / duration_auto 一律忽略，
        #    避免手填超出 DecimalField(max_digits=4) 后 SQLite 能写入但读出即崩。

        # 4. 心流与效率保持温和默认值 (不强迫用户输入)
        efficiency_val = 4
        if "efficiency_score" in payload and payload["efficiency_score"] not in (None, ""):
            try:
                efficiency_val = int(payload["efficiency_score"])
            except (ValueError, TypeError):
                pass

        mood_val = payload.get("mood") or "FOCUSED"

        log, _created = StudyDailyLog.objects.get_or_create(
            user=user,
            date=log_date,
            defaults={
                "title": title_val,
                "content": content_val,
                "completed_tasks": content_val,
                "efficiency_score": efficiency_val,
                "mood": mood_val,
            }
        )

        log.title = title_val
        log.duration_auto = True
        sync_auto_duration(log)
        log.content = content_val
        # 同步回写旧字段保持完全向后兼容
        log.completed_tasks = content_val

        if "efficiency_score" in payload and payload["efficiency_score"] not in (None, ""):
            try:
                log.efficiency_score = int(payload["efficiency_score"])
            except (ValueError, TypeError):
                pass
        if "mood" in payload and payload["mood"]:
            log.mood = payload["mood"]
        if "blockers_and_questions" in payload:
            log.blockers_and_questions = payload["blockers_and_questions"]
        if "tomorrow_plan" in payload:
            log.tomorrow_plan = payload["tomorrow_plan"]
        if "summary_notes" in payload:
            log.summary_notes = payload["summary_notes"]
        
        log.save()

        if "subject_ids" in payload and isinstance(payload["subject_ids"], list):
            log.subjects.set(payload["subject_ids"])
            
        return JsonResponse({"success": True, "log": _serialize_daily_log(log)})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({"error": str(e)}, status=400)


@require_http_methods(["GET"])
def api_pomodoro_subjects(request):
    """获取当前用户生效的番茄钟科目列表（优先用户专属启用科目，其次系统全局启用科目）"""
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"error": "Unauthorized"}, status=401)
    items, is_custom = get_active_pomodoro_subjects(user)
    return JsonResponse({
        "success": True,
        "is_custom": is_custom,
        "results": items,
    })


@csrf_exempt
@require_http_methods(["POST"])
def api_record_pomodoro_session(request):
    """
    上报一轮完成的番茄钟专注 (用户强隔离，同一 client_id 幂等)
    请求体: {client_id, subject, minutes, ended_at (ISO 时间), date (结束时的本地日期 YYYY-MM-DD)}
    """
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"error": "请求体不是合法 JSON"}, status=400)

    client_id = str(payload.get("client_id") or "").strip()
    subject = str(payload.get("subject") or "").strip().lower()
    if not client_id or len(client_id) > 64:
        return JsonResponse({"error": "client_id 缺失或过长"}, status=400)
    if not subject or not is_valid_pomodoro_subject(subject, user=user):
        return JsonResponse({"error": f"未知或未启用的科目: {subject}"}, status=400)
    try:
        minutes = int(payload.get("minutes"))
    except (TypeError, ValueError):
        return JsonResponse({"error": "minutes 必须是整数"}, status=400)
    if not 1 <= minutes <= MAX_SESSION_MINUTES:
        return JsonResponse({"error": f"minutes 需在 1~{MAX_SESSION_MINUTES} 之间"}, status=400)

    try:
        ended_at = parse_datetime(str(payload.get("ended_at") or ""))
    except ValueError:
        ended_at = None
    if ended_at is None:
        ended_at = timezone.now()
    elif timezone.is_naive(ended_at):
        ended_at = timezone.make_aware(ended_at)

    # 归属日期以浏览器本地日期为准 (与番茄钟「今日」一致)，明显不符时回退为服务器时区日期
    server_date = timezone.localdate(ended_at)
    try:
        log_date = datetime.date.fromisoformat(str(payload.get("date") or ""))
    except ValueError:
        log_date = server_date
    if abs((log_date - server_date).days) > 1:
        log_date = server_date

    session, created, log = record_pomodoro_session(
        user,
        client_id=client_id,
        subject=subject,
        minutes=minutes,
        ended_at=ended_at,
        date=log_date,
    )
    day = pomodoro_by_date(user, [session.date]).get(session.date, empty_day())
    return JsonResponse({
        "success": True,
        "created": created,
        "date": session.date.isoformat(),
        "log_id": log.id,
        "day_minutes": day["minutes"],
        "day_rounds": day["rounds"],
        "day_by_subject": subject_breakdown(day["by_subject"], user=user),
    })


@require_http_methods(["GET"])
def api_pomodoro_day(request):
    """番茄钟某天完成情况 (轮数、分钟、分科)；date 为浏览器本地日期，缺省取服务器当天"""
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"error": "Unauthorized"}, status=401)
    try:
        day_date = datetime.date.fromisoformat(request.GET.get("date", ""))
    except ValueError:
        day_date = timezone.localdate()
    day = pomodoro_by_date(user, [day_date]).get(day_date, empty_day())
    return JsonResponse({
        "date": day_date.isoformat(),
        "minutes": day["minutes"],
        "rounds": day["rounds"],
        "by_subject": subject_breakdown(day["by_subject"], user=user),
    })


@require_http_methods(["GET"])
def api_study_time_stats(request):
    """考研阶段学习时长累计统计 (总时长、学习天数、日均、今日、本周与分科专注)"""
    user = _get_request_user(request)
    if not user:
        return JsonResponse({"error": "Unauthorized"}, status=401)
    return JsonResponse(study_time_stats(user))


@require_http_methods(["GET"])
def api_get_countdown(request):
    """获取考研倒计时与当前所属第几周的实时状态与路线图 (支持个性化目标)"""
    user = _get_request_user(request)
    config = ExamCountdownConfig.get_active_config(user=user)
    countdown_data = config.calculate_countdown()
    return JsonResponse(countdown_data)

