# -*- coding: utf-8 -*-
"""
统一媒体图片校验、解析与事务安全落盘服务。

收口所有入口（MCP 工具、业务服务、本地 CLI）的图片来源解析：
1. 短期上传暂存引用：`upload://<ticket_id>/<file_id>`（校验归属用户与有效期）
2. Base64 / Data URI：`data:image/...;base64,...` 或纯 Base64 字符串
3. 媒体库内已有路径：`MEDIA_ROOT` 相对路径、`/media/...`、或容器内 `MEDIA_ROOT` 绝对路径
4. 本地文件系统路径：仅当显式 `allow_local_fs=True`（本地 CLI）时允许，MCP 入口一律禁用
5. 类文件对象：Django `UploadedFile` / `ContentFile` 等

所有新图片均经 Pillow 真实魔数与结构完整性校验，自动判定规范扩展名，并防范解压炸弹、
SVG 脚本注入、路径穿越及数据库事务回滚导致的孤儿文件残留。
"""

import base64
import binascii
from contextlib import contextmanager
from dataclasses import dataclass
import io
import logging
import os
from pathlib import Path
import re
from typing import Any, List, Optional, Tuple
import uuid

from django.conf import settings
from django.core.files.base import ContentFile
from django.utils import timezone
from PIL import Image

logger = logging.getLogger("knowledge_db.media")

# 允许的位图格式及其规范文件扩展名（显式排除 SVG 等可内嵌脚本的矢量格式）
ALLOWED_IMAGE_FORMATS = {
    "PNG": ".png",
    "JPEG": ".jpg",
    "WEBP": ".webp",
    "GIF": ".gif",
    "BMP": ".bmp",
}

_IMAGE_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".heic", ".tif", ".tiff", ".svg",
}

UPLOAD_REF_PREFIX = "upload://"
_DATA_URI_RE = re.compile(r"^data:([^;,]*)(;[^,]*)?,(.*)$", re.IGNORECASE | re.DOTALL)
_PURE_B64_CHARS_RE = re.compile(r"^[A-Za-z0-9+/=]+$")
_SAFE_STEM_RE = re.compile(r"[^A-Za-z0-9_-]+")


def get_max_single_image_bytes() -> int:
    """单张图片最大允许字节数，默认 15MB，可通过 MCP_MAX_IMAGE_BYTES 覆盖。"""
    raw = os.environ.get("MCP_MAX_IMAGE_BYTES", "").strip()
    if raw.isdigit() and int(raw) > 0:
        return int(raw)
    return 15 * 1024 * 1024


def get_max_image_pixels() -> int:
    """单张图片最大允许像素数（防 Decompression Bomb），默认 4000 万像素。"""
    raw = os.environ.get("MCP_MAX_IMAGE_PIXELS", "").strip()
    if raw.isdigit() and int(raw) > 0:
        return int(raw)
    return 40_000_000


class MediaValidationError(ValueError):
    """图片来源非法、格式不受支持、体积超限或越权访问时抛出的统一异常。"""


@dataclass
class ResolvedMedia:
    """统一图片解析结果。"""

    mode: str  # "existing_rel" | "new_bytes"
    relative_path: Optional[str] = None
    content_bytes: Optional[bytes] = None
    filename: Optional[str] = None
    format: Optional[str] = None
    width: int = 0
    height: int = 0

    def to_content_file(self) -> Optional[ContentFile]:
        """将 new_bytes 形态转换为独立的 Django ContentFile。"""
        if self.content_bytes is None:
            return None
        name = self.filename or generate_image_filename(ext=".png")
        return ContentFile(self.content_bytes, name=name)


def generate_image_filename(ext: str = ".png", name_hint: Optional[str] = None) -> str:
    """生成安全且不易冲突的图片文件名，保留可读前缀但彻底去除路径字符。"""
    clean_ext = ext.lower() if ext.startswith(".") else f".{ext.lower()}"
    if clean_ext == ".jpeg":
        clean_ext = ".jpg"
    stamp = timezone.now().strftime("%Y%m%d_%H%M%S")
    short_uid = uuid.uuid4().hex[:6]

    prefix = ""
    if name_hint:
        stem = Path(str(name_hint)).stem
        sanitized = _SAFE_STEM_RE.sub("_", stem).strip("_")
        if sanitized:
            prefix = sanitized[:32] + "_"

    return f"{prefix}{stamp}_{short_uid}{clean_ext}"


def validate_image_bytes(
    raw_bytes: bytes,
    *,
    label: str = "图片",
    max_bytes: Optional[int] = None,
) -> Tuple[str, str, int, int]:
    """
    校验原始字节是否为合法受支持的位图，防范伪图片与解压炸弹。
    返回 (format, ext, width, height)。
    """
    if not raw_bytes:
        raise MediaValidationError(f"{label}内容为空")

    limit = max_bytes if max_bytes is not None else get_max_single_image_bytes()
    if len(raw_bytes) > limit:
        max_mb = round(limit / (1024 * 1024), 1)
        actual_mb = round(len(raw_bytes) / (1024 * 1024), 2)
        raise MediaValidationError(f"{label}体积过大（{actual_mb}MB），超过单图上限 {max_mb}MB")

    # 快速拦截 SVG 文本伪装
    head_sample = raw_bytes[:512].lstrip().lower()
    if head_sample.startswith(b"<svg") or (head_sample.startswith(b"<?xml") and b"<svg" in head_sample):
        raise MediaValidationError(f"{label}不支持 SVG 格式，仅支持 PNG/JPEG/WEBP/GIF/BMP")

    max_pixels = get_max_image_pixels()
    old_max_pixels = Image.MAX_IMAGE_PIXELS
    try:
        # 使用严格像素上限防范 Decompression Bomb
        Image.MAX_IMAGE_PIXELS = max_pixels
        with Image.open(io.BytesIO(raw_bytes)) as img:
            fmt = (img.format or "").upper()
            width, height = img.size
            if width <= 0 or height <= 0:
                raise MediaValidationError(f"{label}尺寸无效")
            if width * height > max_pixels:
                raise MediaValidationError(
                    f"{label}分辨率过高（{width}x{height}），超过安全上限 {max_pixels} 像素"
                )
            if fmt not in ALLOWED_IMAGE_FORMATS:
                raise MediaValidationError(
                    f"{label}格式「{fmt or '未知'}」不受支持，仅支持 PNG/JPEG/WEBP/GIF/BMP"
                )
            img.verify()
    except MediaValidationError:
        raise
    except Image.DecompressionBombError as exc:
        raise MediaValidationError(f"{label}像素尺寸超过安全上限，已拦截潜在解压炸弹") from exc
    except Exception as exc:
        raise MediaValidationError(f"{label}文件损坏或不是有效的图片数据: {exc}") from exc
    finally:
        Image.MAX_IMAGE_PIXELS = old_max_pixels

    return fmt, ALLOWED_IMAGE_FORMATS[fmt], width, height


def _normalize_crop_box(crop_box: Any, width: int, height: int) -> Optional[Tuple[int, int, int, int]]:
    """规范化裁剪坐标，支持 0~1 比例或绝对像素 [left, top, right, bottom]。"""
    if not crop_box or not isinstance(crop_box, (list, tuple)) or len(crop_box) != 4:
        return None
    vals = [float(v) for v in crop_box]
    if all(0.0 <= v <= 1.0 for v in vals):
        box = (
            int(vals[0] * width),
            int(vals[1] * height),
            int(vals[2] * width),
            int(vals[3] * height),
        )
    else:
        box = (int(vals[0]), int(vals[1]), int(vals[2]), int(vals[3]))
    left = max(0, min(width, box[0]))
    top = max(0, min(height, box[1]))
    right = max(0, min(width, box[2]))
    bottom = max(0, min(height, box[3]))
    if right <= left or bottom <= top:
        return None
    return (left, top, right, bottom)


def _transform_image_bytes(
    raw_bytes: bytes,
    fmt: str,
    ext: str,
    width: int,
    height: int,
    *,
    rotation: int = 0,
    crop_box: Any = None,
) -> Tuple[bytes, str, str, int, int]:
    """按需执行旋转与裁剪；未指定变换时无损保留原始字节。"""
    need_rotate = rotation in (90, 180, 270)
    need_crop = bool(crop_box and isinstance(crop_box, (list, tuple)) and len(crop_box) == 4)
    if not need_rotate and not need_crop:
        return raw_bytes, fmt, ext, width, height

    max_pixels = get_max_image_pixels()
    old_max_pixels = Image.MAX_IMAGE_PIXELS
    try:
        Image.MAX_IMAGE_PIXELS = max_pixels
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.load()
            if need_rotate:
                img = img.rotate(rotation, expand=True)
            if need_crop:
                box = _normalize_crop_box(crop_box, img.size[0], img.size[1])
                if box:
                    img = img.crop(box)

            save_fmt = fmt if fmt in ("PNG", "JPEG", "WEBP") else "PNG"
            if save_fmt == "JPEG" and img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            buf = io.BytesIO()
            save_kwargs = {"format": save_fmt}
            if save_fmt in ("JPEG", "WEBP"):
                save_kwargs["quality"] = 95
            img.save(buf, **save_kwargs)
            new_bytes = buf.getvalue()
            new_w, new_h = img.size
            return new_bytes, save_fmt, ALLOWED_IMAGE_FORMATS[save_fmt], new_w, new_h
    finally:
        Image.MAX_IMAGE_PIXELS = old_max_pixels


def looks_like_base64_image(text: str) -> bool:
    """区分 data URI / 纯 Base64 与文件系统路径，避免长路径被误判为 Base64。"""
    stripped = (text or "").strip()
    if not stripped:
        return False
    lower = stripped.lower()
    if lower.startswith("data:"):
        return True
    if lower.startswith((UPLOAD_REF_PREFIX, "http://", "https://")):
        return False
    if stripped.startswith(("/", "./", "../")) or "\\" in stripped:
        return False
    path_part = stripped.split("?", 1)[0]
    if Path(path_part).suffix.lower() in _IMAGE_SUFFIXES:
        return False
    # 纯 Base64 字符串不应包含文件系统路径常见片段（短路径但带斜杠如 foo/bar/baz）
    compact = re.sub(r"\s+", "", stripped)
    if len(compact) < 64:
        return False
    return bool(_PURE_B64_CHARS_RE.fullmatch(compact))


def _decode_base64_image(text: str, *, label: str) -> bytes:
    """严格解码 Data URI 或纯 Base64 字符串。"""
    stripped = text.strip()
    if stripped.lower().startswith("data:"):
        match = _DATA_URI_RE.match(stripped)
        if not match:
            raise MediaValidationError(f"{label} Data URI 格式错误，请传入 data:image/png;base64,... 格式")
        mime_type = (match.group(1) or "").strip().lower()
        params = (match.group(2) or "").lower()
        payload = match.group(3) or ""
        if ";base64" not in params:
            raise MediaValidationError(f"{label} Data URI 缺少 ;base64 标记，请使用 Base64 编码或上传会话")
        if mime_type == "image/svg+xml":
            raise MediaValidationError(f"{label}不支持 SVG 格式，仅支持 PNG/JPEG/WEBP/GIF/BMP")
        if mime_type and not mime_type.startswith("image/"):
            raise MediaValidationError(f"{label} MIME 类型「{mime_type}」不是图片")
        b64_text = payload
    else:
        b64_text = stripped

    compact = re.sub(r"\s+", "", b64_text)
    if not compact:
        raise MediaValidationError(f"{label} Base64 内容为空")

    # 自动补齐缺失的 '=' 填充，避免部分编码器省略尾部 '=' 导致解码失败
    rem = len(compact) % 4
    if rem == 1:
        raise MediaValidationError(f"{label} Base64 长度非法，可能已被截断，请改用上传会话传图")
    if rem:
        compact += "=" * (4 - rem)

    # 在解码前粗略估算体积（3/4 比例），避免超大恶意字符串耗尽内存
    max_bytes = get_max_single_image_bytes()
    if (len(compact) * 3) // 4 > max_bytes + 1024:
        max_mb = round(max_bytes / (1024 * 1024), 1)
        raise MediaValidationError(f"{label} Base64 数据过大，超过单图上限 {max_mb}MB，请改用上传会话传图")

    try:
        return base64.b64decode(compact, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise MediaValidationError(
            f"{label} Base64 无法解码，请检查是否完整或改用 django_create_upload_session 上传图片"
        ) from exc


def _resolve_media_root_path(raw_text: str, *, label: str) -> Tuple[Optional[str], Optional[str]]:
    """
    尝试将路径解析为 MEDIA_ROOT 内的合法文件。
    支持：
    - MEDIA_ROOT 相对路径（如 questions/raw_scans/2026/a.png）
    - 带 MEDIA_URL 前缀（如 /media/questions/raw_scans/2026/a.png）
    - 落在 MEDIA_ROOT 内的绝对路径（如 /app/media/mistakes/images/a.png）
    若路径明确越界则直接抛出 MediaValidationError；若路径不存在返回 (None, None)。
    """
    normalized = raw_text.strip().replace("\\", "/")
    if not normalized:
        return None, None

    media_root = os.path.realpath(str(settings.MEDIA_ROOT))
    media_url = str(getattr(settings, "MEDIA_URL", "/media/") or "/media/").strip()
    media_url_prefix = "/" + media_url.strip("/") + "/" if media_url.strip("/") else "/media/"

    # 1. 处理 /media/... 前缀
    if normalized.startswith(media_url_prefix):
        rel_candidate = normalized[len(media_url_prefix):].lstrip("/")
    elif normalized.startswith("media/"):
        rel_candidate = normalized[len("media/"):].lstrip("/")
    elif os.path.isabs(normalized):
        # 2. 处理绝对路径（仅放行严格落在 MEDIA_ROOT 内的路径）
        real_abs = os.path.realpath(normalized)
        if real_abs == media_root or not real_abs.startswith(media_root + os.sep):
            return None, None
        if not os.path.isfile(real_abs):
            return None, None
        rel_path = os.path.relpath(real_abs, media_root).replace(os.sep, "/")
        return rel_path, real_abs
    else:
        rel_candidate = normalized

    if not rel_candidate or ".." in rel_candidate.split("/"):
        raise MediaValidationError(f"{label}路径非法，禁止路径穿越: {raw_text}")

    candidate_abs = os.path.realpath(os.path.join(media_root, rel_candidate))
    if candidate_abs == media_root or not candidate_abs.startswith(media_root + os.sep):
        raise MediaValidationError(f"{label}路径越出媒体库范围: {raw_text}")
    if not os.path.isfile(candidate_abs):
        return None, None

    rel_path = os.path.relpath(candidate_abs, media_root).replace(os.sep, "/")
    return rel_path, candidate_abs


def resolve_media_source(
    source: Any,
    *,
    user: Any = None,
    label: str = "图片",
    allow_local_fs: bool = False,
    prefer_existing_rel: bool = True,
    rotation: int = 0,
    crop_box: Any = None,
    name_hint: Optional[str] = None,
) -> Optional[ResolvedMedia]:
    """
    统一解析各类图片输入源，返回可安全落盘或绑定的 ResolvedMedia。
    空值（None 或空字符串）返回 None；传入非空值但解析/校验失败时一律抛出 MediaValidationError。
    """
    if source is None:
        return None

    # 1. 文件类对象（Django UploadedFile / ContentFile / BytesIO）
    if hasattr(source, "read"):
        if hasattr(source, "seek"):
            try:
                source.seek(0)
            except Exception:
                pass
        raw = source.read()
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if not raw:
            raise MediaValidationError(f"{label}文件对象内容为空")
        fmt, ext, width, height = validate_image_bytes(raw, label=label)
        final_bytes, fmt, ext, width, height = _transform_image_bytes(
            raw, fmt, ext, width, height, rotation=rotation, crop_box=crop_box
        )
        hint = name_hint or getattr(source, "name", None)
        return ResolvedMedia(
            mode="new_bytes",
            content_bytes=final_bytes,
            filename=generate_image_filename(ext=ext, name_hint=hint),
            format=fmt,
            width=width,
            height=height,
        )

    if not isinstance(source, (str, Path)):
        raise MediaValidationError(
            f"{label}类型不支持，请传入 upload:// 引用、data:image/...;base64,... 或媒体库相对路径"
        )

    text = str(source).strip()
    if not text:
        return None

    # 2. 明确拒绝外部 URL（防 SSRF）
    if text.lower().startswith(("http://", "https://")):
        raise MediaValidationError(
            f"{label}暂不支持直接拉取外部 URL（防 SSRF），"
            "请改用 django_create_upload_session 上传图片或传入 Base64 Data URI"
        )

    # 3. 短期上传暂存引用：upload://<ticket_id>/<file_id>
    if text.startswith(UPLOAD_REF_PREFIX):
        from mcp_server.media_upload import load_staged_image

        raw_bytes, orig_name = load_staged_image(text, user=user)
        fmt, ext, width, height = validate_image_bytes(raw_bytes, label=label)
        final_bytes, fmt, ext, width, height = _transform_image_bytes(
            raw_bytes, fmt, ext, width, height, rotation=rotation, crop_box=crop_box
        )
        return ResolvedMedia(
            mode="new_bytes",
            content_bytes=final_bytes,
            filename=generate_image_filename(ext=ext, name_hint=name_hint or orig_name),
            format=fmt,
            width=width,
            height=height,
        )

    # 4. Data URI 或纯 Base64 字符串
    if looks_like_base64_image(text):
        raw_bytes = _decode_base64_image(text, label=label)
        fmt, ext, width, height = validate_image_bytes(raw_bytes, label=label)
        final_bytes, fmt, ext, width, height = _transform_image_bytes(
            raw_bytes, fmt, ext, width, height, rotation=rotation, crop_box=crop_box
        )
        return ResolvedMedia(
            mode="new_bytes",
            content_bytes=final_bytes,
            filename=generate_image_filename(ext=ext, name_hint=name_hint),
            format=fmt,
            width=width,
            height=height,
        )

    # 5. 媒体库 MEDIA_ROOT 内已有文件（相对路径、/media/...、或容器内 MEDIA_ROOT 绝对路径）
    rel_path, abs_path = _resolve_media_root_path(text, label=label)
    if rel_path and abs_path:
        with open(abs_path, "rb") as f:
            raw_bytes = f.read()
        fmt, ext, width, height = validate_image_bytes(raw_bytes, label=label)
        need_transform = (rotation in (90, 180, 270)) or bool(
            crop_box and isinstance(crop_box, (list, tuple)) and len(crop_box) == 4
        )
        if prefer_existing_rel and not need_transform:
            return ResolvedMedia(
                mode="existing_rel",
                relative_path=rel_path,
                format=fmt,
                width=width,
                height=height,
            )
        final_bytes, fmt, ext, width, height = _transform_image_bytes(
            raw_bytes, fmt, ext, width, height, rotation=rotation, crop_box=crop_box
        )
        return ResolvedMedia(
            mode="new_bytes",
            content_bytes=final_bytes,
            filename=generate_image_filename(ext=ext, name_hint=name_hint or os.path.basename(abs_path)),
            format=fmt,
            width=width,
            height=height,
        )

    # 6. 本地 CLI 显式允许的本机文件系统路径
    if allow_local_fs and os.path.isfile(text):
        with open(text, "rb") as f:
            raw_bytes = f.read()
        fmt, ext, width, height = validate_image_bytes(raw_bytes, label=label)
        final_bytes, fmt, ext, width, height = _transform_image_bytes(
            raw_bytes, fmt, ext, width, height, rotation=rotation, crop_box=crop_box
        )
        return ResolvedMedia(
            mode="new_bytes",
            content_bytes=final_bytes,
            filename=generate_image_filename(ext=ext, name_hint=name_hint or os.path.basename(text)),
            format=fmt,
            width=width,
            height=height,
        )

    # 7. 均未命中：给出清晰可操作的报错提示
    if os.path.isabs(text) or text.startswith(("./", "../")) or "\\" in text:
        raise MediaValidationError(
            f"{label}路径在服务端媒体库中不存在或不允许跨目录读取: {text[:120]}。"
            "请改用 django_create_upload_session 上传图片（或 POST /uploads 直传）获取 upload:// 引用，"
            "或传入 data:image/...;base64,... 字符串，不要传调用方本机绝对路径。"
        )
    raise MediaValidationError(
        f"{label}文件不存在或格式无法识别: {text[:120]}。"
        "支持 upload://<ticket>/<file_id>、data:image/...;base64,...、纯 Base64 或媒体库相对路径。"
    )


def assign_image_field(
    instance: Any,
    field_name: str,
    resolved: Optional[ResolvedMedia],
    *,
    created_files: Optional[List[str]] = None,
) -> str:
    """
    将 ResolvedMedia 写入模型实例的 ImageField（不触发 instance.save()）。
    返回写入后的相对路径 name，并把新落盘的绝对路径记入 created_files 以便回滚清理。
    """
    if resolved is None:
        return ""
    if resolved.mode == "existing_rel":
        rel = resolved.relative_path or ""
        setattr(instance, field_name, rel)
        return rel

    if resolved.content_bytes is None:
        return ""

    field_file = getattr(instance, field_name)
    fname = resolved.filename or generate_image_filename(ext=".png")
    field_file.save(fname, ContentFile(resolved.content_bytes, name=fname), save=False)
    saved_name = field_file.name or ""
    if created_files is not None and saved_name:
        try:
            saved_path = field_file.path
            created_files.append(saved_path)
        except Exception:
            created_files.append(os.path.join(str(settings.MEDIA_ROOT), saved_name))
    return saved_name


def clear_image_field(instance: Any, field_name: str) -> None:
    """安全清空模型实例的图片字段绑定（不主动物理删文件，保留回收站与快照兼容）。"""
    setattr(instance, field_name, "")


def cleanup_saved_media_paths(paths: List[str]) -> None:
    """在数据库事务回滚时清理本次新落盘的媒体文件，防止孤儿文件堆积。"""
    media_root = os.path.realpath(str(settings.MEDIA_ROOT))
    for path in paths:
        if not path:
            continue
        try:
            real = os.path.realpath(path)
            if real != media_root and real.startswith(media_root + os.sep) and os.path.isfile(real):
                os.unlink(real)
        except OSError as exc:
            logger.warning("回滚清理新落盘图片失败 %s: %s", path, exc)


@contextmanager
def rollback_created_files():
    """事务回滚清理上下文：若块内抛出异常，则自动删除本次新写入 MEDIA_ROOT 的图片。"""
    created_paths: List[str] = []
    try:
        yield created_paths
    except Exception:
        cleanup_saved_media_paths(created_paths)
        raise
