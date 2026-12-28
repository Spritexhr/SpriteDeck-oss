# -*- coding: utf-8 -*-
"""
卡带内容寻址媒体仓服务 (MediaBlob)

负责将题目扫描图、题干示意图、答案配图与笔记配图去重归档至
MEDIA_ROOT/cartridges/blobs/<h[:2]>/<h><ext>，实现多版本、多卡带、多用户零拷贝共享。
"""
import hashlib
import os
import shutil
import tempfile
from pathlib import Path
from typing import Optional

from django.conf import settings
from django.db.models.fields.files import FieldFile
from PIL import Image

from apps.cartridges.models import MediaBlob

# Pillow 格式到规范小写扩展名的映射（文件本身无后缀时兜底）
_PILLOW_FORMAT_EXT = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "GIF": ".gif",
    "WEBP": ".webp",
    "BMP": ".bmp",
    "TIFF": ".tiff",
}

_CHUNK_SIZE = 65536


def _resolve_media_path(field_or_relpath) -> Optional[Path]:
    """将 Django FieldFile 或 MEDIA_ROOT 内相对/绝对路径解析为安全的真实文件路径"""
    if not field_or_relpath:
        return None

    media_root = Path(settings.MEDIA_ROOT).resolve()

    if isinstance(field_or_relpath, FieldFile):
        if not field_or_relpath.name:
            return None
        raw_path = Path(field_or_relpath.name)
    elif isinstance(field_or_relpath, (str, Path)):
        text = str(field_or_relpath).strip()
        if not text:
            return None
        raw_path = Path(text)
    else:
        return None

    candidate = raw_path if raw_path.is_absolute() else (media_root / raw_path)
    try:
        resolved = candidate.resolve(strict=False)
        # 严格限制在 MEDIA_ROOT 之内，防止路径穿越
        resolved.relative_to(media_root)
    except (ValueError, OSError):
        return None

    if not resolved.is_file():
        return None
    return resolved


def _normalize_ext(path: Path) -> str:
    """规范化文件扩展名为小写（.jpeg 统一归为 .jpg）"""
    ext = path.suffix.lower().strip()
    if ext == ".jpeg":
        return ".jpg"
    return ext


def _read_image_meta(path: Path) -> tuple[int, int, str]:
    """使用 Pillow 读取图片宽高与格式（非图片或损坏文件安全返回 0, 0, ""）"""
    try:
        with Image.open(path) as img:
            width, height = img.size
            fmt = (img.format or "").upper()
            return int(width), int(height), fmt
    except Exception:
        return 0, 0, ""


def _compute_sha256(path: Path) -> tuple[str, int]:
    """流式计算文件 SHA-256 与字节大小"""
    hasher = hashlib.sha256()
    total = 0
    with path.open("rb") as f:
        while True:
            chunk = f.read(_CHUNK_SIZE)
            if not chunk:
                break
            hasher.update(chunk)
            total += len(chunk)
    return hasher.hexdigest(), total


def ensure_media_blob(field_or_relpath) -> Optional[MediaBlob]:
    """
    确保给定媒体文件已归档至 MediaBlob 内容寻址仓，返回对应的 MediaBlob 记录。

    参数:
      - field_or_relpath: Django FieldFile/ImageFieldFile 或 MEDIA_ROOT 内的相对/绝对路径
    返回:
      - 命中或新建的 MediaBlob；若输入为空、越界或文件不存在则返回 None
    """
    src_path = _resolve_media_path(field_or_relpath)
    if src_path is None:
        return None

    digest, size_bytes = _compute_sha256(src_path)

    existing = MediaBlob.objects.filter(sha256=digest).first()
    if existing is not None:
        return existing

    width, height, pillow_fmt = _read_image_meta(src_path)
    ext = _normalize_ext(src_path)
    if not ext:
        ext = _PILLOW_FORMAT_EXT.get(pillow_fmt, ".bin")

    rel_path = f"cartridges/blobs/{digest[:2]}/{digest}{ext}"
    media_root = Path(settings.MEDIA_ROOT).resolve()
    dst_path = (media_root / rel_path).resolve()

    if not dst_path.is_file():
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        # 优先使用 POSIX 硬链接（0 字节拷贝、0 磁盘写 IOPS，原文件删除/替换后 inode 仍不可变存活）
        linked = False
        try:
            os.link(src_path, dst_path)
            linked = True
        except FileExistsError:
            linked = True
        except OSError:
            linked = False

        if not linked:
            # 跨文件系统等场景回退为临时文件原子拷贝
            fd, tmp_name = tempfile.mkstemp(prefix=".blob_", dir=str(dst_path.parent))
            os.close(fd)
            try:
                shutil.copyfile(src_path, tmp_name)
                os.replace(tmp_name, dst_path)
            except Exception:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
                raise

    blob, _ = MediaBlob.objects.get_or_create(
        sha256=digest,
        defaults={
            "file_path": rel_path,
            "ext": ext,
            "size_bytes": size_bytes,
            "width": width,
            "height": height,
        },
    )
    return blob


def blob_url(blob: Optional[MediaBlob]) -> Optional[str]:
    """安全获取 MediaBlob 的可访问 URL"""
    if blob is None or not blob.file_path:
        return None
    return blob.url
