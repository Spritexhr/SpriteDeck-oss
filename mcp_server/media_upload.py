# -*- coding: utf-8 -*-
"""
MCP 短期上传票据、多图/ZIP 暂存区与 HTTP 上传端点。

与 lecture_export.py（.spritedeck 短期下载票据）形成对称架构：
- 暂存目录位于已挂载的 media/mcp_uploads/<ticket_id>/，元数据落盘 meta.json（容器重启不丢）；
- 票据默认 30 分钟有效，超过 24 小时的目录由 cleanup_old_uploads 自动清理；
- 支持三种使用方式：
  1. GET/POST /uploads/<ticket_id>：面向 Gemini 网页端与手机/桌面浏览器的短期拖拽上传页（支持多图自动分批与 ZIP 切图包）；
  2. POST /uploads：面向 Antigravity / Cursor / CLI 脚本的 Bearer 直传 Multipart 端点；
  3. 上传完成后返回极简短引用 upload://<ticket_id>/<file_id>，后续任意 MCP 写入工具凭归属权核验后原子落盘至正式目录。
"""

import asyncio
from dataclasses import dataclass, field
import errno
from html import escape
import io
import json
import logging
import os
from pathlib import Path
import re
import secrets
import shutil
import threading
import time
from typing import Any, Dict, List, Optional, Tuple
import zipfile

from django.conf import settings
from django.db import close_old_connections
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response

from apps.common.services.media_service import (
    ALLOWED_IMAGE_FORMATS,
    MediaValidationError,
    UPLOAD_REF_PREFIX,
    get_max_single_image_bytes,
    validate_image_bytes,
)
from mcp_server.auth import auth_manager

logger = logging.getLogger("mcp_server.media_upload")

UPLOAD_SUBDIR = "mcp_uploads"
UPLOAD_TICKET_TTL_SECONDS = 30 * 60
UPLOAD_MAX_AGE_SECONDS = 24 * 60 * 60
MAX_FILES_PER_SESSION = 100
MAX_TOTAL_BYTES_PER_SESSION = 80 * 1024 * 1024  # 80MB
MAX_ARCHIVE_UPLOAD_BYTES = 200 * 1024 * 1024  # 200MB（仅限 .spritedeck 离线包）
MAX_TOTAL_ARCHIVE_BYTES_PER_SESSION = 400 * 1024 * 1024  # 400MB（单会话离线包累计磁盘上限）
_ARCHIVE_STREAM_CHUNK_BYTES = 1024 * 1024  # 1MB 流式分块读写
MAX_TTL_MINUTES = 120
MIN_TTL_MINUTES = 5

_TICKET_ID_RE = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
_FILE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,64}$")
_ZIP_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}


def upload_root() -> Path:
    """上传暂存根目录，位于已挂载的 MEDIA_ROOT/mcp_uploads。"""
    return Path(settings.MEDIA_ROOT) / UPLOAD_SUBDIR


def _safe_ticket_id(value: str) -> bool:
    return bool(value) and _TICKET_ID_RE.fullmatch(value) is not None


def _safe_file_id(value: str) -> bool:
    return bool(value) and _FILE_ID_RE.fullmatch(value) is not None


def _sanitize_display_name(raw_name: str, fallback: str = "image") -> str:
    """清理展示文件名，保留有意义的题号/子路径线索但杜绝路径穿越与控制字符。"""
    text = str(raw_name or "").replace("\\", "/").strip()
    parts = [p.strip() for p in text.split("/") if p.strip() and p.strip() not in (".", "..")]
    cleaned = "/".join(parts)
    cleaned = "".join(ch for ch in cleaned if ord(ch) >= 32 and ord(ch) != 127)
    if not cleaned:
        return fallback
    return cleaned[:160]


def _is_ignored_zip_entry(member_name: str) -> bool:
    """过滤 macOS / Windows 打包产生的系统垃圾文件。"""
    normalized = member_name.replace("\\", "/").lstrip("/")
    if not normalized or normalized.endswith("/"):
        return True
    parts = [p for p in normalized.split("/") if p]
    if not parts:
        return True
    if any(p == "__MACOSX" for p in parts):
        return True
    base = parts[-1]
    if base.startswith("._") or base in (".DS_Store", "Thumbs.db", "desktop.ini"):
        return True
    return False


def _has_unsafe_zip_path(member_name: str) -> bool:
    """检查 ZIP 成员名是否存在路径穿越或绝对路径。"""
    normalized = member_name.replace("\\", "/")
    if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized):
        return True
    parts = normalized.split("/")
    return any(p == ".." for p in parts)


@dataclass
class UploadSession:
    """一次上传票据对应的会话元数据。"""

    ticket_id: str
    user_id: int
    username: str
    purpose: str
    note: str
    created_at: float
    expires_at: float
    directory: Path
    files: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def total_bytes(self) -> int:
        return sum(int(item.get("size", 0)) for item in self.files)

    @property
    def total_archive_bytes(self) -> int:
        return sum(
            int(item.get("size", 0))
            for item in self.files
            if item.get("kind") == "spritedeck_archive"
        )

    def is_expired(self, now: Optional[float] = None) -> bool:
        current = time.time() if now is None else now
        return self.expires_at <= current

    def to_meta_dict(self) -> Dict[str, Any]:
        return {
            "ticket_id": self.ticket_id,
            "user_id": self.user_id,
            "username": self.username,
            "purpose": self.purpose,
            "note": self.note,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "files": self.files,
        }

    @classmethod
    def from_meta_dict(cls, data: Dict[str, Any], directory: Path) -> "UploadSession":
        return cls(
            ticket_id=str(data["ticket_id"]),
            user_id=int(data["user_id"]),
            username=str(data.get("username") or ""),
            purpose=str(data.get("purpose") or "general"),
            note=str(data.get("note") or ""),
            created_at=float(data.get("created_at") or 0.0),
            expires_at=float(data.get("expires_at") or 0.0),
            directory=directory.resolve(),
            files=list(data.get("files") or []),
        )


class MediaUploadStore:
    """线程安全且持久化到 meta.json 的上传票据存储。"""

    def __init__(self) -> None:
        self._sessions: Dict[str, UploadSession] = {}
        self._lock = threading.RLock()

    def create_session(
        self,
        *,
        user_id: int,
        username: str,
        purpose: str = "general",
        note: str = "",
        ttl_seconds: float = UPLOAD_TICKET_TTL_SECONDS,
        now: Optional[float] = None,
    ) -> UploadSession:
        current = time.time() if now is None else now
        cleanup_old_uploads(now=current)
        ticket_id = secrets.token_urlsafe(24)
        directory = (upload_root() / ticket_id).resolve()
        directory.mkdir(parents=True, exist_ok=True)
        session = UploadSession(
            ticket_id=ticket_id,
            user_id=int(user_id),
            username=str(username or ""),
            purpose=(purpose or "general").strip()[:40] or "general",
            note=(note or "").strip()[:200],
            created_at=current,
            expires_at=current + float(ttl_seconds),
            directory=directory,
            files=[],
        )
        with self._lock:
            self._sessions[ticket_id] = session
            self._persist_locked(session)
        return session

    def get_session(
        self,
        ticket_id: str,
        *,
        allow_expired: bool = False,
        now: Optional[float] = None,
    ) -> Optional[UploadSession]:
        if not _safe_ticket_id(ticket_id):
            return None
        current = time.time() if now is None else now
        with self._lock:
            session = self._sessions.get(ticket_id)
            if session is None:
                session = self._load_from_disk_locked(ticket_id)
                if session is not None:
                    self._sessions[ticket_id] = session
            if session is None:
                return None
            if not allow_expired and session.is_expired(current):
                return None
            return session

    def add_image_bytes(
        self,
        ticket_id: str,
        raw_bytes: bytes,
        original_name: str,
        *,
        now: Optional[float] = None,
    ) -> Dict[str, Any]:
        """校验单张图片并原子写入暂存目录与 meta.json。"""
        current = time.time() if now is None else now
        display_name = _sanitize_display_name(original_name, fallback="upload.png")
        fmt, ext, width, height = validate_image_bytes(raw_bytes, label=f"上传图片「{display_name}」")

        with self._lock:
            session = self.get_session(ticket_id, now=current)
            if session is None:
                raise MediaValidationError("上传票据不存在或已过期，请重新申请上传会话")
            if len(session.files) >= MAX_FILES_PER_SESSION:
                raise MediaValidationError(f"单次上传会话最多支持 {MAX_FILES_PER_SESSION} 张图片")
            if session.total_bytes + len(raw_bytes) > MAX_TOTAL_BYTES_PER_SESSION:
                max_mb = round(MAX_TOTAL_BYTES_PER_SESSION / (1024 * 1024), 1)
                raise MediaValidationError(f"上传会话累计大小超过上限 {max_mb}MB")

            file_id = secrets.token_hex(6)
            stored_name = f"{file_id}{ext}"
            session.directory.mkdir(parents=True, exist_ok=True)
            target_path = (session.directory / stored_name).resolve()
            if target_path.parent != session.directory.resolve():
                raise MediaValidationError("目标存储路径异常")
            target_path.write_bytes(raw_bytes)

            entry = {
                "file_id": file_id,
                "original_name": display_name,
                "stored_name": stored_name,
                "media_ref": f"{UPLOAD_REF_PREFIX}{ticket_id}/{file_id}",
                "format": fmt,
                "width": width,
                "height": height,
                "size": len(raw_bytes),
                "uploaded_at": round(current, 3),
            }
            session.files.append(entry)
            self._persist_locked(session)
            return dict(entry)

    def add_archive_from_path(
        self,
        ticket_id: str,
        temp_path: Path,
        original_name: str,
        *,
        now: Optional[float] = None,
    ) -> Dict[str, Any]:
        """校验磁盘上的临时 .spritedeck 离线包并原子移动至暂存目录（零整包入内存）。"""
        current = time.time() if now is None else now
        display_name = _sanitize_display_name(original_name, fallback="cartridge.spritedeck")
        src = Path(temp_path)
        if src.is_symlink() or not src.is_file():
            raise MediaValidationError(f"离线包「{display_name}」临时文件不存在或非法")

        file_size = src.stat().st_size
        if file_size > MAX_ARCHIVE_UPLOAD_BYTES:
            max_mb = round(MAX_ARCHIVE_UPLOAD_BYTES / (1024 * 1024), 1)
            raise MediaValidationError(f"离线包「{display_name}」体积超过上限 {max_mb}MB")
        if file_size <= 0 or not zipfile.is_zipfile(src):
            raise MediaValidationError(f"离线包「{display_name}」损坏或不是有效的 .spritedeck 归档文件")

        with self._lock:
            session = self.get_session(ticket_id, now=current)
            if session is None:
                raise MediaValidationError("上传票据不存在或已过期，请重新申请上传会话")
            if len(session.files) >= MAX_FILES_PER_SESSION:
                raise MediaValidationError(f"单次上传会话最多支持 {MAX_FILES_PER_SESSION} 个文件")
            if session.total_archive_bytes + file_size > MAX_TOTAL_ARCHIVE_BYTES_PER_SESSION:
                max_total_mb = round(MAX_TOTAL_ARCHIVE_BYTES_PER_SESSION / (1024 * 1024), 1)
                raise MediaValidationError(f"上传会话离线包累计体积超过上限 {max_total_mb}MB")

            file_id = secrets.token_hex(6)
            stored_name = f"{file_id}.spritedeck"
            session.directory.mkdir(parents=True, exist_ok=True)
            target_path = (session.directory / stored_name).resolve()
            if target_path.parent != session.directory.resolve():
                raise MediaValidationError("目标存储路径异常")
            try:
                os.replace(src, target_path)
            except OSError as exc:
                if exc.errno != errno.EXDEV:
                    raise
                shutil.copyfile(src, target_path)
                src.unlink(missing_ok=True)

            entry = {
                "file_id": file_id,
                "original_name": display_name,
                "stored_name": stored_name,
                "media_ref": f"{UPLOAD_REF_PREFIX}{ticket_id}/{file_id}",
                "kind": "spritedeck_archive",
                "format": "SPRITEDECK",
                "width": 0,
                "height": 0,
                "size": file_size,
                "uploaded_at": round(current, 3),
            }
            session.files.append(entry)
            self._persist_locked(session)
            return dict(entry)

    def add_archive_file(
        self,
        ticket_id: str,
        raw_bytes: bytes,
        original_name: str,
        *,
        now: Optional[float] = None,
    ) -> Dict[str, Any]:
        """校验内存字节形式的 .spritedeck 离线归档包并原子落盘（兼容旧调用）。"""
        current = time.time() if now is None else now
        display_name = _sanitize_display_name(original_name, fallback="cartridge.spritedeck")
        if len(raw_bytes) > MAX_ARCHIVE_UPLOAD_BYTES:
            max_mb = round(MAX_ARCHIVE_UPLOAD_BYTES / (1024 * 1024), 1)
            raise MediaValidationError(f"离线包「{display_name}」体积超过上限 {max_mb}MB")
        if not raw_bytes:
            raise MediaValidationError(f"离线包「{display_name}」损坏或不是有效的 .spritedeck 归档文件")

        session = self.get_session(ticket_id, now=current)
        if session is None:
            raise MediaValidationError("上传票据不存在或已过期，请重新申请上传会话")
        if session.total_archive_bytes + len(raw_bytes) > MAX_TOTAL_ARCHIVE_BYTES_PER_SESSION:
            max_total_mb = round(MAX_TOTAL_ARCHIVE_BYTES_PER_SESSION / (1024 * 1024), 1)
            raise MediaValidationError(f"上传会话离线包累计体积超过上限 {max_total_mb}MB")

        session.directory.mkdir(parents=True, exist_ok=True)
        tmp_path = (session.directory / f".upload.{secrets.token_hex(8)}.tmp").resolve()
        if tmp_path.parent != session.directory.resolve():
            raise MediaValidationError("目标存储路径异常")
        try:
            tmp_path.write_bytes(raw_bytes)
            return self.add_archive_from_path(ticket_id, tmp_path, display_name, now=current)
        finally:
            tmp_path.unlink(missing_ok=True)

    def resolve_file_entry(
        self,
        ticket_id: str,
        file_id: str,
        *,
        user: Any,
        now: Optional[float] = None,
    ) -> Tuple[Path, Dict[str, Any]]:
        """校验票据、租户归属与文件真实路径，返回 (绝对路径, 文件元数据)。"""
        if not _safe_ticket_id(ticket_id) or not _safe_file_id(file_id):
            raise MediaValidationError("无效的上传图片引用格式，应为 upload://<ticket_id>/<file_id>")

        current = time.time() if now is None else now
        with self._lock:
            session = self.get_session(ticket_id, allow_expired=True, now=current)
            if session is None:
                raise MediaValidationError("上传票据不存在或已被清理，请重新上传图片")
            if session.is_expired(current):
                raise MediaValidationError("上传票据已过期，请调用 django_create_upload_session 重新申请上传链接")

            if user is None:
                raise MediaValidationError("【安全越权拦截】无法核验上传票据的调用者身份")
            if not getattr(user, "is_superuser", False) and getattr(user, "id", None) != session.user_id:
                raise MediaValidationError("【安全越权拦截】无权引用属于其他用户的上传票据图片")

            matched = next((item for item in session.files if item.get("file_id") == file_id), None)
            if matched is None:
                raise MediaValidationError(f"上传会话中不存在文件 ID={file_id}")
            directory = session.directory
            stored_name = str(matched.get("stored_name") or "")

        if not stored_name or "/" in stored_name or "\\" in stored_name or ".." in stored_name:
            raise MediaValidationError("暂存文件名非法")

        candidate = directory / stored_name
        if candidate.is_symlink() or not candidate.is_file():
            raise MediaValidationError(f"暂存图片文件已丢失（file_id={file_id}），请重新上传")
        resolved = candidate.resolve()
        root = directory.resolve()
        try:
            resolved.relative_to(root)
        except ValueError as exc:
            raise MediaValidationError("暂存文件路径越界") from exc
        if resolved.parent != root:
            raise MediaValidationError("暂存文件路径非法")
        return resolved, dict(matched)

    def clear(self) -> None:
        """清空内存缓存，供自动化测试隔离使用。"""
        with self._lock:
            self._sessions.clear()

    def _persist_locked(self, session: UploadSession) -> None:
        meta_path = session.directory / "meta.json"
        tmp_path = session.directory / f".meta.{secrets.token_hex(4)}.tmp"
        tmp_path.write_text(
            json.dumps(session.to_meta_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(tmp_path, meta_path)

    def _load_from_disk_locked(self, ticket_id: str) -> Optional[UploadSession]:
        directory = upload_root() / ticket_id
        meta_path = directory / "meta.json"
        if directory.is_symlink() or not directory.is_dir():
            return None
        if meta_path.is_symlink() or not meta_path.is_file():
            return None
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or data.get("ticket_id") != ticket_id:
                return None
            return UploadSession.from_meta_dict(data, directory)
        except Exception as exc:
            logger.warning("读取上传票据元数据失败 ticket=%s: %s", ticket_id, exc)
            return None


upload_store = MediaUploadStore()


def parse_upload_ref(ref: str) -> Tuple[str, str]:
    """解析 upload://<ticket_id>/<file_id> 引用。"""
    text = (ref or "").strip()
    if not text.startswith(UPLOAD_REF_PREFIX):
        raise MediaValidationError("上传图片引用必须以 upload:// 开头")
    body = text[len(UPLOAD_REF_PREFIX):].strip("/")
    parts = body.split("/")
    if len(parts) != 2 or not _safe_ticket_id(parts[0]) or not _safe_file_id(parts[1]):
        raise MediaValidationError(f"上传图片引用格式非法: {ref[:80]}，正确格式为 upload://<ticket_id>/<file_id>")
    return parts[0], parts[1]


def load_staged_image(ref: str, *, user: Any) -> Tuple[bytes, str]:
    """根据 upload://<ticket>/<file_id> 核验归属权并返回 (原始图片字节, 原始展示名)。"""
    ticket_id, file_id = parse_upload_ref(ref)
    path, meta = upload_store.resolve_file_entry(ticket_id, file_id, user=user)
    return path.read_bytes(), str(meta.get("original_name") or meta.get("stored_name") or "image.png")


def resolve_staged_archive_path(ref: str, *, user: Any) -> Path:
    """根据 upload://<ticket>/<file_id> 严格核验归属权与类型，返回暂存 .spritedeck 路径。"""
    ticket_id, file_id = parse_upload_ref(ref)
    path, meta = upload_store.resolve_file_entry(ticket_id, file_id, user=user)
    if meta.get("kind") != "spritedeck_archive" and path.suffix.lower() != ".spritedeck":
        raise MediaValidationError("指定的上传引用不是 .spritedeck 离线包文件")
    return path


def cleanup_old_uploads(
    root: Optional[Path] = None,
    *,
    max_age_seconds: int = UPLOAD_MAX_AGE_SECONDS,
    now: Optional[float] = None,
) -> int:
    """删除上传根目录下修改时间早于保留期的票据目录。非票据格式目录不碰。"""
    target = upload_root() if root is None else root
    if not target.is_dir():
        return 0
    current = time.time() if now is None else now
    removed = 0
    for child in list(target.iterdir()):
        if child.is_symlink() or not child.is_dir() or not _safe_ticket_id(child.name):
            continue
        try:
            mtime = child.stat().st_mtime
        except OSError:
            continue
        if mtime >= current - max_age_seconds:
            continue
        try:
            shutil.rmtree(child)
            removed += 1
        except OSError as exc:
            logger.warning("清理过期上传暂存目录失败 %s: %s", child, exc)
    return removed


def ingest_zip_bytes(
    ticket_id: str,
    zip_bytes: bytes,
    zip_filename: str = "archive.zip",
    *,
    now: Optional[float] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, str]]]:
    """
    安全解压 ZIP 切图包并批量入库至上传暂存区。
    内置 Zip Slip 防护、Zip Bomb 流式字节上限控制、系统垃圾文件过滤与真实图片魔数校验。
    """
    if len(zip_bytes) > MAX_TOTAL_BYTES_PER_SESSION:
        max_mb = round(MAX_TOTAL_BYTES_PER_SESSION / (1024 * 1024), 1)
        raise MediaValidationError(f"ZIP 压缩包体积超过上限 {max_mb}MB")

    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile as exc:
        raise MediaValidationError(f"压缩包「{zip_filename}」损坏或不是有效的 ZIP 文件") from exc

    uploaded: List[Dict[str, Any]] = []
    skipped: List[Dict[str, str]] = []
    max_single = get_max_single_image_bytes()
    extracted_total = 0

    with zf:
        infos = sorted(zf.infolist(), key=lambda item: item.filename)
        for info in infos:
            raw_member = info.filename
            if info.is_dir() or _is_ignored_zip_entry(raw_member):
                continue
            if _has_unsafe_zip_path(raw_member):
                skipped.append({"filename": raw_member[:120], "reason": "非法路径（含越界或绝对路径）已跳过"})
                continue

            display_name = _sanitize_display_name(raw_member, fallback="image.png")
            suffix = Path(display_name).suffix.lower()
            if suffix not in _ZIP_IMAGE_EXTS:
                skipped.append({"filename": display_name, "reason": "非图片文件，已跳过"})
                continue

            # 流式限额读取，严防伪造 ZIP 头 file_size 的 Zip Bomb
            buf = bytearray()
            with zf.open(info, "r") as stream:
                while True:
                    chunk = stream.read(65536)
                    if not chunk:
                        break
                    buf.extend(chunk)
                    if len(buf) > max_single:
                        max_mb = round(max_single / (1024 * 1024), 1)
                        raise MediaValidationError(
                            f"ZIP 内图片「{display_name}」解压后超过单图上限 {max_mb}MB"
                        )
                    if extracted_total + len(buf) > MAX_TOTAL_BYTES_PER_SESSION:
                        max_total_mb = round(MAX_TOTAL_BYTES_PER_SESSION / (1024 * 1024), 1)
                        raise MediaValidationError(
                            f"ZIP 累计解压体积超过会话上限 {max_total_mb}MB，已中止解压"
                        )
            extracted_total += len(buf)
            try:
                entry = upload_store.add_image_bytes(
                    ticket_id,
                    bytes(buf),
                    display_name,
                    now=now,
                )
                uploaded.append(entry)
            except MediaValidationError as exc:
                # 若命中会话配额/过期错误直接上抛；若仅单张坏图则记录跳过原因或按配额失败
                msg = str(exc)
                if "上限" in msg or "过期" in msg or "不存在" in msg:
                    raise
                skipped.append({"filename": display_name, "reason": msg})

    if not uploaded and not skipped:
        raise MediaValidationError(f"压缩包「{zip_filename}」内未找到有效图片文件")
    return uploaded, skipped


async def _read_upload_limited(upload_file: Any, max_bytes: int, label: str) -> bytes:
    """分块读取 Starlette UploadFile，避免恶意超大单包打爆内存。"""
    buf = bytearray()
    while True:
        chunk = await upload_file.read(65536)
        if not chunk:
            break
        buf.extend(chunk)
        if len(buf) > max_bytes:
            max_mb = round(max_bytes / (1024 * 1024), 1)
            raise MediaValidationError(f"文件「{label}」体积超过上限 {max_mb}MB")
    return bytes(buf)


async def _stream_upload_to_temp(
    upload_file: Any,
    target_dir: Path,
    max_bytes: int,
    label: str,
    *,
    remaining_session_bytes: Optional[int] = None,
) -> Path:
    """分块流式写入磁盘临时文件，避免大体积 .spritedeck 整包读入内存触发 OOM。"""
    target_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = (target_dir / f".upload.{secrets.token_hex(8)}.tmp").resolve()
    if tmp_path.parent != target_dir.resolve():
        raise MediaValidationError("目标存储路径异常")

    total = 0
    fh = open(tmp_path, "wb")
    try:
        while True:
            chunk = await upload_file.read(_ARCHIVE_STREAM_CHUNK_BYTES)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                max_mb = round(max_bytes / (1024 * 1024), 1)
                raise MediaValidationError(f"离线包「{label}」体积超过上限 {max_mb}MB")
            if remaining_session_bytes is not None and total > remaining_session_bytes:
                max_total_mb = round(MAX_TOTAL_ARCHIVE_BYTES_PER_SESSION / (1024 * 1024), 1)
                raise MediaValidationError(f"上传会话离线包累计体积超过上限 {max_total_mb}MB")
            await asyncio.to_thread(fh.write, chunk)
        await asyncio.to_thread(fh.flush)
    except BaseException:
        fh.close()
        tmp_path.unlink(missing_ok=True)
        raise
    else:
        fh.close()
    return tmp_path


def user_can_upload_media(user: Any) -> Tuple[bool, str]:
    """判断用户是否拥有任意可传图模型的写权限（错题 / 真题 / 学科笔记）。"""
    if user is None:
        return False, "请先认证后再创建上传会话。"
    if getattr(user, "is_superuser", False):
        return True, ""

    from exams.models import ExamQuestion, MistakeRecord, SubjectSpark

    for model_cls in (MistakeRecord, ExamQuestion, SubjectSpark):
        for action in ("add", "change"):
            ok, _ = auth_manager.check_model_perm(user, model_cls, action)
            if ok:
                return True, ""
    return False, (
        f"【权限拒绝】用户 '{getattr(user, 'username', '')}' 不具备错题、真题或学科笔记的写入权限，无法创建图片上传会话。"
    )


def format_session_summary(session: UploadSession, *, now: Optional[float] = None) -> Dict[str, Any]:
    """序列化会话详情供 MCP 工具或上传页消费（紧凑低 Token）。"""
    current = time.time() if now is None else now
    remaining = max(0, int(session.expires_at - current))
    compact_files = [
        {
            "file_id": item["file_id"],
            "filename": item["original_name"],
            "media_ref": item["media_ref"],
            "format": item.get("format", ""),
            "width": item.get("width", 0),
            "height": item.get("height", 0),
            "size": item.get("size", 0),
        }
        for item in session.files
    ]
    return {
        "success": True,
        "ticket_id": session.ticket_id,
        "purpose": session.purpose,
        "note": session.note,
        "expired": remaining <= 0,
        "expires_in_seconds": remaining,
        "total_files": len(compact_files),
        "total_bytes": session.total_bytes,
        "files": compact_files,
    }


def _json_response(payload: Dict[str, Any], status: int = 200) -> JSONResponse:
    resp = JSONResponse(payload, status_code=status)
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Pragma"] = "no-cache"
    return resp


def _upload_csp(nonce: str) -> str:
    return (
        "default-src 'none'; "
        "style-src 'unsafe-inline'; "
        f"script-src 'nonce-{nonce}'; "
        "connect-src 'self'; "
        "img-src 'self' blob: data:; "
        "form-action 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'none'"
    )


def _render_upload_page_html(session: UploadSession, nonce: str) -> str:
    """渲染零外部依赖、移动/桌面自适应的极简拖拽与 ZIP 分批上传页面。"""
    remaining_min = max(1, int((session.expires_at - time.time()) // 60))
    note_text = escape(session.note or "请拖入或选择需要上传的图片 / ZIP 切图包")
    ticket_escaped = escape(session.ticket_id, quote=True)
    max_single_mb = round(get_max_single_image_bytes() / (1024 * 1024), 1)
    max_total_mb = round(MAX_TOTAL_BYTES_PER_SESSION / (1024 * 1024), 1)

    initial_files_json = json.dumps(
        [
            {
                "filename": item.get("original_name", ""),
                "size": item.get("size", 0),
                "width": item.get("width", 0),
                "height": item.get("height", 0),
                "media_ref": item.get("media_ref", ""),
            }
            for item in session.files
        ],
        ensure_ascii=False,
    ).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>轻灵题库 SpriteDeck · 图片快速上传</title>
  <style>
    :root {{
      --bg: #f8fafc; --card: #ffffff; --border: #e2e8f0; --text: #0f172a;
      --muted: #64748b; --primary: #2563eb; --primary-hover: #1d4ed8;
      --ok-bg: #ecfdf5; --ok-text: #065f46; --err-bg: #fef2f2; --err-text: #991b1b;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; padding: 24px 16px; background: var(--bg); color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
      line-height: 1.5;
    }}
    .wrap {{ max-width: 680px; margin: 0 auto; }}
    .card {{
      background: var(--card); border: 1px solid var(--border); border-radius: 14px;
      padding: 24px; box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
    }}
    h1 {{ margin: 0 0 6px; font-size: 20px; }}
    .meta {{ color: var(--muted); font-size: 13px; margin: 0 0 18px; }}
    .dropzone {{
      border: 2px dashed #94a3b8; border-radius: 12px; padding: 34px 18px;
      text-align: center; cursor: pointer; transition: all 0.15s ease; background: #f8fafc;
    }}
    .dropzone.dragover {{ border-color: var(--primary); background: #eff6ff; }}
    .dropzone strong {{ display: block; font-size: 16px; margin-bottom: 6px; }}
    .dropzone span {{ color: var(--muted); font-size: 13px; }}
    .actions {{ display: flex; gap: 10px; margin-top: 14px; flex-wrap: wrap; }}
    button {{
      border: none; border-radius: 8px; padding: 10px 16px; font-size: 14px; cursor: pointer;
      background: var(--primary); color: #fff; font-weight: 500;
    }}
    button:hover {{ background: var(--primary-hover); }}
    button:disabled {{ opacity: 0.55; cursor: not-allowed; }}
    .progress-wrap {{ margin-top: 16px; display: none; }}
    .bar {{ height: 8px; background: #e2e8f0; border-radius: 999px; overflow: hidden; }}
    .bar-fill {{ height: 100%; width: 0%; background: var(--primary); transition: width 0.2s ease; }}
    .status {{
      margin-top: 14px; padding: 12px 14px; border-radius: 10px; font-size: 14px; display: none;
    }}
    .status.ok {{ display: block; background: var(--ok-bg); color: var(--ok-text); }}
    .status.err {{ display: block; background: var(--err-bg); color: var(--err-text); }}
    .list-title {{ margin: 20px 0 8px; font-size: 14px; font-weight: 600; color: #334155; }}
    ul.files {{
      list-style: none; padding: 0; margin: 0; border: 1px solid var(--border);
      border-radius: 10px; max-height: 320px; overflow-y: auto;
    }}
    ul.files li {{
      display: flex; justify-content: space-between; align-items: center; gap: 12px;
      padding: 9px 12px; border-bottom: 1px solid var(--border); font-size: 13px;
    }}
    ul.files li:last-child {{ border-bottom: none; }}
    .fname {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 500; }}
    .finfo {{ color: var(--muted); white-space: nowrap; font-size: 12px; }}
    .empty {{ color: var(--muted); font-size: 13px; padding: 14px; text-align: center; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <h1>轻灵题库 SpriteDeck · 图片快速上传</h1>
      <p class="meta">
        任务说明：{note_text}<br>
        有效期约 {remaining_min} 分钟 · 支持 PNG / JPG / WEBP / GIF / BMP、.zip 切图包及 .spritedeck 离线包（单图 ≤ {max_single_mb}MB，图片总计 ≤ {max_total_mb}MB / {MAX_FILES_PER_SESSION} 项）
      </p>

      <div id="dropzone" class="dropzone" tabindex="0" role="button" aria-label="选择或拖拽图片、ZIP 切图包或 .spritedeck 离线包">
        <strong>点击选择或拖拽图片 / ZIP 切图包 / .spritedeck 离线包到这里</strong>
        <span>多张图片将自动分批并发上传，避免超过网关单次大小限制</span>
        <input id="fileInput" type="file" multiple accept="image/*,.zip,application/zip,.spritedeck,application/vnd.spritedeck.cartridge+zip" hidden>
      </div>

      <div class="actions">
        <button id="pickBtn" type="button">选择图片、ZIP 或 .spritedeck 包</button>
      </div>

      <div id="progressWrap" class="progress-wrap">
        <div class="bar"><div id="barFill" class="bar-fill"></div></div>
        <div id="progressText" class="meta" style="margin-top:6px;">准备上传...</div>
      </div>

      <div id="statusBox" class="status"></div>

      <div class="list-title">已上传图片（<span id="fileCount">0</span> 张）</div>
      <ul id="fileList" class="files"></ul>
    </div>
  </div>

  <script nonce="{escape(nonce)}">
    (function() {{
      const uploadEndpoint = "/uploads/{ticket_escaped}";
      const dropzone = document.getElementById("dropzone");
      const fileInput = document.getElementById("fileInput");
      const pickBtn = document.getElementById("pickBtn");
      const progressWrap = document.getElementById("progressWrap");
      const barFill = document.getElementById("barFill");
      const progressText = document.getElementById("progressText");
      const statusBox = document.getElementById("statusBox");
      const fileList = document.getElementById("fileList");
      const fileCount = document.getElementById("fileCount");

      let uploadedFiles = {initial_files_json};

      function fmtSize(bytes) {{
        if (!bytes) return "0 B";
        if (bytes < 1024) return bytes + " B";
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
        return (bytes / (1024 * 1024)).toFixed(2) + " MB";
      }}

      function renderList() {{
        fileCount.textContent = String(uploadedFiles.length);
        fileList.innerHTML = "";
        if (!uploadedFiles.length) {{
          const li = document.createElement("li");
          li.className = "empty";
          li.textContent = "尚未上传任何图片";
          fileList.appendChild(li);
          return;
        }}
        for (const item of uploadedFiles) {{
          const li = document.createElement("li");
          const nameEl = document.createElement("span");
          nameEl.className = "fname";
          nameEl.textContent = item.filename || "image";
          const infoEl = document.createElement("span");
          infoEl.className = "finfo";
          const dims = (item.width && item.height) ? (item.width + "×" + item.height + " · ") : "";
          infoEl.textContent = dims + fmtSize(item.size);
          li.appendChild(nameEl);
          li.appendChild(infoEl);
          fileList.appendChild(li);
        }}
      }}

      function setStatus(kind, message) {{
        statusBox.className = "status " + kind;
        statusBox.textContent = message;
      }}

      function buildBatches(fileArray) {{
        const batches = [];
        let current = [];
        let currentBytes = 0;
        const maxBatchFiles = 4;
        const maxBatchBytes = 8 * 1024 * 1024;
        for (const f of fileArray) {{
          const lower = (f.name || "").toLowerCase();
          const isBundle = lower.endsWith(".zip") || lower.endsWith(".spritedeck");
          if (isBundle) {{
            if (current.length) {{ batches.push(current); current = []; currentBytes = 0; }}
            batches.push([f]);
            continue;
          }}
          if (current.length >= maxBatchFiles || (current.length > 0 && currentBytes + f.size > maxBatchBytes)) {{
            batches.push(current);
            current = [];
            currentBytes = 0;
          }}
          current.push(f);
          currentBytes += f.size;
        }}
        if (current.length) batches.push(current);
        return batches;
      }}

      async function handleFiles(fileListObj) {{
        const files = Array.from(fileListObj || []);
        if (!files.length) return;

        pickBtn.disabled = true;
        progressWrap.style.display = "block";
        statusBox.className = "status";
        statusBox.textContent = "";

        const batches = buildBatches(files);
        let addedCount = 0;
        let skippedCount = 0;

        try {{
          for (let i = 0; i < batches.length; i++) {{
            const batch = batches[i];
            const pct = Math.round((i / batches.length) * 100);
            barFill.style.width = pct + "%";
            progressText.textContent = "正在上传第 " + (i + 1) + " / " + batches.length + " 批（" + batch.map(f => f.name).join(", ") + "）...";

            const form = new FormData();
            for (const f of batch) {{
              form.append("files", f, f.name);
            }}

            const resp = await fetch(uploadEndpoint, {{ method: "POST", body: form }});
            if (resp.status === 413) {{
              throw new Error("请求体超过网关大小限制（413）。若您上传的是超大 ZIP 压缩包，请解压后直接全选图片拖入，页面将自动分批上传。");
            }}
            const data = await resp.json().catch(() => ({{ success: false, error: "服务端返回异常 (HTTP " + resp.status + ")" }}));
            if (!resp.ok || !data.success) {{
              throw new Error(data.error || ("上传失败 (HTTP " + resp.status + ")"));
            }}
            if (Array.isArray(data.uploaded)) {{
              for (const item of data.uploaded) {{
                uploadedFiles.push({{
                  filename: item.filename || item.original_name,
                  size: item.size,
                  width: item.width,
                  height: item.height,
                  media_ref: item.media_ref
                }});
                addedCount++;
              }}
            }}
            if (Array.isArray(data.skipped)) {{
              skippedCount += data.skipped.length;
            }}
            renderList();
          }}

          barFill.style.width = "100%";
          progressText.textContent = "全部批次传输完成";
          const skipHint = skippedCount ? ("，已跳过 " + skippedCount + " 个非图片/无效项") : "";
          setStatus("ok", "✅ 本次成功上传 " + addedCount + " 张图片" + skipHint + "（会话共 " + uploadedFiles.length + " 张）。请回到 AI 对话告知「已上传」继续入库！");
        }} catch (err) {{
          setStatus("err", "❌ " + (err && err.message ? err.message : String(err)));
        }} finally {{
          pickBtn.disabled = false;
          fileInput.value = "";
        }}
      }}

      pickBtn.addEventListener("click", () => fileInput.click());
      dropzone.addEventListener("click", () => fileInput.click());
      fileInput.addEventListener("change", (e) => handleFiles(e.target.files));
      dropzone.addEventListener("dragover", (e) => {{ e.preventDefault(); dropzone.classList.add("dragover"); }});
      dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
      dropzone.addEventListener("drop", (e) => {{
        e.preventDefault();
        dropzone.classList.remove("dragover");
        handleFiles(e.dataTransfer.files);
      }});

      renderList();
    }})();
  </script>
</body>
</html>
"""


def _render_error_page(message: str, status: int = 404) -> HTMLResponse:
    nonce = secrets.token_urlsafe(12)
    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>上传链接不可用</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; max-width: 34rem; margin: 3rem auto; padding: 0 1rem; color: #0f172a; }}
    .box {{ border: 1px solid #fecaca; background: #fef2f2; color: #991b1b; padding: 18px 20px; border-radius: 12px; }}
  </style>
</head>
<body>
  <div class="box">
    <h2 style="margin-top:0;">上传链接不可用</h2>
    <p>{escape(message)}</p>
  </div>
</body>
</html>"""
    resp = HTMLResponse(html, status_code=status)
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Content-Security-Policy"] = _upload_csp(nonce)
    return resp


async def _process_multipart_into_session(request: Request, ticket_id: str) -> Response:
    """解析 multipart/form-data 请求中的单图/多图/ZIP 并存入指定上传会话。"""
    try:
        form = await request.form(max_files=MAX_FILES_PER_SESSION + 20)
    except Exception as exc:
        return _json_response({"success": False, "error": f"解析上传表单失败: {exc}"}, status=400)

    uploaded_entries: List[Dict[str, Any]] = []
    skipped_entries: List[Dict[str, str]] = []
    max_single = get_max_single_image_bytes()
    file_parts: List[Any] = []

    try:
        for _key, value in form.multi_items():
            if hasattr(value, "read") and hasattr(value, "filename"):
                file_parts.append(value)

        if not file_parts:
            return _json_response(
                {"success": False, "error": "未检测到上传文件，请使用 multipart/form-data 字段名 files 或 file 提交图片或 ZIP"},
                status=400,
            )

        for part in file_parts:
            fname = str(getattr(part, "filename", "") or "upload.png").strip()
            ctype = str(getattr(part, "content_type", "") or "").lower()
            is_spritedeck = fname.lower().endswith(".spritedeck")
            is_zip = (not is_spritedeck) and (fname.lower().endswith(".zip") or "zip" in ctype)

            if is_spritedeck:
                session = await asyncio.to_thread(upload_store.get_session, ticket_id)
                if session is None:
                    raise MediaValidationError("上传票据不存在或已过期，请重新申请上传会话")
                remaining_archive = MAX_TOTAL_ARCHIVE_BYTES_PER_SESSION - session.total_archive_bytes
                if remaining_archive <= 0:
                    max_total_mb = round(MAX_TOTAL_ARCHIVE_BYTES_PER_SESSION / (1024 * 1024), 1)
                    raise MediaValidationError(f"上传会话离线包累计体积超过上限 {max_total_mb}MB")
                tmp_path = await _stream_upload_to_temp(
                    part,
                    session.directory,
                    MAX_ARCHIVE_UPLOAD_BYTES,
                    fname,
                    remaining_session_bytes=remaining_archive,
                )
                try:
                    entry = await asyncio.to_thread(
                        upload_store.add_archive_from_path,
                        ticket_id,
                        tmp_path,
                        fname,
                    )
                finally:
                    tmp_path.unlink(missing_ok=True)
                uploaded_entries.append(entry)
            elif is_zip:
                raw_bytes = await _read_upload_limited(part, MAX_TOTAL_BYTES_PER_SESSION, fname)
                z_up, z_skip = await asyncio.to_thread(ingest_zip_bytes, ticket_id, raw_bytes, fname)
                uploaded_entries.extend(z_up)
                skipped_entries.extend(z_skip)
            else:
                raw_bytes = await _read_upload_limited(part, max_single, fname)
                entry = await asyncio.to_thread(upload_store.add_image_bytes, ticket_id, raw_bytes, fname)
                uploaded_entries.append(entry)
    except MediaValidationError as exc:
        return _json_response({"success": False, "error": str(exc)}, status=400)
    except Exception as exc:
        logger.exception("处理图片上传失败 ticket=%s", ticket_id)
        return _json_response({"success": False, "error": f"上传处理异常: {type(exc).__name__}: {exc}"}, status=500)
    finally:
        await form.close()

    session = await asyncio.to_thread(upload_store.get_session, ticket_id)
    compact_uploaded = [
        {
            "file_id": item["file_id"],
            "filename": item["original_name"],
            "media_ref": item["media_ref"],
            "format": item.get("format", ""),
            "width": item.get("width", 0),
            "height": item.get("height", 0),
            "size": item.get("size", 0),
        }
        for item in uploaded_entries
    ]
    return _json_response(
        {
            "success": True,
            "ticket_id": ticket_id,
            "uploaded_count": len(compact_uploaded),
            "uploaded": compact_uploaded,
            "skipped": skipped_entries,
            "total_files": len(session.files) if session else len(compact_uploaded),
        },
        status=200,
    )


async def serve_upload_page(request: Request) -> Response:
    """GET /uploads/<ticket_id>：票据有效时展示浏览器拖拽/ZIP 上传页面。"""
    ticket_id = request.path_params.get("ticket_id", "")
    session = await asyncio.to_thread(upload_store.get_session, ticket_id)
    if session is None:
        return _render_error_page("上传票据不存在或已过期，请回到对话让 AI 重新生成上传链接。", status=404)

    nonce = secrets.token_urlsafe(16)
    html = _render_upload_page_html(session, nonce)
    resp = HTMLResponse(html, status_code=200)
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Content-Security-Policy"] = _upload_csp(nonce)
    return resp


async def handle_ticket_upload(request: Request) -> Response:
    """POST /uploads/<ticket_id>：凭短期票据接收多图或 ZIP 上传。"""
    ticket_id = request.path_params.get("ticket_id", "")
    session = await asyncio.to_thread(upload_store.get_session, ticket_id)
    if session is None:
        return _json_response({"success": False, "error": "上传票据不存在或已过期"}, status=404)
    return await _process_multipart_into_session(request, ticket_id)


async def handle_direct_upload(request: Request) -> Response:
    """
    POST /uploads：受 Authorization Bearer/Basic 保护的一步直传接口。
    适用于 Antigravity / Cursor / CLI 脚本，零 Token 消耗直接拿回 upload:// 引用清单。
    支持可选查询参数 ?ticket_id=<id> 向自己已创建的会话追加图片。
    """
    def _auth_and_session():
        close_old_connections()
        try:
            user, err = auth_manager.get_current_user()
            if not user:
                return None, None, (401, err or "未认证")
            allowed, perm_msg = user_can_upload_media(user)
            if not allowed:
                return None, None, (403, perm_msg)

            req_ticket = (request.query_params.get("ticket_id") or "").strip()
            if req_ticket:
                existing = upload_store.get_session(req_ticket)
                if existing is None:
                    return None, None, (404, "指定的 ticket_id 不存在或已过期")
                if not user.is_superuser and existing.user_id != user.id:
                    return None, None, (403, "【安全越权拦截】无权向属于其他用户的上传会话写入文件")
                return user, existing, None

            purpose = (request.query_params.get("purpose") or "direct").strip()[:40]
            note = (request.query_params.get("note") or "").strip()[:200]
            session = upload_store.create_session(
                user_id=user.id,
                username=user.username,
                purpose=purpose,
                note=note,
            )
            return user, session, None
        finally:
            close_old_connections()

    user, session, err_info = await asyncio.to_thread(_auth_and_session)
    if err_info is not None:
        code, msg = err_info
        return _json_response({"success": False, "error": msg}, status=code)

    return await _process_multipart_into_session(request, session.ticket_id)
