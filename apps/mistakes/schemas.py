# -*- coding: utf-8 -*-
"""
错题本 API Pydantic v2 请求校验 Schema 与响应序列化器
"""
from typing import Any, Literal, Optional

from django.utils import timezone
from pydantic import BaseModel, Field, field_validator

from apps.common.schemas import (
    OptionalBool,
    OptionalInt,
    OptionalStrippedStr,
    StrictInt,
    StrippedStr,
    coerce_strict_int,
)
from apps.questions.views import _serialize_cartridge_question, _serialize_question
from .models import MistakeRecord, MistakeSource

ReasonType = Literal[
    "CONCEPT",
    "CALCULATION",
    "TRAP",
    "METHOD",
    "READING",
    "TIME",
    "OTHER",
]
VALID_REASON_TYPES = frozenset(choice[0] for choice in MistakeRecord.REASON_CHOICES)


# ==============================================================================
# 请求参数 Schema
# ==============================================================================

class MistakeListQuery(BaseModel):
    """GET /api/v1/mistakes/ 查询参数校验 Schema"""

    this_week: OptionalBool = None
    week_due: OptionalBool = None
    due_today: OptionalBool = None
    week: OptionalInt = Field(default=None, ge=0)
    starred: OptionalBool = None
    resolved: OptionalBool = None
    mastery: OptionalInt = Field(default=None, ge=0, le=3)
    reason: OptionalStrippedStr = None
    source: OptionalStrippedStr = None
    source_id: OptionalStrippedStr = None
    source_category: OptionalStrippedStr = None
    subject: OptionalStrippedStr = None
    chapter: OptionalInt = Field(default=None, ge=1)
    search: StrippedStr = ""
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=15, ge=1, le=100)

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and value not in VALID_REASON_TYPES:
            raise ValueError(f"无效的错因分类「{value}」")
        return value

    @field_validator("page", mode="before")
    @classmethod
    def validate_page(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and value.strip() == ""):
            return 1
        return coerce_strict_int(value)

    @field_validator("page_size", mode="before")
    @classmethod
    def validate_page_size(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and value.strip() == ""):
            return 15
        return coerce_strict_int(value)


class MistakePatchPayload(BaseModel):
    """PATCH/POST /api/v1/mistakes/<id>/ 局部更新请求体 Schema"""

    mastery_level: StrictInt = Field(default=0, ge=0, le=3)
    error_reason_type: ReasonType = "CONCEPT"
    my_mistake_detail: Optional[str] = None
    takeaway_notes: Optional[str] = None
    custom_answer: Optional[str] = None
    custom_content: Optional[str] = None
    is_starred: bool = False
    is_resolved: bool = False
    source_id: OptionalInt = Field(default=None, ge=0)
    source_category: StrippedStr = ""


class MistakeReviewPayload(BaseModel):
    """POST /api/v1/mistakes/<id>/review/ 复盘打卡请求体 Schema"""

    mastered: bool = True


class MistakeSourceCreatePayload(BaseModel):
    """POST /api/v1/mistakes/sources/create/ 创建自定义错题来源请求体 Schema"""

    name: StrippedStr = Field(..., max_length=100)
    code: StrippedStr = Field(default="", max_length=50)
    subject_id: OptionalInt = Field(default=None, ge=1)
    icon: StrippedStr = Field(default="📖", max_length=50)
    badge_color: StrippedStr = Field(default="#f59e0b", max_length=30)
    description: StrippedStr = ""
    order: StrictInt = Field(default=0, ge=0)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not value:
            raise ValueError("错题来源名称不能为空")
        return value

    @field_validator("icon")
    @classmethod
    def validate_icon(cls, value: str) -> str:
        return value or "📖"

    @field_validator("badge_color")
    @classmethod
    def validate_badge_color(cls, value: str) -> str:
        return value or "#f59e0b"

    @field_validator("order", mode="before")
    @classmethod
    def validate_order(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and value.strip() == ""):
            return 0
        return coerce_strict_int(value)


class MistakeSourceUpdatePayload(BaseModel):
    """PATCH/PUT /api/v1/mistakes/sources/<id>/ 更新自定义错题来源请求体 Schema"""

    name: Optional[str] = Field(default=None, max_length=100)
    icon: StrippedStr = Field(default="", max_length=50)
    badge_color: StrippedStr = Field(default="", max_length=30)
    description: StrippedStr = ""
    order: StrictInt = Field(default=0, ge=0)
    subject_id: OptionalInt = Field(default=None, ge=1)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("错题来源名称不能为空")
        return cleaned

    @field_validator("order", mode="before")
    @classmethod
    def validate_order(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and value.strip() == ""):
            return 0
        return coerce_strict_int(value)


# ==============================================================================
# 统一响应序列化器
# ==============================================================================

def get_start_of_week(now=None):
    """计算本周一零点时间戳，用于标记本周新增错题"""
    current = now or timezone.now()
    return (current - timezone.timedelta(days=current.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0
    )


def _build_question_from_snapshot(m: MistakeRecord) -> Optional[dict[str, Any]]:
    """当原题为空或来自卡带时，从保底快照或关联快照题构造与 _serialize_question 对齐的展示对象"""
    snap = m.question_snapshot if isinstance(m.question_snapshot, dict) else {}
    if snap:
        trunc = snap.get("truncation_type") or "NONE"
        ans = snap.get("answer") or ""
        analysis = snap.get("analysis") or ""
        ans_img = snap.get("answer_image") or None
        fc = snap.get("from_cartridge") or {}
        source_meta = snap.get("source_meta") or {
            "kind": "cartridge",
            "is_readonly": True,
            "cartridge_id": fc.get("cartridge_id") or snap.get("cartridge_id"),
            "cartridge_title": fc.get("cartridge_title") or snap.get("cartridge_title") or "",
            "version": fc.get("version") or snap.get("version") or "",
            "author_username": fc.get("author_username") or "",
            "cover_icon": fc.get("cover_icon") or "🎴",
            "cover_color": fc.get("cover_color") or "#2563eb",
        }
        return {
            "id": snap.get("id") or (f"crq-{m.cartridge_question_id}" if m.cartridge_question_id else f"snap-{m.id}"),
            "ref_id": snap.get("ref_id") or snap.get("id") or "",
            "uid": snap.get("uid") or "",
            "cartridge_question_id": snap.get("cartridge_question_id") or m.cartridge_question_id,
            "is_readonly": True,
            "source_meta": source_meta,
            "subject": snap.get("subject"),
            "chapter": snap.get("chapter"),
            "year": snap.get("year"),
            "paper": snap.get("paper"),
            "page": snap.get("page"),
            "question_number": snap.get("question_number"),
            "question_type": snap.get("question_type") or "CALCULATION",
            "question_type_display": snap.get("question_type_display") or snap.get("question_type") or "",
            "score": snap.get("score"),
            "difficulty": snap.get("difficulty") or 3,
            "content": snap.get("content") or "",
            "options": snap.get("options") or {},
            "sub_questions": snap.get("sub_questions") or [],
            "raw_image": snap.get("raw_image"),
            "image": snap.get("image"),
            "answer_image": ans_img,
            "knowledge_points": snap.get("knowledge_points") or [],
            "truncation_type": trunc,
            "is_truncated": trunc != "NONE",
            "is_truncated_at_bottom": trunc in ("BOTTOM", "BOTH"),
            "is_truncated_at_top": trunc in ("TOP", "BOTH"),
            "answer": ans,
            "has_answer": bool((isinstance(ans, str) and ans.strip()) or ans_img or (isinstance(analysis, str) and analysis.strip())),
            "analysis": analysis,
            "trap_analysis": snap.get("trap_analysis") or "",
            "source": snap.get("source") or "",
            "source_file": snap.get("source_file") or "",
            "full_content": snap.get("content") or "",
            "full_options": snap.get("options") or {},
        }
    if m.cartridge_question_id and getattr(m, "cartridge_question", None):
        return _serialize_cartridge_question(m.cartridge_question, simple=False)
    return None


def _extract_from_cartridge(m: MistakeRecord) -> Optional[dict[str, Any]]:
    """提取错题关联的卡带来源摘要（支持拔卡后仅凭快照读取）"""
    snap = m.question_snapshot if isinstance(m.question_snapshot, dict) else {}
    if snap:
        fc = snap.get("from_cartridge")
        if isinstance(fc, dict) and fc:
            return fc
        if snap.get("cartridge_title"):
            return {
                "cartridge_id": snap.get("cartridge_id"),
                "cartridge_title": snap.get("cartridge_title"),
                "version": snap.get("version") or "",
                "subject_tag": snap.get("subject_tag") or "",
                "author_username": snap.get("author_username") or "",
            }
    if m.cartridge_question_id and getattr(m, "cartridge_question", None):
        rel = m.cartridge_question.release
        c = rel.cartridge
        return {
            "cartridge_id": c.id,
            "cartridge_title": c.title,
            "version": rel.version,
            "subject_tag": c.subject_tag,
            "subject_name": c.subject_name,
            "author_username": c.owner.username if c.owner_id else "",
            "cover_icon": c.cover_icon,
            "cover_color": c.cover_color,
        }
    return None


def serialize_mistake(m: MistakeRecord, *, start_of_week=None) -> dict[str, Any]:
    """序列化错题记录 (周度复盘、掌握状态与拔卡保底快照兼容)"""
    custom_img = m.custom_image.url if m.custom_image else None
    week_start = start_of_week or get_start_of_week()
    is_this_week = m.created_at >= week_start

    is_snapshot_backed = bool(not m.question and (m.question_snapshot or m.cartridge_question_id))
    if m.question:
        question_data = _serialize_question(m.question, simple=False)
    elif is_snapshot_backed:
        question_data = _build_question_from_snapshot(m)
    else:
        question_data = None

    from_cartridge = _extract_from_cartridge(m)

    subject_data = None
    if m.subject:
        subject_data = {"id": m.subject.id, "name": m.subject.name}
    elif m.question and m.question.subject:
        subject_data = {"id": m.question.subject.id, "name": m.question.subject.name}
    elif question_data and isinstance(question_data.get("subject"), dict):
        subject_data = question_data["subject"]

    return {
        "id": m.id,
        "question": question_data,
        "from_cartridge": from_cartridge,
        "is_snapshot_backed": is_snapshot_backed,
        "subject": subject_data,
        "source": {
            "id": m.source.id,
            "name": m.source.name,
            "icon": m.source.icon,
            "badge_color": m.source.badge_color,
        } if m.source else None,
        "source_category": m.source.name if m.source else m.source_category,
        "custom_content": m.custom_content,
        "custom_image": custom_img,
        "custom_answer": m.custom_answer,
        "error_reason_type": m.error_reason_type,
        "error_reason_type_display": m.get_error_reason_type_display(),
        "mastery_level": m.mastery_level,
        "mastery_level_display": m.get_mastery_level_display(),
        "error_count": m.error_count,
        "review_count": m.review_count,
        "last_reviewed_at": m.last_reviewed_at.strftime("%Y-%m-%d %H:%M") if m.last_reviewed_at else None,
        "next_review_at": m.next_review_at.strftime("%Y-%m-%d %H:%M") if m.next_review_at else None,
        "week_number": m.week_number,
        "week_label": m.week_label,
        "is_this_week": is_this_week,
        "is_due_review": not m.is_resolved,
        "is_starred": m.is_starred,
        "is_resolved": m.is_resolved,
        "my_mistake_detail": m.my_mistake_detail,
        "takeaway_notes": m.takeaway_notes,
        "knowledge_points": [
            {"id": kp.id, "name": kp.name}
            for kp in m.knowledge_points.all()
        ],
        "created_at": m.created_at.strftime("%Y-%m-%d %H:%M"),
        "created_date": m.created_at.strftime("%m月%d日"),
    }


def serialize_mistake_source(
    source: MistakeSource,
    user,
    mistake_count: int,
    *,
    clean_name: Optional[str] = None,
    include_order: bool = True,
) -> dict[str, Any]:
    """序列化错题来源/错题本对象"""
    data: dict[str, Any] = {
        "id": source.id,
        "name": clean_name if clean_name is not None else source.name,
        "code": source.code,
        "icon": source.icon,
        "badge_color": source.badge_color,
        "description": source.description,
        "subject": {"id": source.subject.id, "name": source.subject.name} if source.subject else None,
        "is_custom": bool(source.user_id),
        "is_mine": bool(user and source.user_id == user.id),
        "mistake_count": mistake_count,
    }
    if include_order:
        data["order"] = source.order
    return data
