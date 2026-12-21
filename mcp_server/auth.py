# -*- coding: utf-8 -*-
"""
Django MCP 认证与权限控制核心模块 (Auth & Permission Control)

提供针对 AI Agent 的身份凭证校验、会话管理与基于 Django ORM 的细粒度权限守卫。
支持：
1. 工具内账号密码认证 (django_auth_login) 与安全 Token 签发；
2. HTTP 请求头 (Authorization: Basic / Bearer) 与 URL 查询参数双通道免调直连；
3. OAuth 授权码换得的访问凭证与上面的 Bearer 会话是同一套；
4. 基于 Django User.has_perm / is_superuser 的细粒度权限守卫；
5. 自动 TTL 超时失效与线程安全 Session 管理。
"""

import contextvars
import datetime
import hmac
import json
import logging
import os
import secrets
import threading
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import django
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db.models import Model

logger = logging.getLogger("mcp_auth")

# 当前请求/协程上下文变量
current_auth_token: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "current_auth_token", default=None
)
current_client_ip: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "current_client_ip", default=None
)
current_session_id: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "current_session_id", default=None
)
current_public_base_url: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "current_public_base_url", default=None
)

# 默认会话超时时长：24小时
DEFAULT_SESSION_TIMEOUT_SECONDS = 86400


@dataclass
class MCPSession:
    """MCP 用户会话数据结构（含 User 对象与权限集合的进程级热缓存）"""

    token: str
    user_id: int
    username: str
    is_superuser: bool
    is_staff: bool
    created_at: datetime.datetime
    last_activity: datetime.datetime
    client_ip: Optional[str] = None
    is_permanent: bool = False
    # 进程级缓存字段（不持久化到磁盘）
    _cached_user: Optional[User] = field(default=None, repr=False)
    _cached_user_ts: float = field(default=0.0, repr=False)
    _cached_perms: Optional[set] = field(default=None, repr=False)
    _cached_perms_ts: float = field(default=0.0, repr=False)

    # 缓存有效期 (秒)：User 对象与权限集合在内存中保持 120 秒
    _CACHE_TTL: float = field(default=120.0, repr=False)

    def is_expired(self, timeout_seconds: int = DEFAULT_SESSION_TIMEOUT_SECONDS) -> bool:
        """检查会话是否已因无操作超时（永久专属密钥永不超时）"""
        if self.is_permanent:
            return False
        now = datetime.datetime.now()
        return (now - self.last_activity).total_seconds() > timeout_seconds

    def touch(self) -> None:
        """刷新最后活跃时间"""
        self.last_activity = datetime.datetime.now()

    def get_user(self) -> Optional[User]:
        """
        获取 Django User 实例（带进程级热缓存，避免每次 MCP 工具调用都查数据库）
        缓存在 _CACHE_TTL 秒内有效；超时后自动刷新。
        """
        import time
        now = time.monotonic()
        if self._cached_user is not None and (now - self._cached_user_ts) < self._CACHE_TTL:
            return self._cached_user
        try:
            user = User.objects.get(pk=self.user_id, is_active=True)
            self._cached_user = user
            self._cached_user_ts = now
            return user
        except User.DoesNotExist:
            self._cached_user = None
            return None

    def get_user_perms(self) -> set:
        """
        获取用户全部权限码集合（带进程级热缓存）
        Django 的 user.has_perm() 每次调用都会触发数据库查询（查 auth_permission + group 关联表），
        在 MCP 工具频繁调用场景下开销巨大。此方法一次性拉取全部权限并缓存，后续直接内存比对。
        """
        import time
        now = time.monotonic()
        if self._cached_perms is not None and (now - self._cached_perms_ts) < self._CACHE_TTL:
            return self._cached_perms
        user = self.get_user()
        if not user:
            return set()
        perms = user.get_all_permissions()
        self._cached_perms = perms
        self._cached_perms_ts = now
        return perms

    def invalidate_cache(self) -> None:
        """强制清除缓存（用于权限变更后立即生效）"""
        self._cached_user = None
        self._cached_user_ts = 0.0
        self._cached_perms = None
        self._cached_perms_ts = 0.0


class MCPAuthManager:
    """线程安全的 MCP 会话与权限管理器 (支持磁盘持久化记忆与默认身份绑定)"""

    def __init__(self, timeout_seconds: int = DEFAULT_SESSION_TIMEOUT_SECONDS):
        self.timeout_seconds = timeout_seconds
        self._sessions: Dict[str, MCPSession] = {}
        self._session_tokens: Dict[str, str] = {}  # session_id -> auth_token (跨请求会话继承)
        self._lock = threading.Lock()

        # 磁盘持久化存储路径 (优先环境变量 MCP_AUTH_FILE，默认挂载目录 logs/mcp_auth_state.json)
        storage_env = os.environ.get("MCP_AUTH_FILE")
        if storage_env:
            self.storage_file = storage_env
        else:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            log_dir = os.path.join(base_dir, "logs")
            os.makedirs(log_dir, exist_ok=True)
            self.storage_file = os.path.join(log_dir, "mcp_auth_state.json")

        self._load_sessions_from_disk()
        self._ensure_static_admin_token()

    def _ensure_static_admin_token(self) -> None:
        """确保预设的专属长期管理员 Token 始终被注册且永不过期"""
        static_token = os.environ.get("MCP_STATIC_ADMIN_TOKEN", "").strip()
        if not static_token:
            return

        try:
            from apps.common.services.single_user_service import get_owner_user

            admin_user = User.objects.filter(is_superuser=True, is_active=True).order_by("id").first() or get_owner_user()
            if not admin_user:
                return

            now = datetime.datetime.now()
            sess = MCPSession(
                token=static_token,
                user_id=admin_user.id,
                username=admin_user.username,
                is_superuser=admin_user.is_superuser,
                is_staff=admin_user.is_staff,
                created_at=now,
                last_activity=now,
                is_permanent=True,
            )
            with self._lock:
                self._sessions[static_token] = sess
                self._save_sessions_to_disk()
            logger.info(f"已加载专属长期管理员密钥: {static_token[:12]}*** (永不过期)")
        except Exception as e:
            logger.warning(f"初始化长期管理员密钥异常: {e}")
        finally:
            try:
                from django.db import close_old_connections
                close_old_connections()
            except Exception:
                pass

    def _load_sessions_from_disk(self) -> None:
        """从持久化存储文件中恢复有效会话"""
        if not os.path.isfile(self.storage_file):
            return
        try:
            with open(self.storage_file, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
            now = datetime.datetime.now()
            count = 0
            for token, item in raw_data.items():
                try:
                    last_act = datetime.datetime.fromisoformat(item["last_activity"])
                    is_perm = item.get("is_permanent", False)
                    if is_perm or (now - last_act).total_seconds() <= self.timeout_seconds:
                        sess = MCPSession(
                            token=token,
                            user_id=item["user_id"],
                            username=item["username"],
                            is_superuser=item.get("is_superuser", False),
                            is_staff=item.get("is_staff", False),
                            created_at=datetime.datetime.fromisoformat(item["created_at"]),
                            last_activity=last_act,
                            client_ip=item.get("client_ip"),
                            is_permanent=is_perm,
                        )
                        self._sessions[token] = sess
                        count += 1
                except Exception:
                    continue
            if count > 0:
                logger.info(f"从持久化文件 {self.storage_file} 成功恢复 {count} 个活跃 MCP 会话")
        except Exception as e:
            logger.warning(f"加载 MCP 持久化会话失败 ({e})，将使用空会话池")

    def _save_sessions_to_disk(self) -> None:
        """将当前活跃会话原子性刷写至磁盘持久化文件"""
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.storage_file)), exist_ok=True)
            data = {}
            for token, s in self._sessions.items():
                data[token] = {
                    "token": s.token,
                    "user_id": s.user_id,
                    "username": s.username,
                    "is_superuser": s.is_superuser,
                    "is_staff": s.is_staff,
                    "created_at": s.created_at.isoformat(),
                    "last_activity": s.last_activity.isoformat(),
                    "client_ip": s.client_ip,
                    "is_permanent": s.is_permanent,
                }
            tmp_file = f"{self.storage_file}.tmp"
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp_file, self.storage_file)
        except Exception as e:
            logger.warning(f"写入 MCP 持久化会话失败: {e}")

    def authenticate_credentials(
        self, username: str, password: str, client_ip: Optional[str] = None
    ) -> Tuple[bool, str, Optional[str], Optional[Dict[str, Any]]]:
        """
        验证 Django 用户名和密码。
        返回: (是否成功, 消息提示, Token, 用户简要信息)
        """
        if not username or not password:
            return False, "用户名与密码均不能为空", None, None

        # 调用 Django 标准身份验证后端
        user = authenticate(username=username, password=password)
        if user is None:
            return False, f"用户 '{username}' 认证失败：账号不存在或密码错误", None, None

        if not user.is_active:
            return False, f"用户 '{username}' 已被禁用，无法登录", None, None

        token = self.issue_session(user, client_ip=client_ip)

        user_info = {
            "id": user.id,
            "username": user.username,
            "is_superuser": user.is_superuser,
            "is_staff": user.is_staff,
            "permissions_count": len(user.get_all_permissions()),
        }

        logger.info(
            f"用户 '{username}' (ID: {user.id}, superuser: {user.is_superuser}) 成功登录 MCP，分配 Token: {token[:12]}..."
        )
        return True, f"登录成功！当前用户: {username}", token, user_info

    def issue_session(self, user: User, client_ip: Optional[str] = None) -> str:
        """
        为已确认身份的用户签发 MCP 会话凭证。
        账号密码登录与 OAuth 换票都走这里，后续请求只认这个凭证，不再看登录方式。
        """
        token = f"mcp_tok_{secrets.token_urlsafe(24)}"
        now = datetime.datetime.now()
        session = MCPSession(
            token=token,
            user_id=user.id,
            username=user.username,
            is_superuser=user.is_superuser,
            is_staff=user.is_staff,
            created_at=now,
            last_activity=now,
            client_ip=client_ip,
        )
        with self._lock:
            self._prune_expired_sessions()
            self._sessions[token] = session
            self._save_sessions_to_disk()
        return token

    def validate_token(self, token: Optional[str]) -> Optional[MCPSession]:
        """校验 Token 并刷新活跃状态"""
        if not token:
            return None

        with self._lock:
            session = self._sessions.get(token)
        # 惰性注册静态 Token：避免 MCP 先于首次初始化启动时，建号后静态 Token 仍返回 401
        if not session:
            static_token = os.environ.get("MCP_STATIC_ADMIN_TOKEN", "").strip()
            if static_token and hmac.compare_digest(token, static_token):
                self._ensure_static_admin_token()
                with self._lock:
                    session = self._sessions.get(token)
        with self._lock:
            if not session:
                return None

            if session.is_expired(self.timeout_seconds):
                del self._sessions[token]
                self._save_sessions_to_disk()
                logger.info(f"会话 {token[:12]}... 已过期并清理")
                return None

            session.touch()
            return session

    def logout(self, token: Optional[str]) -> bool:
        """注销退出会话"""
        if not token:
            return False
        with self._lock:
            if token in self._sessions:
                user = self._sessions[token].username
                del self._sessions[token]
                self._save_sessions_to_disk()
                logger.info(f"用户 '{user}' 的 MCP 会话已注销: {token[:12]}...")
                return True
        return False

    def bind_session_token(self, session_id: str, token: str) -> None:
        """绑定 SSE/HTTP 会话 ID 与用户 Token，实现跨请求会话状态透明继承"""
        if not session_id or not token:
            return
        with self._lock:
            self._session_tokens[session_id] = token
        logger.info(f"已绑定 Session ID '{session_id[:8]}...' 到 Token '{token[:12]}...'")

    def get_session_token(self, session_id: Optional[str]) -> Optional[str]:
        """根据 Session ID 检索已绑定的 Token"""
        if not session_id:
            return None
        with self._lock:
            return self._session_tokens.get(session_id)

    def unbind_session_token(self, session_id: Optional[str]) -> None:
        """解绑 Session ID"""
        if not session_id:
            return
        with self._lock:
            self._session_tokens.pop(session_id, None)

    def get_current_session(self, explicit_token: Optional[str] = None) -> Optional[MCPSession]:
        """
        根据优先级解析当前会话：
        1. 工具调用时显式传入的 token；
        2. 当前请求上下文中由中间件提取的 current_auth_token；
        3. 当前连接的 session_id 映射的 token。
        """
        # 1. 显式 token 优先
        if explicit_token:
            session = self.validate_token(explicit_token)
            if session:
                return session

        # 2. 上下文 token
        ctx_token = current_auth_token.get()
        if ctx_token:
            session = self.validate_token(ctx_token)
            if session:
                return session

        # 3. 关联的 session_id 绑定 token
        sid = current_session_id.get()
        if sid:
            bound_token = self.get_session_token(sid)
            if bound_token:
                session = self.validate_token(bound_token)
                if session:
                    return session

        return None

    def get_current_user(self, explicit_token: Optional[str] = None) -> Tuple[Optional[User], Optional[str]]:
        """
        获取当前操作用户：
        严格校验显式 token 或上下文 token；未提供或无效凭证一律强拦截阻断，拒绝任何隐式未认证提权！
        """
        session = self.get_current_session(explicit_token)
        if session:
            user = session.get_user()
            if not user:
                return None, f"用户 '{session.username}' 已失效或被禁用，请重新登录。"
            return user, None

        return None, (
            "【安全拦截】当前请求未携带有效身份凭证 (Token) 或凭证已失效。\n"
            "请先完成身份认证后访问 MCP 工具。\n"
            "请在 MCP 请求头 (Authorization: Bearer <token>) 中传入您的凭证，"
            "或先调用 django_auth_login(username='...', password='...') 进行身份认证。"
        )


    def check_model_perm(
        self, user: User, model_cls: type[Model], action: str
    ) -> Tuple[bool, str]:
        """
        检查用户对指定 Django 模型的增删改查权限。
        action 取值: 'view', 'add', 'change', 'delete'

        【性能优化】使用 MCPSession 中缓存的权限集合进行纯内存比对，
        避免 Django 原生 user.has_perm() 每次调用都触发 3-5 条数据库查询
        （auth_permission + auth_user_groups + auth_group_permissions 联表）。
        """
        if user.is_superuser:
            return True, ""

        app_label = model_cls._meta.app_label
        model_name = model_cls._meta.model_name
        perm_code = f"{app_label}.{action}_{model_name}"

        # 尝试从当前会话获取缓存的权限集合（O(1) 内存查找）
        session = self.get_current_session()
        if session and session.user_id == user.id:
            cached_perms = session.get_user_perms()
            if action == "view":
                has_perm = perm_code in cached_perms or f"{app_label}.change_{model_name}" in cached_perms
            else:
                has_perm = perm_code in cached_perms
        else:
            # 回退到 Django 原生查询（仅在会话不匹配时触发）
            if action == "view":
                has_perm = user.has_perm(perm_code) or user.has_perm(
                    f"{app_label}.change_{model_name}"
                )
            else:
                has_perm = user.has_perm(perm_code)

        if not has_perm:
            action_names = {
                "view": "查看 (view)",
                "add": "新增 (add)",
                "change": "修改 (change)",
                "delete": "删除 (delete)",
            }
            act_desc = action_names.get(action, action)
            return False, (
                f"【权限拒绝】用户 '{user.username}' 缺少对模型 '{model_cls.__name__}' "
                f"的 {act_desc} 权限 (需要 '{perm_code}')。"
            )

        return True, ""

    def get_user_accessible_models(
        self, user: User, model_dict: Dict[str, type[Model]]
    ) -> Dict[str, type[Model]]:
        """过滤出当前用户具备至少一项操作权限 (view/add/change/delete) 的模型字典"""
        if user.is_superuser:
            return model_dict

        # 使用缓存权限集合进行批量过滤
        session = self.get_current_session()
        if session and session.user_id == user.id:
            cached_perms = session.get_user_perms()
            accessible = {}
            for name, cls in model_dict.items():
                app_label = cls._meta.app_label
                mn = cls._meta.model_name
                can_access = any(
                    f"{app_label}.{act}_{mn}" in cached_perms
                    for act in ("view", "change", "add", "delete")
                )
                if can_access:
                    accessible[name] = cls
            return accessible

        # 回退：无缓存时使用 Django 原生权限查询
        accessible = {}
        for name, cls in model_dict.items():
            app_label = cls._meta.app_label
            mn = cls._meta.model_name
            can_access = any(
                user.has_perm(f"{app_label}.{act}_{mn}")
                for act in ("view", "change", "add", "delete")
            )
            if can_access:
                accessible[name] = cls
        return accessible

    def _prune_expired_sessions(self) -> None:
        """清理已超时的会话（内部调用，需在锁内执行）"""
        expired_keys = [
            tok
            for tok, sess in self._sessions.items()
            if sess.is_expired(self.timeout_seconds)
        ]
        for tok in expired_keys:
            del self._sessions[tok]


# 单例认证管理器
auth_manager = MCPAuthManager()
