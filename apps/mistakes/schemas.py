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
from apps.questions.views import _serialize_question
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


def serialize_mistake(m: MistakeRecord, *, start_of_week=None) -> dict[str, Any]:
    """序列化错题记录 (周度复盘与掌握状态)"""
    custom_img = m.custom_image.url if m.custom_image else None
    week_start = start_of_week or get_start_of_week()
    is_this_week = m.created_at >= week_start
    return {
        "id": m.id,
        "question": _serialize_question(m.question, simple=False) if m.question else None,
        "subject": {"id": m.subject.id, "name": m.subject.name} if m.subject else (
            {"id": m.question.subject.id, "name": m.question.subject.name}
            if m.question and m.question.subject
            else None
        ),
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
