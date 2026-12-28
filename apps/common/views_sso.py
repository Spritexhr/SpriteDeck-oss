# -*- coding: utf-8 -*-
"""
前端跳转 Django Admin 的一次性短期 SSO 交接视图。

设计要点：
1. 前端（app.example.com）通过 Bearer / X-Session-ID 请求签发票据，避免跨子域共享 Cookie；
2. 数据库仅存储随机票据的 SHA-256 哈希，有效期 60 秒且仅允许单次原子消费；
3. 后台域（admin.example.com）下消费票据后调用 Django 原生 login() 写入标准 HttpOnly sessionid Cookie，
   若原后台已登录其他账号则由 Django 自动 flush 旧会话并切换到当前前端用户；
4. 所有响应均附加 no-store 与 no-referrer 响应头，防止票据被缓存或通过 Referer 泄露。
"""
import hashlib
import json
import secrets
from datetime import timedelta
from urllib.parse import urlsplit

from django.contrib.auth import login
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from apps.common.models import AdminSSOTicket
from apps.common.views_auth import login_required_api

ADMIN_SSO_TICKET_TTL_SECONDS = 60
_DEFAULT_ADMIN_PATH = "/admin/"
_MODEL_BACKEND = "django.contrib.auth.backends.ModelBackend"


def hash_sso_ticket(raw_ticket: str) -> str:
    """对明文票据计算 SHA-256 十六进制摘要。"""
    return hashlib.sha256(raw_ticket.encode("utf-8")).hexdigest()


def sanitize_admin_next_path(raw_next) -> str:
    """严格限定跳转目标为站内 /admin/ 相对路径，阻断开放重定向与登录/SSO 自循环。"""
    if not isinstance(raw_next, str):
        return _DEFAULT_ADMIN_PATH

    candidate = raw_next.strip()
    if not candidate or len(candidate) > 300:
        return _DEFAULT_ADMIN_PATH

    # 阻断控制字符、反斜杠与协议相对路径
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in candidate):
        return _DEFAULT_ADMIN_PATH
    if "\\" in candidate or candidate.startswith("//"):
        return _DEFAULT_ADMIN_PATH

    if candidate == "/admin":
        candidate = _DEFAULT_ADMIN_PATH
    if not candidate.startswith("/admin/"):
        return _DEFAULT_ADMIN_PATH

    if not url_has_allowed_host_and_scheme(
        url=candidate,
        allowed_hosts=set(),
        require_https=False,
    ):
        return _DEFAULT_ADMIN_PATH

    path_only = urlsplit(candidate).path.rstrip("/")
    if path_only in ("/admin/login", "/admin/sso"):
        return _DEFAULT_ADMIN_PATH

    return candidate


def _is_eligible_admin_user(user) -> bool:
    return bool(user and user.is_authenticated and user.is_active and (user.is_staff or user.is_superuser))


def _apply_no_store_headers(response):
    response["Cache-Control"] = "no-store, private"
    response["Pragma"] = "no-cache"
    response["Referrer-Policy"] = "no-referrer"
    return response


def _forbidden_sso_response(message: str) -> HttpResponse:
    html = (
        "<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>"
        "<meta name='referrer' content='no-referrer'>"
        "<title>后台自动登录已失效</title>"
        "<style>body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;"
        "background:#f6f7f9;color:#1f2328;display:flex;align-items:center;justify-content:center;"
        "min-height:100vh;margin:0;padding:24px;}main{background:#fff;border:1px solid #d0d7de;"
        "border-radius:12px;max-width:420px;padding:28px;text-align:center;}"
        "a{display:inline-block;margin-top:16px;color:#0969da;text-decoration:none;font-weight:500;}"
        "</style></head><body><main>"
        f"<h2>后台自动登录失败</h2><p>{message}</p>"
        "<a href='/admin/login/'>前往后台登录页</a>"
        "</main></body></html>"
    )
    return _apply_no_store_headers(HttpResponse(html, status=403, content_type="text/html; charset=utf-8"))


@csrf_exempt
@require_http_methods(["POST"])
@login_required_api
def api_create_admin_sso_ticket(request):
    """签发 60 秒有效、仅限单次消费的 Django Admin 自动登录票据。"""
    if not _is_eligible_admin_user(request.user):
        return _apply_no_store_headers(
            JsonResponse(
                {
                    "success": False,
                    "code": "forbidden",
                    "message": "当前账号未开通后台管理权限",
                },
                status=403,
            )
        )

    raw_next = _DEFAULT_ADMIN_PATH
    if request.body:
        try:
            body = json.loads(request.body.decode("utf-8"))
            if isinstance(body, dict):
                raw_next = body.get("next", _DEFAULT_ADMIN_PATH)
        except Exception:
            return _apply_no_store_headers(
                JsonResponse({"success": False, "message": "无效的 JSON 请求体"}, status=400)
            )

    safe_next = sanitize_admin_next_path(raw_next)
    now = timezone.now()

    # 顺带清理已过期票据，避免无 cron 场景下表记录累积
    AdminSSOTicket.objects.filter(expires_at__lt=now).delete()

    raw_ticket = secrets.token_urlsafe(32)
    AdminSSOTicket.objects.create(
        token_hash=hash_sso_ticket(raw_ticket),
        user=request.user,
        next_path=safe_next,
        expires_at=now + timedelta(seconds=ADMIN_SSO_TICKET_TTL_SECONDS),
    )

    return _apply_no_store_headers(
        JsonResponse(
            {
                "success": True,
                "ticket": raw_ticket,
                "next": safe_next,
                "expires_in": ADMIN_SSO_TICKET_TTL_SECONDS,
            }
        )
    )


@require_http_methods(["GET"])
def admin_sso_login(request):
    """在 Django Admin 域名下原子消费一次性票据并建立当前用户会话。"""
    raw_ticket = (request.GET.get("ticket") or "").strip()
    if not raw_ticket:
        return _forbidden_sso_response("缺少自动登录票据，请从前端重新点击进入后台。")

    token_hash = hash_sso_ticket(raw_ticket)
    now = timezone.now()

    # 单条条件更新确保并发下仅能成功消费一次
    updated = AdminSSOTicket.objects.filter(
        token_hash=token_hash,
        used_at__isnull=True,
        expires_at__gt=now,
    ).update(used_at=now)
    if updated != 1:
        return _forbidden_sso_response("自动登录票据无效、已使用或已过期，请从前端重新点击进入。")

    ticket = AdminSSOTicket.objects.select_related("user").filter(token_hash=token_hash).first()
    user = ticket.user if ticket else None
    if not user or not user.is_active or not (user.is_staff or user.is_superuser):
        return _forbidden_sso_response("该账号当前无权访问管理后台，请联系管理员。")

    # 若当前后台 Cookie 登录的是其他用户，Django login() 会自动 flush 旧会话并切换到当前用户
    login(request, user, backend=_MODEL_BACKEND)
    target = sanitize_admin_next_path(ticket.next_path)
    return _apply_no_store_headers(HttpResponseRedirect(target))
