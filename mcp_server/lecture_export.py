# -*- coding: utf-8 -*-
"""
.spritedeck 离线卡带包的短期下载票据（OSS 精简纯 Python 版，零 Pandoc 依赖）。

导出文件放在已挂载的 media/lecture_exports/<export_id>/。
票据只存在于当前 MCP 进程内存中，约 30 分钟有效；超过 24 小时的目录会被清理。
下载地址只带短期票据，不带长期凭证。
"""
import logging
import re
import secrets
import shutil
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from urllib.parse import quote

from django.conf import settings
from starlette.responses import FileResponse, Response

logger = logging.getLogger("mcp_server.lecture_export")

TICKET_TTL_SECONDS = 30 * 60
EXPORT_MAX_AGE_SECONDS = 24 * 60 * 60
EXPORT_SUBDIR = "lecture_exports"
ARCHIVE_MEDIA_TYPE = "application/vnd.spritedeck.cartridge+zip"
_EXPORT_MEDIA_TYPES = {
    ".spritedeck": ARCHIVE_MEDIA_TYPE,
}
_EXPORT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{16,128}$")


@dataclass
class ExportTicket:
    """一次导出对应的可下载文件名单。"""

    export_id: str
    directory: Path
    filenames: frozenset
    expires_at: float


class LectureExportStore:
    """进程内票据表。同一 MCP 进程里的导出工具和下载路由共用它。"""

    def __init__(self) -> None:
        self._tickets: dict[str, ExportTicket] = {}
        self._lock = threading.Lock()

    def remember(
        self,
        export_id: str,
        directory: Path,
        filenames: list[str],
        *,
        ttl_seconds: float = TICKET_TTL_SECONDS,
        now: Optional[float] = None,
    ) -> ExportTicket:
        """登记本次导出的安全 .spritedeck 文件名。ttl_seconds 起算到过期。"""
        current = time.time() if now is None else now
        safe_names = [name for name in filenames if _safe_export_name(name)]
        ticket = ExportTicket(
            export_id=export_id,
            directory=directory.resolve(),
            filenames=frozenset(safe_names),
            expires_at=current + ttl_seconds,
        )
        with self._lock:
            self._drop_expired_locked(current)
            self._tickets[export_id] = ticket
        return ticket

    def resolve(self, export_id: str, filename: str, *, now: Optional[float] = None) -> Optional[Path]:
        """
        核对票据、文件名和真实路径。
        未知、过期、未登记、非 .spritedeck 或落到目录外的请求一律返回 None。
        """
        current = time.time() if now is None else now
        if not _safe_export_id(export_id) or not _safe_export_name(filename):
            return None
        with self._lock:
            ticket = self._tickets.get(export_id)
            if ticket is None:
                return None
            if ticket.expires_at <= current:
                self._tickets.pop(export_id, None)
                return None
            if filename not in ticket.filenames:
                return None
            directory = ticket.directory
        direct = directory / filename
        if direct.is_symlink() or not direct.is_file():
            return None
        resolved = direct.resolve()
        root = directory.resolve()
        try:
            resolved.relative_to(root)
        except ValueError:
            return None
        if resolved.parent != root:
            return None
        return resolved

    def clear(self) -> None:
        """清空票据。供测试隔离使用。"""
        with self._lock:
            self._tickets.clear()

    def _drop_expired_locked(self, now: float) -> None:
        expired = [key for key, ticket in self._tickets.items() if ticket.expires_at <= now]
        for key in expired:
            del self._tickets[key]


store = LectureExportStore()


def export_root() -> Path:
    """导出根目录，对应宿主机挂载的 media/lecture_exports。"""
    return Path(settings.BASE_DIR) / "media" / EXPORT_SUBDIR


def allocate_export_dir() -> tuple[str, str, Path]:
    """
    分配一次导出的目录。
    返回 (export_id, 相对 BASE_DIR 的 output_dir, 绝对路径)。
    """
    export_id = secrets.token_urlsafe(24)
    relative = f"media/{EXPORT_SUBDIR}/{export_id}"
    absolute = Path(settings.BASE_DIR) / relative
    absolute.mkdir(parents=True, exist_ok=True)
    return export_id, relative, absolute


def file_entries(export_id: str, paths: list[Path]) -> list[dict]:
    """组装返回给调用方的下载清单。路径是百分号编码后的相对地址。"""
    entries = []
    for path in paths:
        entries.append(
            {
                "filename": path.name,
                "size": path.stat().st_size,
                "download_path": f"/exports/{export_id}/{quote(path.name, safe='')}",
            }
        )
    return entries


def register_export_file(export_id: str, file_path: Path) -> dict:
    """登记单个 .spritedeck 导出文件并返回下载条目。"""
    if not _safe_export_id(export_id):
        raise ValueError("非法的 export_id")
    target = Path(file_path)
    if target.is_symlink() or not target.is_file():
        raise ValueError("导出文件不存在或为非法符号链接")
    if not _safe_export_name(target.name):
        raise ValueError(f"不支持的导出文件类型: {target.name}")
    store.remember(export_id, target.parent, [target.name])
    return file_entries(export_id, [target])[0]


def cleanup_old_exports(
    root: Optional[Path] = None,
    *,
    max_age_seconds: int = EXPORT_MAX_AGE_SECONDS,
    now: Optional[float] = None,
) -> int:
    """删除导出根目录下修改时间早于保留期的票据目录。名字不像票据的目录不动。"""
    target = export_root() if root is None else root
    if not target.is_dir():
        return 0
    current = time.time() if now is None else now
    removed = 0
    for child in list(target.iterdir()):
        if not child.is_dir() or not _safe_export_id(child.name):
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
            logger.warning("清理过期导出目录失败 %s: %s", child, exc)
    return removed


def _safe_export_id(export_id: str) -> bool:
    return bool(_EXPORT_ID_RE.fullmatch(export_id or ""))


def _is_single_safe_name(filename: str) -> bool:
    """文件名必须是当前目录下的单个普通文件名，拒绝穿越、空白与控制字符。"""
    if not filename or filename in {".", ".."}:
        return False
    if "/" in filename or "\\" in filename or "\x00" in filename:
        return False
    if "\r" in filename or "\n" in filename:
        return False
    return Path(filename).name == filename


def _safe_export_name(filename: str) -> bool:
    """OSS 精简版仅允许导出 .spritedeck 离线卡带归档包。"""
    if not _is_single_safe_name(filename):
        return False
    return Path(filename).suffix.lower() in _EXPORT_MEDIA_TYPES


def content_disposition_header(filename: str) -> str:
    """附件下载头。ASCII 回退名给旧客户端，filename* 保留中文原名。"""
    ascii_name = filename.encode("ascii", "ignore").decode("ascii")
    ascii_name = "".join(ch if ch not in {'"', "\\"} else "_" for ch in ascii_name).strip()
    ext = Path(filename).suffix.lower()
    if not ascii_name or ascii_name in {".", "..", ext}:
        ascii_name = "cartridge.spritedeck"
    encoded = quote(filename, safe="")
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{encoded}"


async def serve_lecture_export(request) -> Response:
    """GET /exports/<export_id>/<filename>：票据有效才按附件返回 .spritedeck。"""
    export_id = request.path_params.get("export_id", "")
    filename = request.path_params.get("filename", "")
    path = store.resolve(export_id, filename)
    if path is None:
        return Response(status_code=404)
    media_type = _EXPORT_MEDIA_TYPES.get(path.suffix.lower(), ARCHIVE_MEDIA_TYPE)
    return FileResponse(
        path,
        media_type=media_type,
        headers={"Content-Disposition": content_disposition_header(filename)},
    )
