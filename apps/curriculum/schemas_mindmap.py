# -*- coding: utf-8 -*-
"""
思维导图 (MindMap) Web API Pydantic v2 请求校验 Schema
"""
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from apps.common.schemas import (
    OptionalInt,
    OptionalStrippedStr,
    StrictInt,
    StrippedStr,
)

MindMapInitMode = Literal["blank", "from_chapter"]
MindMapNodeType = Literal[
    "knowledge_point",
    "sub_chapter",
    "chapter",
    "subject",
    "custom_block",
    "custom_root",
]
MindMapLinkAction = Literal["link", "unlink"]


class MindMapCreatePayload(BaseModel):
    """POST /api/v1/mindmap/create/ 新建自定义思维导图请求体"""

    title: StrippedStr = Field(..., max_length=200)
    subject_id: OptionalInt = Field(default=None, ge=1)
    description: StrippedStr = ""
    init_mode: MindMapInitMode = "blank"
    chapter_id: OptionalInt = Field(default=None, ge=1)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        if not value:
            raise ValueError("思维导图名称不能为空")
        return value

    @field_validator("init_mode", mode="before")
    @classmethod
    def normalize_init_mode(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and value.strip() == ""):
            return "blank"
        return value


class MindMapTreeQuery(BaseModel):
    """GET /api/v1/mindmap/tree/ 获取思维导图树查询参数"""

    map_id: OptionalStrippedStr = None
    subject_id: OptionalStrippedStr = None
    subject: OptionalStrippedStr = None


class MindMapSavePayload(BaseModel):
    """POST /api/v1/mindmap/<map_id>/save/ 保存思维导图请求体"""

    title: Optional[str] = Field(default=None, max_length=200)
    description: Optional[str] = None
    structure_data: Optional[dict[str, Any]] = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("思维导图名称不能为空")
        return cleaned


class MindMapNodeMistakesQuery(BaseModel):
    """GET /api/v1/mindmap/node-mistakes/ 查询节点关联错题参数"""

    node_type: MindMapNodeType = "custom_block"
    node_id: OptionalInt = Field(default=None, ge=1)
    mistake_ids: StrippedStr = ""
    node_name: StrippedStr = "板块详情"

    @field_validator("node_type", mode="before")
    @classmethod
    def normalize_node_type(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and value.strip() == ""):
            return "custom_block"
        return value

    @field_validator("node_name")
    @classmethod
    def normalize_node_name(cls, value: str) -> str:
        return value or "板块详情"


class MindMapLinkMistakePayload(BaseModel):
    """POST /api/v1/mindmap/link-mistake/ 考点与错题关联/解绑请求体"""

    kp_id: StrictInt = Field(..., ge=1)
    mistake_id: StrictInt = Field(..., ge=1)
    action: MindMapLinkAction = "link"

    @field_validator("action", mode="before")
    @classmethod
    def normalize_action(cls, value: Any) -> Any:
        if value is None or (isinstance(value, str) and value.strip() == ""):
            return "link"
        return value


class MindMapCandidateQuery(BaseModel):
    """GET /api/v1/mindmap/candidate-mistakes/ 检索候选错题查询参数"""

    kp_id: OptionalInt = Field(default=None, ge=1)
    q: StrippedStr = ""
    subject_id: OptionalInt = Field(default=None, ge=1)
    current_mistake_ids: StrippedStr = ""
