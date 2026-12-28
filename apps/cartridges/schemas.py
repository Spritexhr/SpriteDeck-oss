# -*- coding: utf-8 -*-
"""
卡带系统 (Cartridges) Pydantic v2 请求校验 Schema 与响应序列化器
"""
from datetime import datetime, timedelta
from typing import Any, Literal, Optional

from django.utils import timezone
from pydantic import BaseModel, Field, field_validator

from apps.cartridges.models import (
    Cartridge,
    CartridgeRecipeItem,
    CartridgeRelease,
    CartridgeShareCode,
    UserCartridgeInstall,
)
from apps.cartridges.services.scope_service import normalize_subject_tag
from apps.common.schemas import (
    OptionalBool,
    OptionalInt,
    OptionalStrippedStr,
    StrictInt,
    StrippedStr,
)
from apps.curriculum.models import MindMap
from apps.questions.models import ExamPaper, ExamPaperCategory
from apps.sparks.models import SubjectSpark

RecipeItemType = Literal["PAPER_CATEGORY", "PAPER", "NOTE", "MINDMAP"]
VisibilityType = Literal["PRIVATE", "UNLISTED", "PUBLIC"]
ForkItemType = Literal["note", "mindmap", "paper"]


# ==============================================================================
# Pydantic 请求体校验模型
# ==============================================================================

class RecipeItemInput(BaseModel):
    """卡带配方单条输入项"""
    item_type: RecipeItemType
    object_id: StrictInt = Field(ge=1)
    sort_order: StrictInt = Field(default=0, ge=0)


class CartridgeCreateSchema(BaseModel):
    """创建卡带请求体"""
    title: StrippedStr = Field(min_length=1, max_length=120)
    summary: StrippedStr = ""
    subject_tag: StrippedStr = ""
    subject_name: StrippedStr = ""
    cover_icon: StrippedStr = "🎴"
    cover_color: StrippedStr = "#2563eb"
    visibility: VisibilityType = "PRIVATE"
    allow_fork: bool = True
    recipe_items: list[RecipeItemInput] = Field(default_factory=list)
    publish_immediately: bool = False
    version: OptionalStrippedStr = None
    changelog: StrippedStr = ""

    @field_validator("subject_tag")
    @classmethod
    def _clean_tag(cls, v: str) -> str:
        return normalize_subject_tag(v)[:50]

    @field_validator("cover_icon")
    @classmethod
    def _clean_icon(cls, v: str) -> str:
        return (v or "🎴")[:32]

    @field_validator("cover_color")
    @classmethod
    def _clean_color(cls, v: str) -> str:
        return (v or "#2563eb")[:30]


class CartridgeUpdateSchema(BaseModel):
    """编辑卡带元数据与配方请求体"""
    title: OptionalStrippedStr = None
    summary: Optional[str] = None
    subject_tag: OptionalStrippedStr = None
    subject_name: Optional[str] = None
    cover_icon: OptionalStrippedStr = None
    cover_color: OptionalStrippedStr = None
    visibility: Optional[VisibilityType] = None
    allow_fork: OptionalBool = None
    recipe_items: Optional[list[RecipeItemInput]] = None

    @field_validator("title")
    @classmethod
    def _validate_title(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and len(v) > 120:
            raise ValueError("卡带标题长度不能超过 120 个字符")
        return v

    @field_validator("subject_tag")
    @classmethod
    def _clean_tag(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return normalize_subject_tag(v)[:50]


class CartridgePublishSchema(BaseModel):
    """发布新版本快照请求体"""
    version: OptionalStrippedStr = None
    changelog: StrippedStr = ""


class ShareCodeCreateSchema(BaseModel):
    """生成分享口令请求体"""
    label: StrippedStr = Field(default="", max_length=80)
    max_uses: OptionalInt = Field(default=None, ge=1)
    expires_days: OptionalInt = Field(default=None, ge=1, le=3650)
    expires_at: OptionalStrippedStr = None

    def resolve_expires_at(self) -> Optional[datetime]:
        """将 expires_at ISO 字符串或 expires_days 转为带时区的 datetime"""
        if self.expires_at:
            raw = self.expires_at.replace("Z", "+00:00")
            try:
                dt = datetime.fromisoformat(raw)
            except ValueError:
                raise ValueError("过期时间格式无效，请使用 ISO 8601 格式")
            if timezone.is_naive(dt):
                dt = timezone.make_aware(dt, timezone.get_current_timezone())
            return dt
        if self.expires_days is not None:
            return timezone.now() + timedelta(days=self.expires_days)
        return None


class RedeemCodeSchema(BaseModel):
    """兑换或预览分享口令请求体"""
    code: StrippedStr = Field(min_length=1, max_length=32)
    preview_only: bool = False


class SlotToggleSchema(BaseModel):
    """卡带热插拔开关请求体"""
    is_mounted: bool


class ForkRequestSchema(BaseModel):
    """按需复刻卡带内容到个人库请求体"""
    item_type: ForkItemType
    item_id: StrictInt = Field(ge=1)


class ArchiveUploadInitSchema(BaseModel):
    """离线包分片上传初始化请求体"""
    filename: StrippedStr = Field(min_length=1)
    total_size: StrictInt = Field(ge=1)
    total_chunks: StrictInt = Field(ge=1, le=200)
    sha256: OptionalStrippedStr = None


class ArchiveCommitSchema(BaseModel):
    """离线包分片合并与导入提交请求体"""
    staging_token: StrippedStr = Field(min_length=1)
    mode: Literal["mount_cartridge", "import_personal"] = "mount_cartridge"
    auto_mount: bool = True


# ==============================================================================
# 权限辅助与响应序列化工具
# ==============================================================================

def compute_can_export(user, cartridge: Cartridge, *, is_installed: Optional[bool] = None) -> bool:
    """
    判定当前用户是否允许将卡带导出为 .spritedeck 离线包（与 archive_service.can_export_cartridge 对齐）：
    - 必须存在已发布快照 (latest_release_id)
    - 未认证用户为 False
    - 超级管理员为 True
    - 原创作者本人 (origin_type == "AUTHORED" 且 owner_id == user.id) 为 True
    - 其余情况：需 allow_fork=True，且具备访问权（owner 本人、未归档 PUBLIC、或非 PRIVATE 下已安装）
    """
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if not cartridge.latest_release_id:
        return False
    if getattr(user, "is_superuser", False):
        return True
    if cartridge.origin_type == "AUTHORED" and cartridge.owner_id == user.id:
        return True
    if not cartridge.allow_fork:
        return False
    if cartridge.owner_id == user.id:
        return True
    if cartridge.visibility == "PRIVATE":
        return False
    if cartridge.visibility == "PUBLIC" and not cartridge.is_archived:
        return True
    if is_installed is None:
        is_installed = UserCartridgeInstall.objects.filter(
            user=user, cartridge=cartridge
        ).exists()
    return bool(is_installed)

def serialize_share_code(code_obj: CartridgeShareCode) -> dict[str, Any]:
    """序列化分享口令对象"""
    now = timezone.now()
    is_expired = bool(code_obj.expires_at and code_obj.expires_at <= now)
    is_exhausted = bool(code_obj.max_uses is not None and code_obj.used_count >= code_obj.max_uses)
    is_active = (not code_obj.is_revoked) and (not is_expired) and (not is_exhausted)
    return {
        "id": code_obj.id,
        "cartridge_id": code_obj.cartridge_id,
        "code": code_obj.code,
        "label": code_obj.label,
        "max_uses": code_obj.max_uses,
        "used_count": code_obj.used_count,
        "expires_at": code_obj.expires_at.isoformat() if code_obj.expires_at else None,
        "is_revoked": code_obj.is_revoked,
        "is_expired": is_expired,
        "is_exhausted": is_exhausted,
        "is_active": is_active,
        "created_at": code_obj.created_at.isoformat() if code_obj.created_at else None,
    }


def serialize_release(release: Optional[CartridgeRelease], *, include_manifest: bool = False) -> Optional[dict[str, Any]]:
    """序列化卡带版本快照摘要"""
    if release is None:
        return None
    data: dict[str, Any] = {
        "id": release.id,
        "uid": str(release.uid),
        "version": release.version,
        "changelog": release.changelog,
        "schema_version": release.schema_version,
        "stats": release.stats_json or {},
        "checksum_sha256": release.checksum_sha256,
        "created_at": release.created_at.isoformat() if release.created_at else None,
    }
    if include_manifest:
        data["manifest"] = release.manifest_json or {}
    return data


def _resolve_recipe_items_payload(cartridge: Cartridge) -> list[dict[str, Any]]:
    """展开并丰富作者卡带配方项的展示名称与存在状态"""
    items = list(cartridge.recipe_items.order_by("sort_order", "id"))
    if not items:
        return []

    owner = cartridge.owner
    cat_ids = [i.object_id for i in items if i.item_type == "PAPER_CATEGORY"]
    paper_ids = [i.object_id for i in items if i.item_type == "PAPER"]
    note_ids = [i.object_id for i in items if i.item_type == "NOTE"]
    mm_ids = [i.object_id for i in items if i.item_type == "MINDMAP"]

    cat_map = {
        c.id: c.name
        for c in ExamPaperCategory.objects.filter(id__in=cat_ids, owner=owner)
    } if cat_ids else {}
    paper_map = {
        p.id: f"{p.category.name} / {p.sequence}"
        for p in ExamPaper.objects.filter(id__in=paper_ids, owner=owner).select_related("category")
    } if paper_ids else {}
    note_map = {
        n.id: n.title
        for n in SubjectSpark.objects.filter(id__in=note_ids, user=owner)
    } if note_ids else {}
    mm_map = {
        m.id: m.title
        for m in MindMap.objects.filter(id__in=mm_ids, user=owner)
    } if mm_ids else {}

    result = []
    for it in items:
        label = ""
        exists = False
        if it.item_type == "PAPER_CATEGORY":
            label = cat_map.get(it.object_id, "")
            exists = it.object_id in cat_map
        elif it.item_type == "PAPER":
            label = paper_map.get(it.object_id, "")
            exists = it.object_id in paper_map
        elif it.item_type == "NOTE":
            label = note_map.get(it.object_id, "")
            exists = it.object_id in note_map
        elif it.item_type == "MINDMAP":
            label = mm_map.get(it.object_id, "")
            exists = it.object_id in mm_map

        result.append({
            "id": it.id,
            "item_type": it.item_type,
            "object_id": it.object_id,
            "sort_order": it.sort_order,
            "label": label or f"{it.item_type}#{it.object_id}",
            "exists": exists,
        })
    return result


def serialize_cartridge(
    cartridge: Cartridge,
    *,
    user=None,
    include_recipe: bool = False,
    include_share_codes: bool = False,
    include_releases: bool = False,
    installed_map: Optional[dict[int, UserCartridgeInstall]] = None,
) -> dict[str, Any]:
    """序列化卡带主体信息"""
    latest = cartridge.latest_release
    is_owner = bool(user is not None and getattr(user, "is_authenticated", False) and cartridge.owner_id == user.id)

    install_obj = None
    if installed_map is not None:
        install_obj = installed_map.get(cartridge.id)
    elif user is not None and getattr(user, "is_authenticated", False):
        install_obj = (
            UserCartridgeInstall.objects.select_related("installed_release")
            .filter(user=user, cartridge=cartridge)
            .first()
        )

    needs_publish = bool(
        latest is None
        or (cartridge.updated_at and latest.created_at and cartridge.updated_at > latest.created_at)
    )

    payload: dict[str, Any] = {
        "id": cartridge.id,
        "uid": str(cartridge.uid),
        "title": cartridge.title,
        "summary": cartridge.summary,
        "subject_tag": cartridge.subject_tag,
        "subject_name": cartridge.subject_name,
        "cover_icon": cartridge.cover_icon,
        "cover_color": cartridge.cover_color,
        "visibility": cartridge.visibility,
        "allow_fork": cartridge.allow_fork,
        "origin_type": cartridge.origin_type,
        "origin_uid": str(cartridge.origin_uid) if cartridge.origin_uid else None,
        "origin_author_label": cartridge.origin_author_label or "",
        "can_export": compute_can_export(user, cartridge, is_installed=(install_obj is not None)),
        "author_id": cartridge.owner_id,
        "author_username": cartridge.owner.username if cartridge.owner_id else "",
        "is_owner": is_owner,
        "install_count": cartridge.install_count,
        "is_archived": cartridge.is_archived,
        "latest_release": serialize_release(latest),
        "latest_version": latest.version if latest else None,
        "stats": (latest.stats_json or {}) if latest else {},
        "is_installed": install_obj is not None,
        "is_mounted": bool(install_obj.is_mounted) if install_obj else False,
        "installed_slot_id": install_obj.id if install_obj else None,
        "installed_version": install_obj.installed_release.version if (install_obj and install_obj.installed_release_id) else None,
        "needs_publish": needs_publish if is_owner else False,
        "created_at": cartridge.created_at.isoformat() if cartridge.created_at else None,
        "updated_at": cartridge.updated_at.isoformat() if cartridge.updated_at else None,
    }

    if include_recipe:
        payload["recipe_items"] = _resolve_recipe_items_payload(cartridge)

    if include_share_codes:
        codes = cartridge.share_codes.order_by("-created_at", "-id")
        payload["share_codes"] = [serialize_share_code(c) for c in codes]

    if include_releases:
        releases = cartridge.releases.order_by("-created_at", "-id")
        payload["releases"] = [serialize_release(r) for r in releases]

    return payload


def serialize_install(install: UserCartridgeInstall, *, user=None) -> dict[str, Any]:
    """序列化用户热插拔卡带槽位（含可升级检测）"""
    cartridge = install.cartridge
    installed_rel = install.installed_release
    latest_rel = cartridge.latest_release
    target_user = user if user is not None else getattr(install, "user", None)
    has_update = bool(
        latest_rel is not None
        and installed_rel is not None
        and latest_rel.id != installed_rel.id
    )
    return {
        "slot_id": install.id,
        "cartridge_id": cartridge.id,
        "cartridge_uid": str(cartridge.uid),
        "title": cartridge.title,
        "summary": cartridge.summary,
        "subject_tag": cartridge.subject_tag,
        "subject_name": cartridge.subject_name,
        "cover_icon": cartridge.cover_icon,
        "cover_color": cartridge.cover_color,
        "visibility": cartridge.visibility,
        "allow_fork": cartridge.allow_fork,
        "origin_type": cartridge.origin_type,
        "origin_uid": str(cartridge.origin_uid) if cartridge.origin_uid else None,
        "origin_author_label": cartridge.origin_author_label or "",
        "can_export": compute_can_export(target_user, cartridge, is_installed=True),
        "is_archived": cartridge.is_archived,
        "author_username": cartridge.owner.username if cartridge.owner_id else "",
        "is_mounted": install.is_mounted,
        "installed_release_id": installed_rel.id if installed_rel else None,
        "installed_version": installed_rel.version if installed_rel else "",
        "stats": (installed_rel.stats_json or {}) if installed_rel else {},
        "has_update": has_update,
        "latest_release_id": latest_rel.id if latest_rel else None,
        "latest_version": latest_rel.version if latest_rel else "",
        "latest_changelog": latest_rel.changelog if latest_rel else "",
        "installed_at": install.installed_at.isoformat() if install.installed_at else None,
        "updated_at": install.updated_at.isoformat() if install.updated_at else None,
    }
