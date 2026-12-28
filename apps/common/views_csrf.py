# -*- coding: utf-8 -*-
"""
Django Admin 登录页 CSRF 异常优雅恢复视图

背景与根因：
移动端或低配主机场景下，Admin 登录请求（PBKDF2 密码校验耗时 ~500ms）极易触发：
1. 用户双击/重复提交登录表单：第一次 POST 已成功登录并轮换 csrftoken Cookie，
   紧随其后的第二次 POST 携带旧表单隐藏字段 csrfmiddlewaretoken 与新 Cookie 冲突，
   导致 CsrfViewMiddleware 拦截并抛出 403「CSRF token from POST incorrect.」；
2. 浏览器后退缓存 (bfcache)、多标签页或用户刷新 403 页面重复提交旧 POST 表单，
   陷入无限 403 死循环。

安全策略：
- 仅针对 `/admin/login/` 路径生效，绝不跳过校验、绝不执行任何状态变更；
- 若当前会话已是已认证的有效后台人员，安全 302 跳转至已校验的站内 `next` 或 `/admin/`；
- 若当前未登录，丢弃该次 POST 并 302 重定向至全新 `GET /admin/login/` 以刷新 CSRF 令牌；
- 其他所有后台与业务路径严格沿用 Django 原生 403 `csrf_failure`，不削弱全站 CSRF 防护。
"""
import logging
from urllib.parse import urlencode

from django.contrib import messages
from django.http import HttpResponseRedirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.csrf import csrf_failure as default_csrf_failure

logger = logging.getLogger("apps.common.csrf")


def _get_safe_next_url(request) -> str:
    """提取并严格校验站内跳转地址，阻断开放重定向与登录页自循环。"""
    candidate = (request.POST.get("next") or request.GET.get("next") or "").strip()
    if not candidate:
        return ""

    if not url_has_allowed_host_and_scheme(
        url=candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return ""

    # 避免跳回登录页自身形成死循环
    path_only = candidate.split("?", 1)[0].rstrip("/")
    if path_only == "/admin/login":
        return ""

    return candidate


def admin_login_csrf_failure(request, reason=""):
    """
    全局 CSRF_FAILURE_VIEW 入口：
    仅对 /admin/login/ 执行无状态安全重定向恢复，其余路径原样返回 Django 默认 403。
    """
    if request.path.rstrip("/") != "/admin/login":
        return default_csrf_failure(request, reason=reason)

    safe_next = _get_safe_next_url(request)
    user = getattr(request, "user", None)

    if user and user.is_authenticated and user.is_active and user.is_staff:
        target = safe_next or "/admin/"
        logger.info(
            "Admin 登录页检测到已登录用户 '%s' 的重复/过期 CSRF 提交 (%s)，已自动重定向至 %s",
            user.username,
            reason,
            target,
        )
        response = HttpResponseRedirect(target)
        response["Cache-Control"] = "no-store"
        return response

    # 未登录或非后台人员：丢弃本次 POST，重定向回干净的 GET 登录页刷新 CSRF 令牌
    try:
        messages.warning(request, "登录安全凭证已过期或页面已刷新，请重新点击登录。")
    except Exception:
        pass

    login_url = "/admin/login/"
    if safe_next:
        login_url = f"{login_url}?{urlencode({'next': safe_next})}"

    logger.info("Admin 登录页检测到未登录过期 CSRF 提交 (%s)，已重定向刷新登录页: %s", reason, login_url)
    response = HttpResponseRedirect(login_url)
    response["Cache-Control"] = "no-store"
    return response
