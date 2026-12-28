# -*- coding: utf-8 -*-
"""
离线包上传暂存与分片合并服务 (Archive Staging Service)

为 .spritedeck 导入提供安全的用户隔离暂存区：
  - 存储目录: MEDIA_ROOT/cartridges/tmp_imports/<staging_token>/
  - 元数据: meta.json（绑定 user_id 与 30 分钟 TTL）
  - 支持单文件直传 (<= 100MB 场景) 与分片上传 (8MB/片，最高支持 500MB 大包)
  - 严格正则校验 staging_token 防路径穿越，跨用户操作一律抛出 PermissionError
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any, Optional

from django.conf import settings

from apps.cartridges.services.archive_service import (
    MAX_ARCHIVE_BYTES,
    ArchiveValidationError,
)

DEFAULT_CHUNK_SIZE = 8 * 1024 * 1024
MAX_SINGLE_CHUNK_BYTES = 16 * 1024 * 1024
STAGING_TTL_SECONDS = 1800  # 30 分钟

_STREAM_READ_SIZE = 1024 * 1024
_TOKEN_RE = re.compile(r"^[a-zA-Z0-9_-]{16,64}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")


def _staging_root() -> Path:
    root = Path(settings.MEDIA_ROOT).resolve() / "cartridges" / "tmp_imports"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _safe_filename(raw_name: str) -> str:
    base = Path(_CONTROL_CHARS_RE.sub("", str(raw_name or ""))).name.strip()
    if not base:
        base = "archive.spritedeck"
    base = re.sub(r'[\\/:*?"<>|]+', "_", base)
    return base[:160]


def _assert_authenticated(user) -> int:
    if user is None or not getattr(user, "is_authenticated", False):
        raise PermissionError("请先登录后再上传离线包")
    return int(user.id)


def _validate_token_and_dir(staging_token: str) -> Path:
    token = (staging_token or "").strip()
    if not _TOKEN_RE.match(token):
        raise ArchiveValidationError("非法的上传会话标识")
    root = _staging_root()
    candidate = (root / token).resolve(strict=False)
    try:
        candidate.relative_to(root)
    except ValueError:
        raise ArchiveValidationError("非法的上传会话路径")
    return candidate


def _write_meta_atomic(staging_dir: Path, meta: dict[str, Any]) -> None:
    meta_path = staging_dir / "meta.json"
    fd, tmp_name = tempfile.mkstemp(prefix=".meta_", suffix=".tmp", dir=str(staging_dir))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        tmp_path.write_text(
            json.dumps(meta, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(tmp_path, meta_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _load_owned_meta(user, staging_token: str) -> tuple[Path, dict[str, Any]]:
    user_id = _assert_authenticated(user)
    staging_dir = _validate_token_and_dir(staging_token)
    meta_path = staging_dir / "meta.json"
    if not staging_dir.is_dir() or not meta_path.is_file():
        raise FileNotFoundError("上传会话不存在或已过期")

    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise FileNotFoundError("上传会话元数据损坏，请重新上传")

    if int(meta.get("user_id", -1)) != user_id:
        raise PermissionError("无权访问其他用户的上传会话")

    expires_at = float(meta.get("expires_at") or 0)
    if expires_at <= time.time():
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise FileNotFoundError("上传会话已过期，请重新上传")

    return staging_dir, meta


def _generate_token() -> str:
    return f"sdimp_{secrets.token_urlsafe(24)}"


def stage_single_upload(user, uploaded_file) -> dict[str, Any]:
    """将单文件上传的 .spritedeck 归档流式落盘至用户专属暂存区"""
    user_id = _assert_authenticated(user)
    cleanup_stale_stagings()

    if uploaded_file is None:
        raise ArchiveValidationError("请上传 .spritedeck 归档包文件")

    file_size = getattr(uploaded_file, "size", None)
    if file_size is not None and file_size <= 0:
        raise ArchiveValidationError("上传的文件为空")
    if file_size is not None and file_size > MAX_ARCHIVE_BYTES:
        raise ArchiveValidationError(f"归档包大小超出上限 ({MAX_ARCHIVE_BYTES // (1024 * 1024)}MB)")

    filename = _safe_filename(getattr(uploaded_file, "name", "archive.spritedeck"))
    token = _generate_token()
    staging_dir = _validate_token_and_dir(token)
    staging_dir.mkdir(parents=True, exist_ok=True)
    dest_path = staging_dir / "archive.spritedeck"

    try:
        hasher = hashlib.sha256()
        written = 0
        with dest_path.open("wb") as out_fh:
            for chunk in uploaded_file.chunks(_STREAM_READ_SIZE):
                if not chunk:
                    continue
                written += len(chunk)
                if written > MAX_ARCHIVE_BYTES:
                    raise ArchiveValidationError(f"归档包大小超出上限 ({MAX_ARCHIVE_BYTES // (1024 * 1024)}MB)")
                hasher.update(chunk)
                out_fh.write(chunk)

        if written <= 0:
            raise ArchiveValidationError("上传的文件为空")

        now = time.time()
        expires_at = now + STAGING_TTL_SECONDS
        digest = hasher.hexdigest()
        meta = {
            "staging_token": token,
            "user_id": user_id,
            "filename": filename,
            "total_size": written,
            "total_chunks": 1,
            "sha256": digest,
            "uploaded_chunks": [0],
            "assembled": True,
            "created_at": now,
            "expires_at": expires_at,
        }
        _write_meta_atomic(staging_dir, meta)
        return {
            "staging_token": token,
            "filename": filename,
            "size_bytes": written,
            "sha256": digest,
            "expires_at": expires_at,
        }
    except Exception:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise


def init_chunked_upload(
    user,
    *,
    filename: str,
    total_size: int,
    total_chunks: int,
    sha256: Optional[str] = None,
) -> dict[str, Any]:
    """初始化分片上传会话，返回 staging_token 与推荐分片大小"""
    user_id = _assert_authenticated(user)
    cleanup_stale_stagings()

    if not isinstance(total_size, int) or total_size <= 0:
        raise ArchiveValidationError("total_size 必须为正整数")
    if total_size > MAX_ARCHIVE_BYTES:
        raise ArchiveValidationError(f"归档包大小超出上限 ({MAX_ARCHIVE_BYTES // (1024 * 1024)}MB)")
    if not isinstance(total_chunks, int) or total_chunks < 1 or total_chunks > 200:
        raise ArchiveValidationError("total_chunks 必须在 1~200 之间")

    norm_sha: Optional[str] = None
    if sha256:
        candidate = sha256.strip().lower()
        if not _SHA256_RE.match(candidate):
            raise ArchiveValidationError("sha256 校验值必须为 64 位十六进制字符串")
        norm_sha = candidate

    safe_name = _safe_filename(filename)
    token = _generate_token()
    staging_dir = _validate_token_and_dir(token)
    (staging_dir / "chunks").mkdir(parents=True, exist_ok=True)

    now = time.time()
    expires_at = now + STAGING_TTL_SECONDS
    meta = {
        "staging_token": token,
        "user_id": user_id,
        "filename": safe_name,
        "total_size": total_size,
        "total_chunks": total_chunks,
        "sha256": norm_sha,
        "uploaded_chunks": [],
        "assembled": False,
        "created_at": now,
        "expires_at": expires_at,
    }
    _write_meta_atomic(staging_dir, meta)
    return {
        "staging_token": token,
        "chunk_size": DEFAULT_CHUNK_SIZE,
        "filename": safe_name,
        "total_size": total_size,
        "total_chunks": total_chunks,
        "expires_at": expires_at,
    }


def save_chunk(user, staging_token: str, chunk_index: int, uploaded_chunk) -> dict[str, Any]:
    """保存单个分片到暂存区（校验归属权、序号越界与单分片上限）"""
    staging_dir, meta = _load_owned_meta(user, staging_token)
    if meta.get("assembled"):
        raise ArchiveValidationError("该上传会话已完成合并，无法继续追加分片")

    total_chunks = int(meta["total_chunks"])
    if not isinstance(chunk_index, int) or chunk_index < 0 or chunk_index >= total_chunks:
        raise ArchiveValidationError(f"分片索引越界，有效范围为 0~{total_chunks - 1}")
    if uploaded_chunk is None:
        raise ArchiveValidationError("分片文件内容不能为空")

    chunks_dir = staging_dir / "chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    tmp_part = chunks_dir / f"{chunk_index:05d}.part.tmp"
    final_part = chunks_dir / f"{chunk_index:05d}.part"

    written = 0
    try:
        with tmp_part.open("wb") as out_fh:
            for block in uploaded_chunk.chunks(_STREAM_READ_SIZE):
                if not block:
                    continue
                written += len(block)
                if written > MAX_SINGLE_CHUNK_BYTES:
                    raise ArchiveValidationError(
                        f"单个分片超出上限 ({MAX_SINGLE_CHUNK_BYTES // (1024 * 1024)}MB)"
                    )
                out_fh.write(block)
        if written <= 0:
            raise ArchiveValidationError("分片文件内容为空")
        os.replace(tmp_part, final_part)
    except Exception:
        tmp_part.unlink(missing_ok=True)
        raise

    uploaded = set(int(i) for i in meta.get("uploaded_chunks") or [])
    uploaded.add(chunk_index)
    meta["uploaded_chunks"] = sorted(uploaded)
    meta["expires_at"] = time.time() + STAGING_TTL_SECONDS
    _write_meta_atomic(staging_dir, meta)

    return {
        "staging_token": meta["staging_token"],
        "chunk_index": chunk_index,
        "chunk_size": written,
        "uploaded_chunks": meta["uploaded_chunks"],
        "total_chunks": total_chunks,
        "ready_to_assemble": len(meta["uploaded_chunks"]) == total_chunks,
    }


def assemble_chunks(user, staging_token: str) -> dict[str, Any]:
    """流式按序合并所有分片并校验总大小与可选 SHA-256"""
    staging_dir, meta = _load_owned_meta(user, staging_token)
    dest_path = staging_dir / "archive.spritedeck"

    if meta.get("assembled") and dest_path.is_file():
        return {
            "staging_token": meta["staging_token"],
            "filename": meta["filename"],
            "size_bytes": dest_path.stat().st_size,
            "sha256": meta.get("assembled_sha256") or meta.get("sha256") or "",
            "assembled": True,
        }

    total_chunks = int(meta["total_chunks"])
    chunks_dir = staging_dir / "chunks"
    part_paths = [chunks_dir / f"{i:05d}.part" for i in range(total_chunks)]
    missing = [i for i, p in enumerate(part_paths) if not p.is_file()]
    if missing:
        raise ArchiveValidationError(f"缺少分片: {missing[:10]}")

    tmp_dest = staging_dir / "archive.spritedeck.tmp"
    hasher = hashlib.sha256()
    total_written = 0

    try:
        with tmp_dest.open("wb") as out_fh:
            for part_path in part_paths:
                with part_path.open("rb") as part_fh:
                    while True:
                        buf = part_fh.read(_STREAM_READ_SIZE)
                        if not buf:
                            break
                        total_written += len(buf)
                        if total_written > MAX_ARCHIVE_BYTES:
                            raise ArchiveValidationError(
                                f"合并后归档包大小超出上限 ({MAX_ARCHIVE_BYTES // (1024 * 1024)}MB)"
                            )
                        hasher.update(buf)
                        out_fh.write(buf)

        expected_size = int(meta["total_size"])
        if total_written != expected_size:
            raise ArchiveValidationError(
                f"合并后文件大小 ({total_written}) 与声明大小 ({expected_size}) 不一致"
            )

        actual_sha = hasher.hexdigest()
        declared_sha = meta.get("sha256")
        if declared_sha and not hmac.compare_digest(actual_sha, declared_sha.lower()):
            raise ArchiveValidationError("合并后文件 SHA-256 校验与预期不一致")

        os.replace(tmp_dest, dest_path)
    except Exception:
        tmp_dest.unlink(missing_ok=True)
        raise

    # 合并成功后立即释放分片目录磁盘空间
    shutil.rmtree(chunks_dir, ignore_errors=True)

    meta["assembled"] = True
    meta["assembled_sha256"] = actual_sha
    meta["assembled_size"] = total_written
    meta["expires_at"] = time.time() + STAGING_TTL_SECONDS
    _write_meta_atomic(staging_dir, meta)

    return {
        "staging_token": meta["staging_token"],
        "filename": meta["filename"],
        "size_bytes": total_written,
        "sha256": actual_sha,
        "assembled": True,
    }


def resolve_staged_archive(user, staging_token: str) -> Path:
    """校验归属权与 TTL 后返回已合并完成的暂存归档包路径"""
    staging_dir, meta = _load_owned_meta(user, staging_token)
    archive_path = staging_dir / "archive.spritedeck"
    if not meta.get("assembled") or not archive_path.is_file():
        raise FileNotFoundError("上传文件尚未合并完成或已被清理")
    return archive_path


def cleanup_staging(user, staging_token: str) -> bool:
    """删除当前用户专属的上传暂存目录"""
    user_id = _assert_authenticated(user)
    staging_dir = _validate_token_and_dir(staging_token)
    if not staging_dir.exists():
        return False

    meta_path = staging_dir / "meta.json"
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            meta = None
        if meta is not None and int(meta.get("user_id", -1)) != user_id:
            raise PermissionError("无权删除其他用户的上传会话")

    shutil.rmtree(staging_dir, ignore_errors=True)
    return True


def cleanup_stale_stagings(max_age_seconds: int = 7200) -> int:
    """清理过期的上传暂存目录，返回删除目录数量"""
    root = _staging_root()
    now = time.time()
    removed = 0
    for entry in root.iterdir():
        if not entry.is_dir():
            continue
        try:
            if now - entry.stat().st_mtime > max_age_seconds:
                shutil.rmtree(entry, ignore_errors=True)
                removed += 1
        except OSError:
            continue
    return removed
