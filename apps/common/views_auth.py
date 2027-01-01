# -*- coding: utf-8 -*-
"""
用户认证与授权 API 视图
与 Django 后台认证体系 (django.contrib.auth) 完全保持一致
"""
import json
from functools import wraps
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth import authenticate, login, logout
from django.core.exceptions import ValidationError

from apps.common.services.single_user_service import (
    create_initial_owner,
    get_max_users,
    is_single_user_mode,
    needs_initial_setup,
)


def login_required_api(view_func):
    """API 专属登录鉴权装饰器：若未登录则返回规范的 401 JSON 错误，而非 HTML 重定向"""
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not getattr(request, 'user', None) or not request.user.is_authenticated:
            return JsonResponse(
                {
                    "success": False,
                    "code": "unauthorized",
                    "detail": "请先登录以访问系统核心数据",
                },
                status=401,
            )
        return view_func(request, *args, **kwargs)
    return _wrapped_view


def _serialize_user_auth_payload(user):
    """序列化用户身份、所属用户组与权限列表"""
    groups = list(user.groups.values_list("name", flat=True))
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "is_staff": user.is_staff,
        "is_superuser": user.is_superuser,
        "groups": groups,
        "permissions": sorted(list(user.get_all_permissions())),
    }


@csrf_exempt
@require_http_methods(["POST"])
def api_auth_login(request):
    """
    前端密码登录接口
    请求体: {"username": "admin", "password": "..."}
    响应体: {"success": True, "user": {...}, "session_id": "..."}
    """
    try:
        body = json.loads(request.body.decode('utf-8'))
    except Exception:
        return JsonResponse({"success": False, "message": "无效的 JSON 请求体"}, status=400)

    username = body.get("username", "").strip()
    password = body.get("password", "").strip()

    if not username or not password:
        return JsonResponse({"success": False, "message": "用户名和密码均不能为空"}, status=400)

    # 与 Django 后台认证引擎完全一致
    user = authenticate(request, username=username, password=password)

    if user is None:
        return JsonResponse({"success": False, "message": "用户名或密码错误"}, status=400)

    if not user.is_active:
        return JsonResponse({"success": False, "message": "该账号已被禁用，请联系管理员"}, status=403)

    # 执行 Django 原生登录，生成并保存 session
    login(request, user)

    # 确保 session 已写入存储并获取 session_key
    if not request.session.session_key:
        request.session.save()

    return JsonResponse({
        "success": True,
        "message": "登录成功",
        "user": _serialize_user_auth_payload(user),
        "session_id": request.session.session_key,
    })


@require_http_methods(["GET"])
def api_auth_status(request):
    """查询系统初始化与单用户模式状态（不泄露用户名）"""
    need_setup = needs_initial_setup()
    return JsonResponse({
        "success": True,
        "single_user_mode": is_single_user_mode(),
        "max_users": get_max_users(),
        "initialized": not need_setup,
        "allow_setup": need_setup,
    })


@csrf_exempt
@require_http_methods(["POST"])
def api_auth_setup(request):
    """
    首次启动初始化接口（仅当数据库 0 用户时开放）。
    创建唯一所有者账号（is_superuser=True, is_staff=True）并自动登录。
    """
    if not needs_initial_setup():
        return JsonResponse(
            {
                "success": False,
                "message": "系统已完成初始化，单用户模式禁止创建更多账号。",
            },
            status=403,
        )

    try:
        body = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"success": False, "message": "无效的 JSON 请求体"}, status=400)

    username = str(body.get("username", "")).strip()
    password = str(body.get("password", ""))
    confirm_password = body.get("confirm_password")
    email = str(body.get("email", "")).strip()

    if not username or not password:
        return JsonResponse({"success": False, "message": "用户名和密码均不能为空"}, status=400)
    if confirm_password is not None and password != str(confirm_password):
        return JsonResponse({"success": False, "message": "两次输入的密码不一致"}, status=400)

    try:
        user = create_initial_owner(username=username, password=password, email=email)
    except ValidationError as exc:
        return JsonResponse(
            {"success": False, "message": "；".join(exc.messages)},
            status=400,
        )
    except ValueError as exc:
        return JsonResponse({"success": False, "message": str(exc)}, status=400)

    login(request, user)
    if not request.session.session_key:
        request.session.save()

    return JsonResponse(
        {
            "success": True,
            "message": "初始化成功，已自动登录",
            "user": _serialize_user_auth_payload(user),
            "session_id": request.session.session_key,
        },
        status=201,
    )


@csrf_exempt
@require_http_methods(["POST"])
def api_auth_register(request):
    """
    用户自主注册接口（已安全关闭）
    本系统已禁用用户自主公开注册；单用户模式下仅允许通过首次初始化创建唯一账号。
    """
    return JsonResponse({
        "success": False,
        "message": "本系统已关闭自主注册功能（单用户模式最多允许 1 个账号）。"
    }, status=403)


@csrf_exempt
@require_http_methods(["POST"])
def api_auth_logout(request):
    """退出登录接口"""
    logout(request)
    return JsonResponse({"success": True, "message": "已成功退出登录"})


@require_http_methods(["GET"])
def api_auth_me(request):
    """获取当前登录用户信息"""
    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated:
        return JsonResponse(
            {
                "success": False,
                "authenticated": False,
                "detail": "未登录",
            },
            status=401,
        )

    return JsonResponse({
        "success": True,
        "authenticated": True,
        "user": _serialize_user_auth_payload(user),
        "session_id": request.session.session_key if hasattr(request, 'session') else None,
    })



@csrf_exempt
@require_http_methods(["GET", "POST", "DELETE"])
def api_auth_mcp_token(request):
    """
    个人持久化 MCP Bearer Token 管理接口（仅限已登录账号）：
    - GET: 返回 MCP 地址与当前令牌元信息（不含明文）
    - POST: 生成或重置唯一长期令牌（明文仅此次返回）
    - DELETE: 撤销当前用户的个人令牌
    """
    from apps.common.services.mcp_token_service import (
        get_mcp_token_status,
        is_guest_or_ineligible_user,
        revoke_mcp_token,
        rotate_mcp_token,
    )

    user = getattr(request, "user", None)
    if is_guest_or_ineligible_user(user, request=request):
        return JsonResponse(
            {
                "success": False,
                "code": "unauthorized",
                "detail": "请先登录以管理 MCP 接入令牌",
            },
            status=401,
        )

    if request.method == "GET":
        return JsonResponse(get_mcp_token_status(user))

    if request.method == "POST":
        raw_token, _record = rotate_mcp_token(user)
        payload = get_mcp_token_status(user)
        payload.update({
            "token": raw_token,
            "message": "已生成新的个人 MCP Token，明文仅本次显示，请妥善保存",
        })
        return JsonResponse(payload, status=201)

    revoked = revoke_mcp_token(user)
    payload = get_mcp_token_status(user)
    payload.update({
        "revoked": revoked,
        "message": "已撤销个人 MCP Token" if revoked else "当前没有可撤销的令牌",
    })
    return JsonResponse(payload)


@require_http_methods(["GET"])
def api_health(request):
    """系统健康检查探针 (带轻量级 DB 连通性探测，用于 Docker Compose 探活)"""
    from django.db import connection
    db_ok = True
    db_err = None
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1;")
    except Exception as e:
        db_ok = False
        db_err = str(e)

    status_code = 200 if db_ok else 503
    return JsonResponse({
        "status": "ok" if db_ok else "unhealthy",
        "database": "connected" if db_ok else f"disconnected: {db_err}",
        "service": "knowledge_db"
    }, status=status_code)

