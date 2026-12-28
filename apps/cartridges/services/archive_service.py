# -*- coding: utf-8 -*-
"""
卡带离线归档包引擎 (.spritedeck / spritedeck-cartridge/v1)

提供安全、流式、零内存爆炸的离线包能力：
  - 权限校验 (can_export_cartridge)
  - 导出体积估算 (estimate_release_archive)
  - 流式打包导出 (build_spritedeck_archive / create_streaming_export_response)
  - 严格安全体检 (inspect_spritedeck_archive)：防 Zip-Slip / 符号链接 / 炸弹 / 重复项 / SHA-256 / Pillow 验真
  - 双模式幂等导入 (commit_spritedeck_import)：
      1. mount_cartridge: 隔离只读导入并自动挂载卡槽
      2. import_personal: 解包克隆至个人题库/笔记/导图（强校验 allow_fork）
"""
import copy
import hashlib
import hmac
import json
import os
import re
import tempfile
import time
import uuid as uuid_lib
import xml.etree.ElementTree as ET
import zipfile
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Optional
from urllib.parse import quote

from django.conf import settings
from django.db import transaction
from django.db.models import F, Q
from django.http import FileResponse
from django.utils import timezone
from PIL import Image

from apps.cartridges.models import (
    Cartridge,
    CartridgeRelease,
    CartridgeReleaseChapter,
    CartridgeReleaseKnowledgePoint,
    CartridgeReleaseMindMap,
    CartridgeReleaseNote,
    CartridgeReleasePaper,
    CartridgeReleaseQuestion,
    MediaBlob,
    UserCartridgeInstall,
)
from apps.cartridges.schemas import (
    serialize_cartridge,
    serialize_install,
    serialize_release,
)
from apps.cartridges.services.fork_service import (
    build_unique_paper_sequence,
    copy_blob_to_field,
    ensure_user_chapter_and_kps,
    ensure_user_subject,
    remap_mindmap_kp_ids,
)
from apps.cartridges.services.publish_service import sanitize_mindmap_structure
from apps.cartridges.services.slot_service import resolve_cartridge_access
from apps.curriculum.models import Chapter, KnowledgePoint, MindMap
from apps.questions.models import ExamPaper, ExamPaperCategory, ExamQuestion
from apps.sparks.models import SubjectSpark

# ==============================================================================
# 契约常量与安全限额
# ==============================================================================

ARCHIVE_SCHEMA_VERSION = "spritedeck-cartridge/v1"
ARCHIVE_MIME_TYPE = "application/vnd.spritedeck.cartridge+zip"

MAX_ARCHIVE_BYTES = 500 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 600 * 1024 * 1024
MAX_ZIP_ENTRIES = 10_000
MAX_JSON_ENTRY_BYTES = 50 * 1024 * 1024
MAX_MEDIA_ENTRY_BYTES = 25 * 1024 * 1024
MAX_SVG_ENTRY_BYTES = 10 * 1024 * 1024

_STREAM_CHUNK_SIZE = 1024 * 1024  # 1MB 流式分块，降低低配云主机内存峰值
_DATA_FILE_KEYS = (
    "chapters",
    "knowledge_points",
    "papers",
    "questions",
    "notes",
    "mindmaps",
)
_ALLOWED_PILLOW_FORMATS = {"PNG", "JPEG", "WEBP", "GIF", "BMP", "TIFF"}
_PILLOW_FORMAT_EXT = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "GIF": ".gif",
    "WEBP": ".webp",
    "BMP": ".bmp",
    "TIFF": ".tiff",
    "SVG": ".svg",
}
_ALLOWED_MEDIA_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff", ".tif", ".svg"}
_FORBIDDEN_SVG_TAGS = {
    "script",
    "foreignobject",
    "iframe",
    "object",
    "embed",
    "applet",
    "audio",
    "video",
    "animate",
    "set",
    "animatemotion",
    "animatetransform",
    "handler",
    "listener",
}
_SVG_DTD_BLOCK_RE = re.compile(rb"<!(?:entity|element|attlist)\b", re.IGNORECASE)
_SVG_DOCTYPE_INTERNAL_RE = re.compile(rb"<!doctype\b[^>\[]*\[", re.IGNORECASE)
_SVG_LENGTH_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*(?:px|pt|mm|cm|in|em|rem)?\s*$", re.IGNORECASE)
_SVG_STYLE_BLOCK_RE = re.compile(
    r"(javascript:|vbscript:|expression\s*\(|@import|url\s*\(\s*['\"]?\s*(?:https?:|//|data\s*:\s*text/html))",
    re.IGNORECASE,
)
_SVG_URI_FORBIDDEN_SUBSTR = ("javascript:", "vbscript:", "data:text/html")
_MEDIA_ENTRY_RE = re.compile(r"^media/([0-9a-f]{2})/([0-9a-f]{64})(\.[a-z0-9]{1,8})$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
_ILLEGAL_FILENAME_RE = re.compile(r'[\\/:*?"<>|]+')
_DRIVE_LETTER_RE = re.compile(r"^[A-Za-z]:")

# ZIP Unix symlink mode bits
_S_IFMT = 0o170000
_S_IFLNK = 0o120000


class ArchiveValidationError(ValueError):
    """离线归档包结构、安全或完整性校验失败异常"""


# ==============================================================================
# 通用辅助函数
# ==============================================================================

def _canonical_json(data: Any) -> str:
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _canonical_json_bytes(data: Any) -> bytes:
    return _canonical_json(data).encode("utf-8")


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _clean_author_label(author_label: str) -> str:
    """清洗作者署名：去除控制字符与首尾空白，截断至 80 字符"""
    if not author_label:
        return ""
    cleaned = _CONTROL_CHARS_RE.sub("", str(author_label)).strip()
    return cleaned[:80]


def _normalize_ext(ext: str, pillow_fmt: str = "") -> str:
    raw = (ext or "").strip().lower()
    if raw == ".jpeg":
        return ".jpg"
    if raw == ".tif":
        return ".tiff"
    if raw and not raw.startswith("."):
        raw = f".{raw}"
    if raw in _ALLOWED_MEDIA_EXTS:
        return raw
    if pillow_fmt and pillow_fmt.upper() in _PILLOW_FORMAT_EXT:
        return _PILLOW_FORMAT_EXT[pillow_fmt.upper()]
    return raw or ".bin"


def _parse_uuid(value: Any, field_name: str) -> str:
    if not value or not isinstance(value, str):
        raise ArchiveValidationError(f"字段 {field_name} 缺失或不是合法的 UUID 字符串")
    try:
        return str(uuid_lib.UUID(value.strip()))
    except (ValueError, AttributeError, TypeError):
        raise ArchiveValidationError(f"字段 {field_name} 不是合法的 UUID")


def _optional_uuid(value: Any, field_name: str) -> Optional[str]:
    if value is None or value == "":
        return None
    return _parse_uuid(value, field_name)


def _strip_mindmap_db_ids(obj: Any) -> None:
    """递归移除导图节点 data 中的 db_id，防止泄漏导出库主键"""
    if isinstance(obj, list):
        for item in obj:
            _strip_mindmap_db_ids(item)
        return
    if not isinstance(obj, dict):
        return
    data = obj.get("data")
    if isinstance(data, dict):
        data.pop("db_id", None)
    for value in obj.values():
        if isinstance(value, (dict, list)):
            _strip_mindmap_db_ids(value)


def _sanitize_archive_mindmap(structure_data: Any) -> dict:
    """导图脱敏：剥离私人错题信息与节点 db_id"""
    cleaned = sanitize_mindmap_structure(structure_data if isinstance(structure_data, dict) else {})
    _strip_mindmap_db_ids(cleaned)
    return cleaned


def _sort_chapters_parent_first(chapters: list[CartridgeReleaseChapter]) -> list[CartridgeReleaseChapter]:
    """按父 -> 子拓扑顺序排列快照章节（防环），同层按 order, id 排序"""
    by_id = {ch.id: ch for ch in chapters}
    ordered: list[CartridgeReleaseChapter] = []
    visited: set[int] = set()
    in_stack: set[int] = set()

    def _visit(ch: CartridgeReleaseChapter) -> None:
        if ch.id in visited or ch.id in in_stack:
            return
        in_stack.add(ch.id)
        if ch.parent_id and ch.parent_id in by_id:
            _visit(by_id[ch.parent_id])
        in_stack.discard(ch.id)
        visited.add(ch.id)
        ordered.append(ch)

    for ch in sorted(chapters, key=lambda c: (c.order, c.id)):
        _visit(ch)
    return ordered


def _resolve_blob_path(blob: MediaBlob) -> Path:
    """解析 MediaBlob 的真实路径并严格限制在 MEDIA_ROOT 内"""
    if not blob or not blob.file_path:
        raise ArchiveValidationError("媒体对象路径为空")
    media_root = Path(settings.MEDIA_ROOT).resolve()
    try:
        resolved = (media_root / blob.file_path).resolve(strict=False)
        resolved.relative_to(media_root)
    except (ValueError, OSError):
        raise ArchiveValidationError(f"媒体文件路径越界: {blob.sha256[:12]}")
    if not resolved.is_file():
        raise ArchiveValidationError(f"媒体仓文件缺失，无法打包: {blob.sha256[:12]}")
    return resolved


def _compute_archive_checksum(
    *,
    schema: str,
    cartridge_uid: str,
    release_uid: str,
    version: str,
    export_profile: str,
    allow_fork: bool,
    data_files: dict,
    media_files: list,
) -> str:
    payload = {
        "schema": schema,
        "cartridge_uid": cartridge_uid,
        "release_uid": release_uid,
        "version": version,
        "export_profile": export_profile,
        "allow_fork": bool(allow_fork),
        "data_files": data_files,
        "media_files": media_files,
    }
    return _sha256_text(_canonical_json(payload))


def _media_root() -> Path:
    return Path(settings.MEDIA_ROOT).resolve()


def _tmp_exports_dir() -> Path:
    d = _media_root() / "cartridges" / "tmp_exports"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ==============================================================================
# 权限与文件名
# ==============================================================================

def can_export_cartridge(user, cartridge: Cartridge) -> tuple[bool, str]:
    """
    判定用户是否允许导出指定卡带为 .spritedeck 离线包。

    规则：
      - 未认证 -> False
      - 无 latest_release -> False
      - is_superuser -> True
      - origin_type == "AUTHORED" 且 owner_id == user.id -> True
      - 其余情况：需通过 resolve_cartridge_access，且 cartridge.allow_fork == True
    """
    if user is None or not getattr(user, "is_authenticated", False):
        return False, "请先登录后再导出卡带"
    if not cartridge.latest_release_id:
        return False, "该卡带尚未发布任何版本快照，暂无法导出"
    if getattr(user, "is_superuser", False):
        return True, ""
    if cartridge.origin_type == "AUTHORED" and cartridge.owner_id == user.id:
        return True, ""

    allowed, err, _ = resolve_cartridge_access(user, cartridge)
    if not allowed:
        return False, err or "无权访问该卡带"
    if not cartridge.allow_fork:
        return False, "作者已关闭该卡带的复刻与导出权限"
    return True, ""


def build_archive_filename(cartridge: Cartridge, release: CartridgeRelease, *, profile: str = "full") -> str:
    """构造安全的导出文件名：<slug>_v<version>[_light].spritedeck"""
    def _clean_slug(text: str, fallback: str, max_len: int) -> str:
        s = _CONTROL_CHARS_RE.sub("", str(text or ""))
        s = _ILLEGAL_FILENAME_RE.sub("_", s)
        s = re.sub(r"\s+", "_", s).strip(" ._")
        s = re.sub(r"_+", "_", s)
        return (s[:max_len].strip(" ._") or fallback)

    title_slug = _clean_slug(cartridge.title, "cartridge", 64)
    ver_slug = _clean_slug(release.version, "1.0.0", 32)
    suffix = "_light" if profile == "light" else ""
    return f"{title_slug}_v{ver_slug}{suffix}.spritedeck"


# ==============================================================================
# 导出体积估算与流式打包
# ==============================================================================

def estimate_release_archive(release: CartridgeRelease) -> dict[str, Any]:
    """纯 DB 聚合去重统计完整包与轻享包预估体积（不扫盘）"""
    chapters_count = release.chapters.count()
    kps_count = release.knowledge_points.count()
    papers_count = release.papers.count()
    questions_count = release.questions.count()
    notes_count = release.notes.count()
    mindmaps_count = release.mindmaps.count()

    raw_ids: set[int] = set()
    other_ids: set[int] = set()

    for raw_id, img_id, ans_id in release.questions.values_list(
        "raw_image_blob_id", "image_blob_id", "answer_image_blob_id"
    ):
        if raw_id:
            raw_ids.add(raw_id)
        if img_id:
            other_ids.add(img_id)
        if ans_id:
            other_ids.add(ans_id)

    for note_img_id in release.notes.values_list("image_blob_id", flat=True):
        if note_img_id:
            other_ids.add(note_img_id)

    all_ids = raw_ids | other_ids
    size_map: dict[int, int] = {}
    if all_ids:
        for bid, sz in MediaBlob.objects.filter(id__in=all_ids).values_list("id", "size_bytes"):
            size_map[bid] = int(sz or 0)

    full_media_bytes = sum(size_map.get(bid, 0) for bid in all_ids)
    light_media_bytes = sum(size_map.get(bid, 0) for bid in other_ids)
    raw_media_bytes = sum(size_map.get(bid, 0) for bid in raw_ids)

    # 估算 JSON 文本压缩后开销（保守留余量）
    json_overhead = (
        2048
        + chapters_count * 200
        + kps_count * 500
        + papers_count * 200
        + questions_count * 1200
        + notes_count * 1500
        + mindmaps_count * 4000
    )

    stats = {
        "chapters_count": chapters_count,
        "knowledge_points_count": kps_count,
        "papers_count": papers_count,
        "questions_count": questions_count,
        "notes_count": notes_count,
        "mindmaps_count": mindmaps_count,
        "media_count": len(all_ids),
        "media_total_bytes": full_media_bytes,
    }

    return {
        "release_id": release.id,
        "version": release.version,
        "stats": stats,
        "full": {
            "media_count": len(all_ids),
            "media_bytes": full_media_bytes,
            "estimated_bytes": full_media_bytes + json_overhead,
        },
        "light": {
            "media_count": len(other_ids),
            "media_bytes": light_media_bytes,
            "estimated_bytes": light_media_bytes + json_overhead,
        },
        "raw_images": {
            "count": len(raw_ids),
            "bytes": raw_media_bytes,
        },
    }


def _collect_release_export_payload(
    release: CartridgeRelease,
    *,
    include_raw_images: bool,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, MediaBlob]]:
    """
    从不可变快照中提取 6 张脱敏 data/*.json 数组与去重后的 MediaBlob 映射。
    严格不输出任何 DB 整数 id、owner.username、email、user_id、服务器域名、分享口令或错题数据。
    """
    chapters_qs = list(release.chapters.select_related("parent").order_by("order", "id"))
    ordered_chapters = _sort_chapters_parent_first(chapters_qs)
    chapter_uid_by_id = {ch.id: str(ch.source_uid) for ch in ordered_chapters}

    chapters_data = [
        {
            "uid": str(ch.source_uid),
            "parent_uid": chapter_uid_by_id.get(ch.parent_id) if ch.parent_id else None,
            "name": ch.name,
            "order": ch.order,
        }
        for ch in ordered_chapters
    ]

    kps = list(
        release.knowledge_points.select_related("chapter")
        .order_by("chapter__order", "-importance", "-frequency", "id")
    )
    kps_data = [
        {
            "uid": str(kp.source_uid),
            "chapter_uid": chapter_uid_by_id.get(kp.chapter_id),
            "name": kp.name,
            "importance": kp.importance,
            "frequency": kp.frequency,
            "examiner_style": kp.examiner_style or "",
            "core_formulas": kp.core_formulas or "",
            "summary_notes": kp.summary_notes or "",
        }
        for kp in kps
    ]

    papers = list(release.papers.order_by("category_name", "order", "id"))
    paper_uid_by_id = {p.id: str(p.source_uid) for p in papers}
    papers_data = [
        {
            "uid": str(p.source_uid),
            "category_uid": str(p.category_uid),
            "category_name": p.category_name,
            "sequence": p.sequence,
            "order": p.order,
        }
        for p in papers
    ]

    used_blobs: dict[str, MediaBlob] = {}

    def _register_blob(blob: Optional[MediaBlob]) -> Optional[str]:
        if blob is None or not blob.sha256:
            return None
        digest = blob.sha256.lower()
        if digest not in used_blobs:
            used_blobs[digest] = blob
        return digest

    questions = list(
        release.questions.select_related(
            "paper", "chapter", "raw_image_blob", "image_blob", "answer_image_blob"
        )
        .prefetch_related("knowledge_points")
        .order_by("-year", "page", "id")
    )
    questions_data = []
    for q in questions:
        raw_sha = _register_blob(q.raw_image_blob) if include_raw_images else None
        img_sha = _register_blob(q.image_blob)
        ans_sha = _register_blob(q.answer_image_blob)
        kp_uids = sorted(str(kp.source_uid) for kp in q.knowledge_points.all())
        questions_data.append({
            "uid": str(q.source_uid),
            "paper_uid": paper_uid_by_id.get(q.paper_id) if q.paper_id else None,
            "chapter_uid": chapter_uid_by_id.get(q.chapter_id) if q.chapter_id else None,
            "knowledge_point_uids": kp_uids,
            "year": q.year,
            "source": q.source or "",
            "question_type": q.question_type,
            "question_type_display": q.question_type_display or "",
            "question_number": q.question_number or "",
            "page": q.page,
            "score": float(q.score) if q.score is not None else 0.0,
            "difficulty": q.difficulty,
            "truncation_type": q.truncation_type or "NONE",
            "content": q.content or "",
            "options": copy.deepcopy(q.options) if isinstance(q.options, dict) else {},
            "sub_questions": copy.deepcopy(q.sub_questions) if isinstance(q.sub_questions, list) else [],
            "answer": q.answer or "",
            "analysis": q.analysis or "",
            "trap_analysis": q.trap_analysis or "",
            "raw_image_sha256": raw_sha,
            "image_sha256": img_sha,
            "answer_image_sha256": ans_sha,
        })

    notes = list(
        release.notes.select_related("chapter", "image_blob")
        .prefetch_related("knowledge_points", "related_questions")
        .order_by("id")
    )
    notes_data = []
    for n in notes:
        note_img_sha = _register_blob(n.image_blob)
        kp_uids = sorted(str(kp.source_uid) for kp in n.knowledge_points.all())
        rel_q_uids = sorted(str(rq.source_uid) for rq in n.related_questions.all())
        notes_data.append({
            "uid": str(n.source_uid),
            "chapter_uid": chapter_uid_by_id.get(n.chapter_id) if n.chapter_id else None,
            "knowledge_point_uids": kp_uids,
            "related_question_uids": rel_q_uids,
            "title": n.title,
            "note_type": n.note_type or "ARTICLE",
            "spark_type": n.spark_type or "INTUITION",
            "content": n.content or "",
            "image_sha256": note_img_sha,
        })

    mindmaps = list(release.mindmaps.order_by("id"))
    mindmaps_data = [
        {
            "uid": str(m.source_uid),
            "title": m.title,
            "description": m.description or "",
            "structure_data": _sanitize_archive_mindmap(m.structure_data or {}),
        }
        for m in mindmaps
    ]

    datasets = {
        "chapters": chapters_data,
        "knowledge_points": kps_data,
        "papers": papers_data,
        "questions": questions_data,
        "notes": notes_data,
        "mindmaps": mindmaps_data,
    }
    return datasets, used_blobs


def build_spritedeck_archive(
    release: CartridgeRelease,
    dest_path: Path,
    *,
    include_raw_images: bool = True,
    author_label: str = "",
) -> dict[str, Any]:
    """流式打包快照为 .spritedeck 离线包，原子写入 dest_path"""
    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    cartridge = release.cartridge
    export_profile = "full" if include_raw_images else "light"
    filename = build_archive_filename(cartridge, release, profile=export_profile)
    cleaned_author = _clean_author_label(author_label)

    datasets, used_blobs = _collect_release_export_payload(
        release,
        include_raw_images=bool(include_raw_images),
    )

    fd, tmp_name = tempfile.mkstemp(prefix=".export_", suffix=".spritedeck.tmp", dir=str(dest.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)

    try:
        data_files_manifest: dict[str, dict[str, Any]] = {}
        media_files_manifest: list[dict[str, Any]] = []

        with zipfile.ZipFile(tmp_path, mode="w", allowZip64=True) as zf:
            # 1. 写入 6 份脱敏 JSON 数据（ZIP_DEFLATED）
            for key in _DATA_FILE_KEYS:
                rows = datasets[key]
                raw_bytes = _canonical_json_bytes(rows)
                arc_path = f"data/{key}.json"
                info = zipfile.ZipInfo(arc_path)
                info.compress_type = zipfile.ZIP_DEFLATED
                zf.writestr(info, raw_bytes, compress_type=zipfile.ZIP_DEFLATED)
                data_files_manifest[key] = {
                    "path": arc_path,
                    "sha256": _sha256_bytes(raw_bytes),
                    "count": len(rows),
                }
                # 尽早释放引用降低内存占用
                del raw_bytes

            # 2. 流式写入媒体文件（ZIP_STORED 零二次压缩）
            for digest in sorted(used_blobs.keys()):
                blob = used_blobs[digest]
                src_path = _resolve_blob_path(blob)
                ext = _normalize_ext(blob.ext or src_path.suffix)
                arc_path = f"media/{digest[:2]}/{digest}{ext}"
                info = zipfile.ZipInfo(arc_path)
                info.compress_type = zipfile.ZIP_STORED

                hasher = hashlib.sha256()
                actual_size = 0
                with src_path.open("rb") as src_fh, zf.open(info, mode="w") as dst_fh:
                    while True:
                        chunk = src_fh.read(_STREAM_CHUNK_SIZE)
                        if not chunk:
                            break
                        hasher.update(chunk)
                        dst_fh.write(chunk)
                        actual_size += len(chunk)

                actual_sha = hasher.hexdigest()
                if actual_sha != digest:
                    raise ArchiveValidationError(f"媒体文件校验和损坏: {digest[:12]}")

                media_files_manifest.append({
                    "path": arc_path,
                    "sha256": digest,
                    "ext": ext,
                    "size_bytes": actual_size,
                    "width": int(blob.width or 0),
                    "height": int(blob.height or 0),
                })

            # 3. 构建并写入 manifest.json（ZIP_DEFLATED）
            cartridge_uid = str(cartridge.origin_uid or cartridge.uid)
            release_uid = str(release.origin_release_uid or release.uid)
            stats = {
                "chapters_count": data_files_manifest["chapters"]["count"],
                "knowledge_points_count": data_files_manifest["knowledge_points"]["count"],
                "papers_count": data_files_manifest["papers"]["count"],
                "questions_count": data_files_manifest["questions"]["count"],
                "notes_count": data_files_manifest["notes"]["count"],
                "mindmaps_count": data_files_manifest["mindmaps"]["count"],
                "media_count": len(media_files_manifest),
                "media_total_bytes": sum(m["size_bytes"] for m in media_files_manifest),
            }
            checksum = _compute_archive_checksum(
                schema=ARCHIVE_SCHEMA_VERSION,
                cartridge_uid=cartridge_uid,
                release_uid=release_uid,
                version=release.version,
                export_profile=export_profile,
                allow_fork=bool(cartridge.allow_fork),
                data_files=data_files_manifest,
                media_files=media_files_manifest,
            )
            manifest = {
                "schema": ARCHIVE_SCHEMA_VERSION,
                "format": "spritedeck-archive",
                "export_profile": export_profile,
                "include_raw_images": bool(include_raw_images),
                "cartridge_uid": cartridge_uid,
                "release_uid": release_uid,
                "version": release.version,
                "title": cartridge.title,
                "summary": cartridge.summary or "",
                "subject_tag": cartridge.subject_tag or "",
                "subject_name": cartridge.subject_name or "",
                "cover_icon": cartridge.cover_icon or "🎴",
                "cover_color": cartridge.cover_color or "#2563eb",
                "allow_fork": bool(cartridge.allow_fork),
                "author": cleaned_author,
                "changelog": release.changelog or "",
                "created_at": release.created_at.isoformat() if release.created_at else timezone.now().isoformat(),
                "stats": stats,
                "data_files": data_files_manifest,
                "media_files": media_files_manifest,
                "archive_checksum_sha256": checksum,
            }
            manifest_info = zipfile.ZipInfo("manifest.json")
            manifest_info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(manifest_info, _canonical_json_bytes(manifest), compress_type=zipfile.ZIP_DEFLATED)

        os.replace(tmp_path, dest)
        size_bytes = dest.stat().st_size
        return {
            "filename": filename,
            "path": str(dest),
            "size_bytes": size_bytes,
            "export_profile": export_profile,
            "include_raw_images": bool(include_raw_images),
            "checksum_sha256": checksum,
            "stats": stats,
            "manifest": manifest,
        }
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


# ==============================================================================
# 流式导出 HTTP 响应与临时文件清理
# ==============================================================================

class _AutoCleanupFileResponse(FileResponse):
    """响应流关闭时自动删除临时导出文件"""

    def __init__(self, *args, cleanup_path: Optional[Path] = None, **kwargs):
        super().__init__(*args, **kwargs)
        self._cleanup_path = cleanup_path

    def close(self):
        try:
            super().close()
        finally:
            if self._cleanup_path is not None:
                try:
                    if self._cleanup_path.exists():
                        self._cleanup_path.unlink()
                except OSError:
                    pass
                self._cleanup_path = None


def cleanup_stale_tmp_exports(max_age_seconds: int = 7200) -> int:
    """清理过期的临时导出文件，返回删除文件数"""
    exports_dir = _tmp_exports_dir()
    now = time.time()
    removed = 0
    for entry in exports_dir.iterdir():
        if not entry.is_file():
            continue
        try:
            if now - entry.stat().st_mtime > max_age_seconds:
                entry.unlink()
                removed += 1
        except OSError:
            continue
    return removed


def create_streaming_export_response(
    release: CartridgeRelease,
    *,
    include_raw_images: bool = True,
    author_label: str = "",
) -> FileResponse:
    """生成流式下载的 .spritedeck FileResponse，关闭时自动删除临时文件"""
    cleanup_stale_tmp_exports()
    exports_dir = _tmp_exports_dir()
    tmp_path = exports_dir / f"{uuid_lib.uuid4().hex}.spritedeck"

    try:
        result = build_spritedeck_archive(
            release,
            tmp_path,
            include_raw_images=include_raw_images,
            author_label=author_label,
        )
        filename = result["filename"]
        size_bytes = result["size_bytes"]
        ascii_fallback = f"cartridge_{result['export_profile']}.spritedeck"
        quoted_utf8 = quote(filename, safe="")

        fh = tmp_path.open("rb")
        response = _AutoCleanupFileResponse(
            fh,
            as_attachment=True,
            filename=filename,
            content_type=ARCHIVE_MIME_TYPE,
            cleanup_path=tmp_path,
        )
        response["Content-Disposition"] = (
            f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{quoted_utf8}'
        )
        response["Content-Length"] = str(size_bytes)
        response["X-Archive-Checksum"] = result["checksum_sha256"]
        response["X-Archive-Profile"] = result["export_profile"]
        response["Cache-Control"] = "no-store"
        return response
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


# ==============================================================================
# 归档包安全校验与体检 (Inspect)
# ==============================================================================

def _validate_zip_entry_name(name: str) -> None:
    """严格防御 Zip-Slip 与非法成员路径"""
    if not name or "\x00" in name:
        raise ArchiveValidationError("压缩包包含空路径或非法控制字符")
    if "\\" in name or name.startswith("/") or _DRIVE_LETTER_RE.match(name):
        raise ArchiveValidationError(f"压缩包包含非法绝对路径或反斜杠: {name}")
    parts = name.split("/")
    for part in parts:
        if part in ("", ".", ".."):
            raise ArchiveValidationError(f"压缩包包含不安全的路径段: {name}")


def _read_entry_bounded(
    zf: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    *,
    max_entry_bytes: int,
    budget_state: dict[str, int],
) -> bytes:
    """受单文件上限与总解压字节上限双重约束地读取 JSON 成员"""
    chunks: list[bytes] = []
    entry_read = 0
    with zf.open(info, "r") as fh:
        while True:
            chunk = fh.read(_STREAM_CHUNK_SIZE)
            if not chunk:
                break
            entry_read += len(chunk)
            if entry_read > max_entry_bytes:
                raise ArchiveValidationError(f"数据文件超出大小上限: {info.filename}")
            budget_state["total_read"] += len(chunk)
            if budget_state["total_read"] > MAX_UNCOMPRESSED_BYTES:
                raise ArchiveValidationError("归档包解压总大小超出安全上限")
            chunks.append(chunk)
    return b"".join(chunks)


def _xml_local_name(tag_or_attr: str) -> str:
    """提取 XML 标签或属性的本地名（剥离命名空间前缀并转小写）"""
    if "}" in tag_or_attr:
        return tag_or_attr.split("}", 1)[-1].lower()
    return tag_or_attr.lower()


def _parse_svg_dimension(raw: Optional[str]) -> int:
    """解析 SVG 长度属性为非负整数像素/点值，无法解析返回 0"""
    if not raw:
        return 0
    m = _SVG_LENGTH_RE.match(str(raw))
    if not m:
        return 0
    try:
        val = float(m.group(1))
        return max(0, int(round(val)))
    except (ValueError, TypeError):
        return 0


def _validate_static_svg(raw_bytes: bytes, label: str) -> tuple[int, int, str]:
    """
    安全校验静态 SVG 矢量图（防御 XXE / Billion Laughs / 脚本注入 / 外链加载）。
    兼容 potrace / Inkscape 导出的无内部 DTD 子集的纯静态矢量图。
    """
    if len(raw_bytes) > MAX_SVG_ENTRY_BYTES:
        raise ArchiveValidationError(f"SVG 媒体文件超出单文件大小上限: {label}")

    if _SVG_DTD_BLOCK_RE.search(raw_bytes) or _SVG_DOCTYPE_INTERNAL_RE.search(raw_bytes):
        raise ArchiveValidationError(f"SVG 包含不安全的 DTD/实体声明: {label}")

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raise ArchiveValidationError(f"SVG 媒体文件不是合法的 UTF-8 编码: {label}")

    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        raise ArchiveValidationError(f"SVG 媒体文件 XML 语法损坏: {label}")

    if _xml_local_name(str(root.tag)) != "svg":
        raise ArchiveValidationError(f"SVG 根节点必须为 <svg>: {label}")

    for elem in root.iter():
        tag_local = _xml_local_name(str(elem.tag))
        if tag_local in _FORBIDDEN_SVG_TAGS:
            raise ArchiveValidationError(f"SVG 包含不安全的动态或嵌入标签 <{tag_local}>: {label}")

        if tag_local == "style" and elem.text:
            style_text = elem.text
            style_compact = _CONTROL_CHARS_RE.sub("", style_text)
            if _SVG_STYLE_BLOCK_RE.search(style_text) or _SVG_STYLE_BLOCK_RE.search(style_compact):
                raise ArchiveValidationError(f"SVG <style> 包含不安全声明: {label}")

        for attr_name, attr_val in elem.attrib.items():
            attr_local = _xml_local_name(str(attr_name))
            if attr_local.startswith("on"):
                raise ArchiveValidationError(f"SVG 包含不安全的事件属性 {attr_local}: {label}")

            val_str = str(attr_val or "")
            if attr_local in ("href", "src", "action", "formaction"):
                compact = re.sub(r"[\s\x00-\x1f\x7f]+", "", val_str).lower()
                if (
                    any(tok in compact for tok in _SVG_URI_FORBIDDEN_SUBSTR)
                    or compact.startswith(("http://", "https://", "//"))
                ):
                    raise ArchiveValidationError(f"SVG 包含不安全的链接引用 ({attr_local}): {label}")
            elif attr_local == "style":
                style_compact = _CONTROL_CHARS_RE.sub("", val_str)
                if _SVG_STYLE_BLOCK_RE.search(val_str) or _SVG_STYLE_BLOCK_RE.search(style_compact):
                    raise ArchiveValidationError(f"SVG style 属性包含不安全声明: {label}")

    width = _parse_svg_dimension(root.attrib.get("width"))
    height = _parse_svg_dimension(root.attrib.get("height"))
    if width <= 0 or height <= 0:
        view_box = root.attrib.get("viewBox") or root.attrib.get("viewbox") or ""
        parts = [p for p in re.split(r"[\s,]+", str(view_box).strip()) if p]
        if len(parts) == 4:
            try:
                vb_w = max(0, int(round(float(parts[2]))))
                vb_h = max(0, int(round(float(parts[3]))))
                if width <= 0:
                    width = vb_w
                if height <= 0:
                    height = vb_h
            except (ValueError, TypeError):
                pass

    return int(width), int(height), "SVG"


def _verify_media_file(file_obj_or_path: Any, filename: str, ext: str) -> tuple[int, int, str]:
    """统一校验归档包内媒体文件：静态 .svg 走 XML 安全校验，其余位图走 Pillow 魔数验真"""
    norm_ext = (ext or Path(filename).suffix).strip().lower()
    if norm_ext == ".svg":
        if isinstance(file_obj_or_path, (str, Path)):
            raw_bytes = Path(file_obj_or_path).read_bytes()
        else:
            file_obj_or_path.seek(0)
            raw_bytes = file_obj_or_path.read()
        return _validate_static_svg(raw_bytes, filename)

    try:
        if not isinstance(file_obj_or_path, (str, Path)):
            file_obj_or_path.seek(0)
        with Image.open(file_obj_or_path) as img:
            fmt = (img.format or "").upper()
            if fmt not in _ALLOWED_PILLOW_FORMATS:
                raise ArchiveValidationError(f"不支持的媒体图片格式 ({fmt}): {filename}")
            img.verify()
        if not isinstance(file_obj_or_path, (str, Path)):
            file_obj_or_path.seek(0)
        with Image.open(file_obj_or_path) as img2:
            width, height = img2.size
            fmt2 = (img2.format or "").upper()
        return int(width), int(height), fmt2
    except ArchiveValidationError:
        raise
    except Exception:
        raise ArchiveValidationError(f"媒体文件损坏或非合法图片: {filename}")


def _verify_media_entry_stream(
    zf: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    *,
    expected_sha256: str,
    expected_size: int,
    budget_state: dict[str, int],
    verify_pil: bool = True,
) -> tuple[int, int, str]:
    """流式校验单个媒体文件的 SHA-256、真实大小及图片/静态 SVG 合法性（低内存）"""
    hasher = hashlib.sha256()
    entry_read = 0
    with tempfile.NamedTemporaryFile(prefix="sd_verify_", suffix=".tmp", delete=True) as tmp_fh:
        with zf.open(info, "r") as src_fh:
            while True:
                chunk = src_fh.read(_STREAM_CHUNK_SIZE)
                if not chunk:
                    break
                entry_read += len(chunk)
                if entry_read > MAX_MEDIA_ENTRY_BYTES:
                    raise ArchiveValidationError(f"媒体文件超出单文件大小上限: {info.filename}")
                budget_state["total_read"] += len(chunk)
                if budget_state["total_read"] > MAX_UNCOMPRESSED_BYTES:
                    raise ArchiveValidationError("归档包解压总大小超出安全上限")
                hasher.update(chunk)
                tmp_fh.write(chunk)

        if entry_read != expected_size:
            raise ArchiveValidationError(f"媒体文件大小与清单不一致: {info.filename}")
        actual_sha = hasher.hexdigest()
        if not hmac.compare_digest(actual_sha, expected_sha256):
            raise ArchiveValidationError(f"媒体文件 SHA-256 校验失败: {info.filename}")

        if not verify_pil:
            return 0, 0, ""

        tmp_fh.flush()
        entry_ext = Path(info.filename).suffix.lower()
        return _verify_media_file(tmp_fh, info.filename, entry_ext)


def _validate_int_field(
    value: Any,
    field_name: str,
    *,
    min_value: int = 0,
    max_value: Optional[int] = None,
    allow_none: bool = False,
) -> Optional[int]:
    """严格校验整数字段（拒绝 bool/str/float 及越界负值）"""
    if value is None:
        if allow_none:
            return None
        raise ArchiveValidationError(f"字段 {field_name} 不能为空且必须为整数")
    if isinstance(value, bool) or not isinstance(value, int):
        raise ArchiveValidationError(f"字段 {field_name} 必须为整数")
    if value < min_value:
        raise ArchiveValidationError(f"字段 {field_name} 不能小于 {min_value}")
    if max_value is not None and value > max_value:
        raise ArchiveValidationError(f"字段 {field_name} 不能大于 {max_value}")
    return value


def _validate_uid_list_field(value: Any, field_name: str) -> None:
    """严格校验 UID 数组字段必须为 list 且元素均为合法 UUID 字符串"""
    if value is None:
        return
    if not isinstance(value, list):
        raise ArchiveValidationError(f"字段 {field_name} 必须为数组")
    for item in value:
        _parse_uuid(item, f"{field_name}[]")


def _validate_score_field(value: Any, field_name: str) -> None:
    """校验题目分值必须为非负有限数值"""
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ArchiveValidationError(f"字段 {field_name} 必须为数值")
    try:
        dec = Decimal(str(value))
    except Exception:
        raise ArchiveValidationError(f"字段 {field_name} 不是合法数值")
    if not dec.is_finite() or dec < 0 or dec > Decimal("9999.9"):
        raise ArchiveValidationError(f"字段 {field_name} 超出合法分值范围")


def _validate_and_load_archive(archive_path: Path, *, verify_media_pil: bool = True) -> dict[str, Any]:
    """完整校验 .spritedeck 归档包安全性与完整性并加载结构化数据"""
    path = Path(archive_path)
    if not path.is_file():
        raise ArchiveValidationError("归档包文件不存在")

    archive_size = path.stat().st_size
    if archive_size <= 0:
        raise ArchiveValidationError("归档包文件为空")
    if archive_size > MAX_ARCHIVE_BYTES:
        raise ArchiveValidationError(f"归档包大小超出上限 ({MAX_ARCHIVE_BYTES // (1024 * 1024)}MB)")

    try:
        zf = zipfile.ZipFile(path, mode="r")
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError):
        raise ArchiveValidationError("不是合法的 .spritedeck (ZIP) 归档包")

    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_ZIP_ENTRIES:
            raise ArchiveValidationError(f"归档包内文件数量超出上限 ({MAX_ZIP_ENTRIES})")

        expected_data_paths = {f"data/{k}.json" for k in _DATA_FILE_KEYS}
        seen_names: set[str] = set()
        info_map: dict[str, zipfile.ZipInfo] = {}
        media_entry_names: set[str] = set()
        declared_total_bytes = 0

        for info in infos:
            name = info.filename
            _validate_zip_entry_name(name)

            if name in seen_names:
                raise ArchiveValidationError(f"归档包包含重复条目: {name}")
            seen_names.add(name)

            # 严禁符号链接
            mode = (info.external_attr >> 16) & _S_IFMT
            if mode == _S_IFLNK:
                raise ArchiveValidationError(f"归档包包含非法符号链接: {name}")

            # 路径白名单检查
            if name == "manifest.json" or name in expected_data_paths:
                if info.file_size > MAX_JSON_ENTRY_BYTES:
                    raise ArchiveValidationError(f"数据文件声明大小超限: {name}")
            elif _MEDIA_ENTRY_RE.match(name):
                if info.file_size > MAX_MEDIA_ENTRY_BYTES:
                    raise ArchiveValidationError(f"媒体文件声明大小超限: {name}")
                media_entry_names.add(name)
            else:
                raise ArchiveValidationError(f"归档包包含未授权的非法路径: {name}")

            declared_total_bytes += info.file_size
            if declared_total_bytes > MAX_UNCOMPRESSED_BYTES:
                raise ArchiveValidationError("归档包声明解压总大小超出安全上限")

            info_map[name] = info

        if "manifest.json" not in info_map:
            raise ArchiveValidationError("归档包缺少 manifest.json")
        for key in _DATA_FILE_KEYS:
            dp = f"data/{key}.json"
            if dp not in info_map:
                raise ArchiveValidationError(f"归档包缺少必要的数据文件: {dp}")

        budget_state = {"total_read": 0}

        # 读取并校验 manifest.json
        raw_manifest = _read_entry_bounded(
            zf,
            info_map["manifest.json"],
            max_entry_bytes=MAX_JSON_ENTRY_BYTES,
            budget_state=budget_state,
        )
        try:
            manifest = json.loads(raw_manifest.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ArchiveValidationError("manifest.json 不是合法的 UTF-8 JSON")

        if not isinstance(manifest, dict):
            raise ArchiveValidationError("manifest.json 顶层必须为对象")
        if manifest.get("schema") != ARCHIVE_SCHEMA_VERSION:
            raise ArchiveValidationError(f"不支持的归档协议版本: {manifest.get('schema')}")
        if manifest.get("format") != "spritedeck-archive":
            raise ArchiveValidationError(f"不支持的归档格式标识: {manifest.get('format')}")

        export_profile = manifest.get("export_profile")
        if export_profile not in ("full", "light"):
            raise ArchiveValidationError(f"非法的导出规格标识: {export_profile}")

        cartridge_uid = _parse_uuid(manifest.get("cartridge_uid"), "manifest.cartridge_uid")
        release_uid = _parse_uuid(manifest.get("release_uid"), "manifest.release_uid")

        version = str(manifest.get("version") or "").strip()
        if not version or len(version) > 32:
            raise ArchiveValidationError("manifest.version 缺失或长度超过 32 字符")
        title = str(manifest.get("title") or "").strip()
        if not title or len(title) > 120:
            raise ArchiveValidationError("manifest.title 缺失或长度超过 120 字符")
        allow_fork = manifest.get("allow_fork")
        if not isinstance(allow_fork, bool):
            raise ArchiveValidationError("manifest.allow_fork 必须为布尔值")

        data_files = manifest.get("data_files")
        if not isinstance(data_files, dict) or set(data_files.keys()) != set(_DATA_FILE_KEYS):
            raise ArchiveValidationError("manifest.data_files 键集合不符合契约")

        media_files = manifest.get("media_files")
        if not isinstance(media_files, list):
            raise ArchiveValidationError("manifest.media_files 必须为数组")

        # 校验 manifest.media_files 格式与压缩包成员集合完全一致
        declared_media_paths: set[str] = set()
        media_by_sha: dict[str, dict[str, Any]] = {}
        for m in media_files:
            if not isinstance(m, dict):
                raise ArchiveValidationError("manifest.media_files 包含非法项")
            m_path = str(m.get("path") or "")
            m_sha = str(m.get("sha256") or "").lower()
            m_ext = str(m.get("ext") or "").lower()
            m_size = m.get("size_bytes")
            match = _MEDIA_ENTRY_RE.match(m_path)
            if not match:
                raise ArchiveValidationError(f"manifest.media_files 路径非法: {m_path}")
            if not _SHA256_RE.match(m_sha) or match.group(1) != m_sha[:2] or match.group(2) != m_sha:
                raise ArchiveValidationError(f"manifest.media_files 路径与 SHA-256 不匹配: {m_path}")
            if not isinstance(m_size, int) or m_size < 0 or m_size > MAX_MEDIA_ENTRY_BYTES:
                raise ArchiveValidationError(f"manifest.media_files size_bytes 非法: {m_path}")
            if m_path in declared_media_paths:
                raise ArchiveValidationError(f"manifest.media_files 存在重复路径: {m_path}")
            declared_media_paths.add(m_path)
            media_by_sha[m_sha] = {
                "path": m_path,
                "sha256": m_sha,
                "ext": m_ext,
                "size_bytes": m_size,
                "width": int(m.get("width") or 0),
                "height": int(m.get("height") or 0),
            }

        if declared_media_paths != media_entry_names:
            raise ArchiveValidationError("归档包媒体文件集合与 manifest.media_files 声明不一致")

        # 校验整体归档校验和
        expected_checksum = str(manifest.get("archive_checksum_sha256") or "").lower()
        recomputed_checksum = _compute_archive_checksum(
            schema=manifest["schema"],
            cartridge_uid=cartridge_uid,
            release_uid=release_uid,
            version=version,
            export_profile=export_profile,
            allow_fork=allow_fork,
            data_files=data_files,
            media_files=media_files,
        )
        if not _SHA256_RE.match(expected_checksum) or not hmac.compare_digest(expected_checksum, recomputed_checksum):
            raise ArchiveValidationError("archive_checksum_sha256 校验失败，归档包可能已被篡改")

        # 读取并校验 6 份 data/*.json
        datasets: dict[str, list[dict[str, Any]]] = {}
        for key in _DATA_FILE_KEYS:
            meta = data_files.get(key)
            expected_path = f"data/{key}.json"
            if not isinstance(meta, dict) or meta.get("path") != expected_path:
                raise ArchiveValidationError(f"manifest.data_files.{key} 路径声明非法")
            expected_sha = str(meta.get("sha256") or "").lower()
            expected_count = meta.get("count")
            if not _SHA256_RE.match(expected_sha) or not isinstance(expected_count, int) or expected_count < 0:
                raise ArchiveValidationError(f"manifest.data_files.{key} 摘要或数量非法")

            raw_bytes = _read_entry_bounded(
                zf,
                info_map[expected_path],
                max_entry_bytes=MAX_JSON_ENTRY_BYTES,
                budget_state=budget_state,
            )
            actual_sha = _sha256_bytes(raw_bytes)
            if not hmac.compare_digest(actual_sha, expected_sha):
                raise ArchiveValidationError(f"数据文件校验失败: {expected_path}")

            try:
                rows = json.loads(raw_bytes.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise ArchiveValidationError(f"数据文件不是合法的 UTF-8 JSON: {expected_path}")

            if not isinstance(rows, list):
                raise ArchiveValidationError(f"数据文件顶层必须为数组: {expected_path}")
            if len(rows) != expected_count:
                raise ArchiveValidationError(f"数据文件条数与清单不一致: {expected_path}")
            datasets[key] = rows

        # 校验 data/*.json 字段类型与媒体引用完整性（防御恶意或损坏包引发入库 500）
        referenced_shas: set[str] = set()
        for q in datasets["questions"]:
            if not isinstance(q, dict):
                raise ArchiveValidationError("questions.json 包含非法记录")
            _parse_uuid(q.get("uid"), "questions[].uid")
            _optional_uuid(q.get("paper_uid"), "questions[].paper_uid")
            _optional_uuid(q.get("chapter_uid"), "questions[].chapter_uid")
            _validate_uid_list_field(q.get("knowledge_point_uids"), "questions[].knowledge_point_uids")
            _validate_int_field(q.get("year"), "questions[].year", min_value=0, allow_none=True)
            _validate_int_field(q.get("page"), "questions[].page", min_value=0, allow_none=True)
            _validate_int_field(q.get("difficulty"), "questions[].difficulty", min_value=0, max_value=10, allow_none=True)
            _validate_score_field(q.get("score"), "questions[].score")
            if q.get("options") is not None and not isinstance(q.get("options"), dict):
                raise ArchiveValidationError("字段 questions[].options 必须为对象")
            if q.get("sub_questions") is not None and not isinstance(q.get("sub_questions"), list):
                raise ArchiveValidationError("字段 questions[].sub_questions 必须为数组")
            for field in ("raw_image_sha256", "image_sha256", "answer_image_sha256"):
                val = q.get(field)
                if val is not None and val != "":
                    if not isinstance(val, str):
                        raise ArchiveValidationError(f"字段 questions[].{field} 必须为字符串")
                    val_l = val.lower()
                    if val_l not in media_by_sha:
                        raise ArchiveValidationError(f"题目引用的媒体不存在于包内: {val_l[:12]}")
                    referenced_shas.add(val_l)

        for n in datasets["notes"]:
            if not isinstance(n, dict):
                raise ArchiveValidationError("notes.json 包含非法记录")
            _parse_uuid(n.get("uid"), "notes[].uid")
            _optional_uuid(n.get("chapter_uid"), "notes[].chapter_uid")
            _validate_uid_list_field(n.get("knowledge_point_uids"), "notes[].knowledge_point_uids")
            _validate_uid_list_field(n.get("related_question_uids"), "notes[].related_question_uids")
            val = n.get("image_sha256")
            if val is not None and val != "":
                if not isinstance(val, str):
                    raise ArchiveValidationError("字段 notes[].image_sha256 必须为字符串")
                val_l = val.lower()
                if val_l not in media_by_sha:
                    raise ArchiveValidationError(f"笔记引用的媒体不存在于包内: {val_l[:12]}")
                referenced_shas.add(val_l)

        for ch in datasets["chapters"]:
            if not isinstance(ch, dict):
                raise ArchiveValidationError("chapters.json 包含非法记录")
            _parse_uuid(ch.get("uid"), "chapters[].uid")
            _optional_uuid(ch.get("parent_uid"), "chapters[].parent_uid")
            _validate_int_field(ch.get("order"), "chapters[].order", min_value=0, allow_none=True)

        for kp in datasets["knowledge_points"]:
            if not isinstance(kp, dict):
                raise ArchiveValidationError("knowledge_points.json 包含非法记录")
            _parse_uuid(kp.get("uid"), "knowledge_points[].uid")
            _parse_uuid(kp.get("chapter_uid"), "knowledge_points[].chapter_uid")
            _validate_int_field(kp.get("importance"), "knowledge_points[].importance", min_value=0, max_value=10, allow_none=True)
            _validate_int_field(kp.get("frequency"), "knowledge_points[].frequency", min_value=0, allow_none=True)

        for p in datasets["papers"]:
            if not isinstance(p, dict):
                raise ArchiveValidationError("papers.json 包含非法记录")
            _parse_uuid(p.get("uid"), "papers[].uid")
            _parse_uuid(p.get("category_uid"), "papers[].category_uid")
            _validate_int_field(p.get("order"), "papers[].order", min_value=0, allow_none=True)

        for m in datasets["mindmaps"]:
            if not isinstance(m, dict):
                raise ArchiveValidationError("mindmaps.json 包含非法记录")
            _parse_uuid(m.get("uid"), "mindmaps[].uid")
            if m.get("structure_data") is not None and not isinstance(m.get("structure_data"), dict):
                raise ArchiveValidationError("字段 mindmaps[].structure_data 必须为对象")

        # 流式校验每个媒体文件的真实 SHA-256 与 Pillow 验真
        verified_media_meta: dict[str, dict[str, Any]] = {}
        for m_sha, m_meta in media_by_sha.items():
            width, height, fmt = _verify_media_entry_stream(
                zf,
                info_map[m_meta["path"]],
                expected_sha256=m_sha,
                expected_size=m_meta["size_bytes"],
                budget_state=budget_state,
                verify_pil=verify_media_pil,
            )
            verified_media_meta[m_sha] = {
                **m_meta,
                "width": width or m_meta["width"],
                "height": height or m_meta["height"],
                "pillow_format": fmt,
            }

    return {
        "archive_size_bytes": archive_size,
        "manifest": manifest,
        "datasets": datasets,
        "media_by_sha": verified_media_meta,
        "cartridge_uid": cartridge_uid,
        "release_uid": release_uid,
    }


def inspect_spritedeck_archive(archive_path: Path, *, user) -> dict[str, Any]:
    """校验离线归档包并对照当前用户查重，返回安全预览摘要"""
    parsed = _validate_and_load_archive(archive_path, verify_media_pil=True)
    manifest = parsed["manifest"]
    datasets = parsed["datasets"]
    cartridge_uid = parsed["cartridge_uid"]
    release_uid = parsed["release_uid"]
    version = manifest["version"]

    existing_status = "new"
    existing_cartridge_id: Optional[int] = None
    existing_version: Optional[str] = None

    if user is not None and getattr(user, "is_authenticated", False):
        existing_c = (
            Cartridge.objects.select_related("latest_release")
            .filter(owner=user, origin_type="IMPORTED", origin_uid=cartridge_uid)
            .first()
        )
        if existing_c is not None:
            existing_cartridge_id = existing_c.id
            existing_version = existing_c.latest_release.version if existing_c.latest_release_id else None
            has_dup = CartridgeRelease.objects.filter(cartridge=existing_c).filter(
                Q(version=version) | Q(origin_release_uid=release_uid)
            ).exists()
            existing_status = "duplicate_version" if has_dup else "upgrade"

    can_import_personal = bool(manifest["allow_fork"])
    disabled_reason = (
        ""
        if can_import_personal
        else "作者已关闭该卡带的复刻权限，仅支持作为只读卡带挂载导入"
    )

    # 统计试卷内题目数量
    q_count_by_paper: dict[str, int] = {}
    for q in datasets["questions"]:
        p_uid = q.get("paper_uid")
        if p_uid:
            q_count_by_paper[p_uid] = q_count_by_paper.get(p_uid, 0) + 1

    preview = {
        "papers": [
            {
                "uid": p["uid"],
                "category_name": p.get("category_name", ""),
                "sequence": p.get("sequence", ""),
                "question_count": q_count_by_paper.get(p["uid"], 0),
            }
            for p in datasets["papers"]
        ],
        "notes": [
            {
                "uid": n["uid"],
                "title": n.get("title", ""),
                "note_type": n.get("note_type", "ARTICLE"),
                "spark_type": n.get("spark_type", "INTUITION"),
            }
            for n in datasets["notes"]
        ],
        "mindmaps": [
            {
                "uid": m["uid"],
                "title": m.get("title", ""),
                "description": m.get("description", ""),
            }
            for m in datasets["mindmaps"]
        ],
    }

    manifest_summary = {
        "schema": manifest["schema"],
        "format": manifest.get("format", "spritedeck-archive"),
        "export_profile": manifest["export_profile"],
        "include_raw_images": manifest["include_raw_images"],
        "cartridge_uid": cartridge_uid,
        "release_uid": release_uid,
        "version": version,
        "title": manifest["title"],
        "summary": manifest["summary"],
        "subject_tag": manifest["subject_tag"],
        "subject_name": manifest["subject_name"],
        "cover_icon": manifest["cover_icon"],
        "cover_color": manifest["cover_color"],
        "allow_fork": manifest["allow_fork"],
        "author": manifest["author"],
        "changelog": manifest["changelog"],
        "created_at": manifest["created_at"],
        "archive_checksum_sha256": manifest["archive_checksum_sha256"],
    }

    # 同时铺平核心 manifest 字段到顶层并保留 manifest 嵌套对象，兼容前后端与 MCP 双侧契约
    return {
        "valid": True,
        **manifest_summary,
        "manifest": manifest_summary,
        "stats": manifest["stats"],
        "archive_size_bytes": parsed["archive_size_bytes"],
        "existing_status": existing_status,
        "existing_cartridge_id": existing_cartridge_id,
        "existing_version": existing_version,
        "can_import_personal": can_import_personal,
        "personal_import_disabled_reason": disabled_reason,
        "preview": preview,
    }


# ==============================================================================
# 归档包媒体入仓与双模式幂等导入 (Commit)
# ==============================================================================

def _ingest_archive_media(archive_path: Path, media_by_sha: dict[str, dict[str, Any]]) -> dict[str, MediaBlob]:
    """流式将归档包媒体对象写入内容寻址 MediaBlob 仓（已存在零写盘）"""
    if not media_by_sha:
        return {}

    blobs_map: dict[str, MediaBlob] = {}
    media_root = _media_root()

    # 预先查找已存在的 MediaBlob 记录及其文件存在性
    existing_qs = MediaBlob.objects.filter(sha256__in=list(media_by_sha.keys()))
    need_write: dict[str, dict[str, Any]] = {}
    for blob in existing_qs:
        try:
            abs_p = (media_root / blob.file_path).resolve(strict=False)
            abs_p.relative_to(media_root)
            if abs_p.is_file():
                blobs_map[blob.sha256] = blob
        except (ValueError, OSError):
            continue

    for digest, meta in media_by_sha.items():
        if digest not in blobs_map:
            need_write[digest] = meta

    if not need_write:
        return blobs_map

    with zipfile.ZipFile(archive_path, mode="r") as zf:
        for digest, meta in need_write.items():
            target_dir = media_root / "cartridges" / "blobs" / digest[:2]
            target_dir.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(prefix=".imp_", dir=str(target_dir))
            os.close(fd)
            tmp_path = Path(tmp_name)
            try:
                hasher = hashlib.sha256()
                size_bytes = 0
                with zf.open(meta["path"], "r") as src_fh, tmp_path.open("wb") as dst_fh:
                    while True:
                        chunk = src_fh.read(_STREAM_CHUNK_SIZE)
                        if not chunk:
                            break
                        size_bytes += len(chunk)
                        if size_bytes > MAX_MEDIA_ENTRY_BYTES:
                            raise ArchiveValidationError(f"媒体文件超出单文件大小上限: {meta['path']}")
                        hasher.update(chunk)
                        dst_fh.write(chunk)

                actual_sha = hasher.hexdigest()
                if not hmac.compare_digest(actual_sha, digest):
                    raise ArchiveValidationError(f"媒体文件落盘校验失败: {digest[:12]}")

                entry_ext = Path(meta["path"]).suffix.lower()
                width, height, fmt2 = _verify_media_file(tmp_path, meta["path"], entry_ext)

                ext = _normalize_ext(meta.get("ext", "") or entry_ext, pillow_fmt=fmt2)
                rel_path = f"cartridges/blobs/{digest[:2]}/{digest}{ext}"
                dst_path = media_root / rel_path

                # 若并发已落盘或 DB 记录已存在且文件就绪，删除临时文件零冗余写盘
                existing_db = MediaBlob.objects.filter(sha256=digest).first()
                if existing_db is not None:
                    existing_abs = (media_root / existing_db.file_path).resolve(strict=False)
                    if existing_abs.is_file():
                        tmp_path.unlink(missing_ok=True)
                        blobs_map[digest] = existing_db
                        continue

                if dst_path.is_file():
                    tmp_path.unlink(missing_ok=True)
                else:
                    os.replace(tmp_path, dst_path)

                blob, _ = MediaBlob.objects.get_or_create(
                    sha256=digest,
                    defaults={
                        "file_path": rel_path,
                        "ext": ext,
                        "size_bytes": size_bytes,
                        "width": int(width),
                        "height": int(height),
                    },
                )
                blobs_map[digest] = blob
            except Exception:
                tmp_path.unlink(missing_ok=True)
                raise

    return blobs_map


def _sort_chapter_dicts_parent_first(chapter_dicts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """对 JSON 章节数组执行父 -> 子拓扑排序（内置防环）"""
    by_uid = {ch["uid"]: ch for ch in chapter_dicts}
    ordered: list[dict[str, Any]] = []
    visited: set[str] = set()
    in_stack: set[str] = set()

    def _visit(ch: dict[str, Any]) -> None:
        uid = ch["uid"]
        if uid in visited or uid in in_stack:
            return
        in_stack.add(uid)
        p_uid = ch.get("parent_uid")
        if p_uid and p_uid in by_uid:
            _visit(by_uid[p_uid])
        in_stack.discard(uid)
        visited.add(uid)
        ordered.append(ch)

    for ch in sorted(chapter_dicts, key=lambda c: (int(c.get("order") or 0), c["uid"])):
        _visit(ch)
    return ordered


def _commit_mount_cartridge(
    user,
    archive_path: Path,
    parsed: dict[str, Any],
    *,
    auto_mount: bool,
) -> dict[str, Any]:
    """模式 A：隔离导入为私有 IMPORTED 卡带快照并可选自动插卡挂载"""
    manifest = parsed["manifest"]
    datasets = parsed["datasets"]
    cartridge_uid = parsed["cartridge_uid"]
    release_uid = parsed["release_uid"]
    version = manifest["version"]
    author_label = _clean_author_label(manifest.get("author", ""))

    # 幂等快捷检查（在媒体写盘前拦截重复版本）
    existing_c = (
        Cartridge.objects.filter(owner=user, origin_type="IMPORTED", origin_uid=cartridge_uid)
        .select_related("owner", "latest_release")
        .first()
    )
    if existing_c is not None:
        dup_rel = CartridgeRelease.objects.filter(cartridge=existing_c).filter(
            Q(version=version) | Q(origin_release_uid=release_uid)
        ).first()
        if dup_rel is not None:
            install = None
            with transaction.atomic():
                install = (
                    UserCartridgeInstall.objects.select_related(
                        "cartridge", "cartridge__owner", "cartridge__latest_release", "installed_release"
                    )
                    .filter(user=user, cartridge=existing_c)
                    .first()
                )
                if auto_mount:
                    if install is None:
                        install = UserCartridgeInstall.objects.create(
                            user=user,
                            cartridge=existing_c,
                            installed_release=dup_rel,
                            is_mounted=True,
                        )
                        Cartridge.objects.filter(pk=existing_c.pk).update(install_count=F("install_count") + 1)
                        existing_c.refresh_from_db(fields=["install_count"])
                    elif not install.is_mounted:
                        install.is_mounted = True
                        install.save(update_fields=["is_mounted", "updated_at"])

            return {
                "success": True,
                "mode": "mount_cartridge",
                "action": "already_exists",
                "idempotent": True,
                "cartridge": serialize_cartridge(existing_c, user=user),
                "release": serialize_release(dup_rel),
                "install": serialize_install(install, user=user) if install else None,
                "stats": dup_rel.stats_json or manifest["stats"],
            }

    # 媒体入仓（事务外流式落盘，避免长时间持有 SQLite 写锁）
    blobs_map = _ingest_archive_media(archive_path, parsed["media_by_sha"])

    with transaction.atomic():
        cartridge = (
            Cartridge.objects.select_for_update()
            .filter(owner=user, origin_type="IMPORTED", origin_uid=cartridge_uid)
            .first()
        )
        is_upgrade = cartridge is not None

        if cartridge is None:
            cartridge = Cartridge.objects.create(
                owner=user,
                origin_type="IMPORTED",
                origin_uid=cartridge_uid,
                origin_author_label=author_label,
                visibility="PRIVATE",
                allow_fork=bool(manifest["allow_fork"]),
                title=manifest["title"][:120],
                summary=manifest.get("summary") or "",
                subject_tag=(manifest.get("subject_tag") or "")[:50],
                subject_name=(manifest.get("subject_name") or "")[:80],
                cover_icon=(manifest.get("cover_icon") or "🎴")[:32],
                cover_color=(manifest.get("cover_color") or "#2563eb")[:30],
            )
        else:
            # 并发防重二次确认
            dup_rel = CartridgeRelease.objects.filter(cartridge=cartridge).filter(
                Q(version=version) | Q(origin_release_uid=release_uid)
            ).first()
            if dup_rel is not None:
                install = (
                    UserCartridgeInstall.objects.filter(user=user, cartridge=cartridge)
                    .select_related("cartridge", "cartridge__owner", "cartridge__latest_release", "installed_release")
                    .first()
                )
                if auto_mount:
                    if install is None:
                        install = UserCartridgeInstall.objects.create(
                            user=user,
                            cartridge=cartridge,
                            installed_release=dup_rel,
                            is_mounted=True,
                        )
                        Cartridge.objects.filter(pk=cartridge.pk).update(install_count=F("install_count") + 1)
                        cartridge.refresh_from_db(fields=["install_count"])
                    elif not install.is_mounted:
                        install.is_mounted = True
                        install.save(update_fields=["is_mounted", "updated_at"])
                return {
                    "success": True,
                    "mode": "mount_cartridge",
                    "action": "already_exists",
                    "idempotent": True,
                    "cartridge": serialize_cartridge(cartridge, user=user),
                    "release": serialize_release(dup_rel),
                    "install": serialize_install(install, user=user) if install else None,
                    "stats": dup_rel.stats_json or manifest["stats"],
                }

            # 升级时同步展示元数据，强制保留 PRIVATE + IMPORTED
            cartridge.title = manifest["title"][:120]
            cartridge.summary = manifest.get("summary") or ""
            cartridge.subject_tag = (manifest.get("subject_tag") or "")[:50]
            cartridge.subject_name = (manifest.get("subject_name") or "")[:80]
            cartridge.cover_icon = (manifest.get("cover_icon") or "🎴")[:32]
            cartridge.cover_color = (manifest.get("cover_color") or "#2563eb")[:30]
            cartridge.allow_fork = bool(manifest["allow_fork"])
            cartridge.origin_author_label = author_label
            cartridge.visibility = "PRIVATE"
            cartridge.origin_type = "IMPORTED"
            cartridge.save(update_fields=[
                "title", "summary", "subject_tag", "subject_name",
                "cover_icon", "cover_color", "allow_fork",
                "origin_author_label", "visibility", "origin_type", "updated_at",
            ])

        release = CartridgeRelease.objects.create(
            cartridge=cartridge,
            origin_release_uid=release_uid,
            version=version,
            changelog=(manifest.get("changelog") or "").strip(),
            schema_version=ARCHIVE_SCHEMA_VERSION,
            manifest_json=manifest,
            stats_json=manifest["stats"],
            checksum_sha256=manifest["archive_checksum_sha256"],
        )

        # 1. 章节快照（父 -> 子）
        rel_ch_by_uid: dict[str, CartridgeReleaseChapter] = {}
        for ch in _sort_chapter_dicts_parent_first(datasets["chapters"]):
            p_uid = ch.get("parent_uid")
            parent_rel = rel_ch_by_uid.get(p_uid) if p_uid else None
            rel_ch = CartridgeReleaseChapter.objects.create(
                release=release,
                source_uid=ch["uid"],
                parent=parent_rel,
                name=str(ch.get("name") or "")[:100],
                order=int(ch.get("order") or 0),
            )
            rel_ch_by_uid[ch["uid"]] = rel_ch

        # 2. 考点快照
        rel_kp_by_uid: dict[str, CartridgeReleaseKnowledgePoint] = {}
        for kp in datasets["knowledge_points"]:
            rel_ch = rel_ch_by_uid.get(kp.get("chapter_uid"))
            if rel_ch is None:
                continue
            rel_kp = CartridgeReleaseKnowledgePoint.objects.create(
                release=release,
                source_uid=kp["uid"],
                chapter=rel_ch,
                name=str(kp.get("name") or "")[:120],
                importance=int(kp.get("importance") or 3),
                frequency=int(kp.get("frequency") or 0),
                examiner_style=str(kp.get("examiner_style") or ""),
                core_formulas=str(kp.get("core_formulas") or ""),
                summary_notes=str(kp.get("summary_notes") or ""),
            )
            rel_kp_by_uid[kp["uid"]] = rel_kp

        # 3. 试卷快照
        rel_paper_by_uid: dict[str, CartridgeReleasePaper] = {}
        for p in datasets["papers"]:
            rel_p = CartridgeReleasePaper.objects.create(
                release=release,
                source_uid=p["uid"],
                category_uid=p["category_uid"],
                category_name=str(p.get("category_name") or "")[:100],
                sequence=str(p.get("sequence") or "")[:20],
                order=int(p.get("order") or 0),
            )
            rel_paper_by_uid[p["uid"]] = rel_p

        # 4. 题目快照
        rel_q_by_uid: dict[str, CartridgeReleaseQuestion] = {}
        for q in datasets["questions"]:
            raw_sha = (q.get("raw_image_sha256") or "").lower()
            img_sha = (q.get("image_sha256") or "").lower()
            ans_sha = (q.get("answer_image_sha256") or "").lower()

            score_val = q.get("score")
            try:
                score_dec = Decimal(str(score_val)) if score_val is not None else Decimal("10.0")
            except Exception:
                score_dec = Decimal("10.0")

            rel_q = CartridgeReleaseQuestion.objects.create(
                release=release,
                source_uid=q["uid"],
                paper=rel_paper_by_uid.get(q.get("paper_uid")) if q.get("paper_uid") else None,
                chapter=rel_ch_by_uid.get(q.get("chapter_uid")) if q.get("chapter_uid") else None,
                year=q.get("year"),
                source=str(q.get("source") or "")[:100],
                question_type=str(q.get("question_type") or "")[:30],
                question_type_display=str(q.get("question_type_display") or "")[:50],
                question_number=str(q.get("question_number") or "")[:30],
                page=q.get("page"),
                score=score_dec,
                difficulty=int(q.get("difficulty") or 3),
                truncation_type=str(q.get("truncation_type") or "NONE")[:10],
                content=str(q.get("content") or ""),
                options=copy.deepcopy(q.get("options")) if isinstance(q.get("options"), dict) else {},
                sub_questions=copy.deepcopy(q.get("sub_questions")) if isinstance(q.get("sub_questions"), list) else [],
                answer=str(q.get("answer") or ""),
                analysis=str(q.get("analysis") or ""),
                trap_analysis=str(q.get("trap_analysis") or ""),
                raw_image_blob=blobs_map.get(raw_sha) if raw_sha else None,
                image_blob=blobs_map.get(img_sha) if img_sha else None,
                answer_image_blob=blobs_map.get(ans_sha) if ans_sha else None,
            )
            linked_kps = [
                rel_kp_by_uid[k_uid]
                for k_uid in (q.get("knowledge_point_uids") or [])
                if k_uid in rel_kp_by_uid
            ]
            if linked_kps:
                rel_q.knowledge_points.set(linked_kps)
            rel_q_by_uid[q["uid"]] = rel_q

        # 5. 笔记快照（重建同包题目关联）
        for n in datasets["notes"]:
            img_sha = (n.get("image_sha256") or "").lower()
            rel_note = CartridgeReleaseNote.objects.create(
                release=release,
                source_uid=n["uid"],
                chapter=rel_ch_by_uid.get(n.get("chapter_uid")) if n.get("chapter_uid") else None,
                title=str(n.get("title") or "")[:150],
                note_type=str(n.get("note_type") or "ARTICLE")[:20],
                spark_type=str(n.get("spark_type") or "INTUITION")[:20],
                content=str(n.get("content") or ""),
                image_blob=blobs_map.get(img_sha) if img_sha else None,
            )
            linked_kps = [
                rel_kp_by_uid[k_uid]
                for k_uid in (n.get("knowledge_point_uids") or [])
                if k_uid in rel_kp_by_uid
            ]
            if linked_kps:
                rel_note.knowledge_points.set(linked_kps)

            linked_qs = [
                rel_q_by_uid[q_uid]
                for q_uid in (n.get("related_question_uids") or [])
                if q_uid in rel_q_by_uid
            ]
            if linked_qs:
                rel_note.related_questions.set(linked_qs)

        # 6. 思维导图快照（二次严格脱敏）
        for m in datasets["mindmaps"]:
            sanitized = _sanitize_archive_mindmap(m.get("structure_data") or {})
            CartridgeReleaseMindMap.objects.create(
                release=release,
                source_uid=m["uid"],
                title=str(m.get("title") or "")[:120],
                description=str(m.get("description") or ""),
                structure_data=sanitized,
            )

        cartridge.latest_release = release
        cartridge.save(update_fields=["latest_release", "updated_at"])

        install = (
            UserCartridgeInstall.objects.select_related(
                "cartridge", "cartridge__owner", "cartridge__latest_release", "installed_release"
            )
            .filter(user=user, cartridge=cartridge)
            .first()
        )
        if install is None:
            if auto_mount:
                install = UserCartridgeInstall.objects.create(
                    user=user,
                    cartridge=cartridge,
                    installed_release=release,
                    is_mounted=True,
                )
                Cartridge.objects.filter(pk=cartridge.pk).update(install_count=F("install_count") + 1)
                cartridge.refresh_from_db(fields=["install_count"])
        else:
            update_fields = ["installed_release", "updated_at"]
            install.installed_release = release
            if auto_mount and not install.is_mounted:
                install.is_mounted = True
                update_fields.append("is_mounted")
            install.save(update_fields=update_fields)

    action = "upgraded" if is_upgrade else "installed"
    return {
        "success": True,
        "mode": "mount_cartridge",
        "action": action,
        "idempotent": False,
        "cartridge": serialize_cartridge(cartridge, user=user),
        "release": serialize_release(release),
        "install": serialize_install(install, user=user) if install else None,
        "stats": release.stats_json or manifest["stats"],
    }


def _commit_import_personal(
    user,
    archive_path: Path,
    parsed: dict[str, Any],
) -> dict[str, Any]:
    """模式 B：将归档包直接解包克隆至当前用户个人库（强校验 allow_fork）"""
    manifest = parsed["manifest"]
    datasets = parsed["datasets"]

    if not manifest["allow_fork"]:
        raise PermissionError("作者已关闭该卡带的复刻权限，仅支持作为只读卡带挂载导入")

    # 媒体入仓（事务外落盘）
    blobs_map = _ingest_archive_media(archive_path, parsed["media_by_sha"])

    created = {
        "chapters": 0,
        "knowledge_points": 0,
        "papers": 0,
        "questions": 0,
        "notes": 0,
        "mindmaps": 0,
    }
    skipped_duplicates = {
        "papers": 0,
        "questions": 0,
        "notes": 0,
        "mindmaps": 0,
    }

    with transaction.atomic():
        subject = ensure_user_subject(
            user,
            manifest.get("subject_tag") or "",
            manifest.get("subject_name") or manifest.get("title") or "导入学科",
        )

        # 构建兼容 fork_service 的章节 / 考点轻量适配对象（不写临时快照表）
        ordered_ch_dicts = _sort_chapter_dicts_parent_first(datasets["chapters"])
        ch_ns_by_uid: dict[str, SimpleNamespace] = {}
        for idx, ch in enumerate(ordered_ch_dicts, start=1):
            p_uid = ch.get("parent_uid")
            parent_ns = ch_ns_by_uid.get(p_uid) if p_uid else None
            ch_ns_by_uid[ch["uid"]] = SimpleNamespace(
                id=idx,
                source_uid=ch["uid"],
                parent_id=parent_ns.id if parent_ns else None,
                parent=parent_ns,
                name=str(ch.get("name") or "")[:100],
                order=int(ch.get("order") or 0),
            )

        kp_ns_by_uid: dict[str, SimpleNamespace] = {}
        for kp in datasets["knowledge_points"]:
            ch_ns = ch_ns_by_uid.get(kp.get("chapter_uid"))
            if ch_ns is None:
                continue
            kp_ns_by_uid[kp["uid"]] = SimpleNamespace(
                source_uid=kp["uid"],
                chapter=ch_ns,
                name=str(kp.get("name") or "")[:120],
                importance=int(kp.get("importance") or 3),
                examiner_style=str(kp.get("examiner_style") or ""),
                core_formulas=str(kp.get("core_formulas") or ""),
                summary_notes=str(kp.get("summary_notes") or ""),
            )

        before_ch_count = Chapter.objects.filter(subject=subject).count()
        before_kp_count = KnowledgePoint.objects.filter(chapter__subject=subject).count()
        chapter_cache: dict[int, Chapter] = {}

        # 先行确保全部章节与考点存在
        if ch_ns_by_uid or kp_ns_by_uid:
            for ch_ns in ch_ns_by_uid.values():
                ensure_user_chapter_and_kps(
                    user, subject, ch_ns, [], chapter_cache=chapter_cache
                )
            ensure_user_chapter_and_kps(
                user, subject, None, list(kp_ns_by_uid.values()), chapter_cache=chapter_cache
            )

        created["chapters"] = max(0, Chapter.objects.filter(subject=subject).count() - before_ch_count)
        created["knowledge_points"] = max(0, KnowledgePoint.objects.filter(chapter__subject=subject).count() - before_kp_count)

        # 1. 试卷（按 uid / forked_from_uid 幂等）
        paper_by_uid: dict[str, ExamPaper] = {}
        for p in datasets["papers"]:
            p_uid = p["uid"]
            existing_p = (
                ExamPaper.objects.filter(owner=user, category__subject=subject)
                .filter(Q(uid=p_uid) | Q(forked_from_uid=p_uid))
                .first()
            )
            if existing_p is not None:
                paper_by_uid[p_uid] = existing_p
                skipped_duplicates["papers"] += 1
                continue

            cat_name = str(p.get("category_name") or "导入试卷")[:100]
            category, _ = ExamPaperCategory.objects.get_or_create(
                subject=subject,
                name=cat_name,
                defaults={"owner": user},
            )
            if category.owner_id is None:
                category.owner = user
                category.save(update_fields=["owner"])

            seq = build_unique_paper_sequence(category, str(p.get("sequence") or "试卷"))
            new_paper = ExamPaper.objects.create(
                owner=user,
                category=category,
                sequence=seq,
                forked_from_uid=p_uid,
            )
            paper_by_uid[p_uid] = new_paper
            created["papers"] += 1

        # 2. 题目（全部落盘后再建立笔记↔题目关联）
        personal_q_by_uid: dict[str, ExamQuestion] = {}
        for q in datasets["questions"]:
            q_uid = q["uid"]
            existing_q = (
                ExamQuestion.objects.filter(owner=user)
                .filter(Q(uid=q_uid) | Q(forked_from_uid=q_uid))
                .first()
            )
            if existing_q is not None:
                personal_q_by_uid[q_uid] = existing_q
                skipped_duplicates["questions"] += 1
                continue

            ch_ns = ch_ns_by_uid.get(q.get("chapter_uid"))
            kp_ns_list = [
                kp_ns_by_uid[k_uid]
                for k_uid in (q.get("knowledge_point_uids") or [])
                if k_uid in kp_ns_by_uid
            ]
            user_ch, user_kps = ensure_user_chapter_and_kps(
                user, subject, ch_ns, kp_ns_list, chapter_cache=chapter_cache
            )

            score_val = q.get("score")
            try:
                score_dec = Decimal(str(score_val)) if score_val is not None else Decimal("10.0")
            except Exception:
                score_dec = Decimal("10.0")

            new_q = ExamQuestion(
                owner=user,
                created_by=user,
                subject=subject,
                paper=paper_by_uid.get(q.get("paper_uid")) if q.get("paper_uid") else None,
                year=q.get("year"),
                source=str(q.get("source") or "")[:100],
                question_type=str(q.get("question_type") or "")[:30],
                question_number=str(q.get("question_number") or "")[:30],
                page=q.get("page"),
                chapter=user_ch,
                chapter_name=user_ch.name if user_ch else "",
                score=score_dec,
                difficulty=int(q.get("difficulty") or 3),
                truncation_type=str(q.get("truncation_type") or "NONE")[:10],
                content=str(q.get("content") or ""),
                options=copy.deepcopy(q.get("options")) if isinstance(q.get("options"), dict) else {},
                sub_questions=copy.deepcopy(q.get("sub_questions")) if isinstance(q.get("sub_questions"), list) else [],
                answer=str(q.get("answer") or ""),
                analysis=str(q.get("analysis") or ""),
                trap_analysis=str(q.get("trap_analysis") or ""),
                forked_from_uid=q_uid,
                is_active=True,
            )
            raw_sha = (q.get("raw_image_sha256") or "").lower()
            img_sha = (q.get("image_sha256") or "").lower()
            ans_sha = (q.get("answer_image_sha256") or "").lower()
            if raw_sha:
                copy_blob_to_field(blobs_map.get(raw_sha), new_q.raw_image)
            if img_sha:
                copy_blob_to_field(blobs_map.get(img_sha), new_q.image)
            if ans_sha:
                copy_blob_to_field(blobs_map.get(ans_sha), new_q.answer_image)
            new_q.save()
            if user_kps:
                new_q.knowledge_points.set(user_kps)

            personal_q_by_uid[q_uid] = new_q
            created["questions"] += 1

        # 3. 笔记（全部题目落盘后重建笔记 ↔ 题目关联）
        for n in datasets["notes"]:
            n_uid = n["uid"]
            existing_n = (
                SubjectSpark.objects.filter(user=user)
                .filter(Q(uid=n_uid) | Q(forked_from_uid=n_uid))
                .first()
            )
            if existing_n is not None:
                skipped_duplicates["notes"] += 1
                continue

            ch_ns = ch_ns_by_uid.get(n.get("chapter_uid"))
            kp_ns_list = [
                kp_ns_by_uid[k_uid]
                for k_uid in (n.get("knowledge_point_uids") or [])
                if k_uid in kp_ns_by_uid
            ]
            user_ch, user_kps = ensure_user_chapter_and_kps(
                user, subject, ch_ns, kp_ns_list, chapter_cache=chapter_cache
            )

            new_note = SubjectSpark(
                user=user,
                subject=subject,
                chapter=user_ch,
                title=str(n.get("title") or "")[:150],
                note_type=str(n.get("note_type") or "ARTICLE")[:20],
                spark_type=str(n.get("spark_type") or "INTUITION")[:20],
                content=str(n.get("content") or ""),
                forked_from_uid=n_uid,
            )
            img_sha = (n.get("image_sha256") or "").lower()
            if img_sha:
                copy_blob_to_field(blobs_map.get(img_sha), new_note.image)
            new_note.save()
            if user_kps:
                new_note.knowledge_points.set(user_kps)

            linked_qs = [
                personal_q_by_uid[q_uid]
                for q_uid in (n.get("related_question_uids") or [])
                if q_uid in personal_q_by_uid
            ]
            if linked_qs:
                new_note.related_questions.set(linked_qs)

            created["notes"] += 1

        # 4. 思维导图（脱敏 + 重映射个人考点 db_id）
        uid_to_kp_id: dict[str, int] = {}
        for kp in KnowledgePoint.objects.filter(chapter__subject=subject):
            uid_to_kp_id[str(kp.uid)] = kp.id
            if kp.forked_from_uid:
                uid_to_kp_id[str(kp.forked_from_uid)] = kp.id

        for m in datasets["mindmaps"]:
            m_uid = m["uid"]
            existing_m = (
                MindMap.objects.filter(user=user)
                .filter(Q(uid=m_uid) | Q(forked_from_uid=m_uid))
                .first()
            )
            if existing_m is not None:
                skipped_duplicates["mindmaps"] += 1
                continue

            structure_copy = _sanitize_archive_mindmap(m.get("structure_data") or {})
            if uid_to_kp_id:
                remap_mindmap_kp_ids(structure_copy, uid_to_kp_id)

            MindMap.objects.create(
                user=user,
                subject=subject,
                title=str(m.get("title") or "")[:120],
                description=str(m.get("description") or ""),
                is_default=False,
                structure_data=structure_copy,
                forked_from_uid=m_uid,
            )
            created["mindmaps"] += 1

    return {
        "success": True,
        "mode": "import_personal",
        "subject_id": subject.id,
        "subject_name": subject.name,
        "created": created,
        "skipped_duplicates": skipped_duplicates,
    }


def commit_spritedeck_import(
    user,
    archive_path: Path,
    *,
    mode: str = "mount_cartridge",
    auto_mount: bool = True,
) -> dict[str, Any]:
    """校验并提交导入 .spritedeck 离线包（支持 mount_cartridge / import_personal 双模式）"""
    if mode not in ("mount_cartridge", "import_personal"):
        raise ArchiveValidationError(f"不支持的导入模式: {mode}")

    parsed = _validate_and_load_archive(archive_path, verify_media_pil=True)
    if mode == "mount_cartridge":
        return _commit_mount_cartridge(user, Path(archive_path), parsed, auto_mount=auto_mount)
    return _commit_import_personal(user, Path(archive_path), parsed)
