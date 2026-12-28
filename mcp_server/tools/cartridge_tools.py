# -*- coding: utf-8 -*-
"""
MCP 卡带系统管理工具 (Cartridge Tools)

提供 3 个低 Token 卡带专用工具：
1. django_cartridge_list: 查看用户卡槽 (slots)、自己创作的卡带 (authored) 与公开卡带广场 (catalog)；
2. django_cartridge_manage: 作者创建、编辑配方、发布不可变快照、口令生成/撤销与归档；
3. django_cartridge_slot: 热插拔槽位安装、口令兑换、插卡/拔卡、升级、卸载与按需复刻 (fork)。
"""
import asyncio
import logging
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from django.db import close_old_connections, transaction
from django.db.models import Q
from mcp.server.mcpserver import MCPServer

from apps.cartridges.models import (
    Cartridge,
    CartridgeRecipeItem,
    CartridgeRelease,
    CartridgeReleaseMindMap,
    CartridgeReleaseNote,
    CartridgeReleasePaper,
    CartridgeShareCode,
    UserCartridgeInstall,
)
from apps.cartridges.schemas import compute_can_export
from apps.cartridges.services.fork_service import (
    fork_release_mindmap,
    fork_release_note,
    fork_release_paper,
)
from apps.cartridges.services.publish_service import publish_cartridge_release
from apps.cartridges.services.scope_service import normalize_subject_tag
from apps.cartridges.services.slot_service import (
    generate_share_code,
    install_cartridge,
    redeem_share_code,
    resolve_cartridge_access,
    toggle_mount,
    uninstall_cartridge,
    upgrade_install,
)
from apps.curriculum.models import MindMap
from apps.questions.models import ExamPaper, ExamPaperCategory
from apps.sparks.models import SubjectSpark
from mcp_server.auth import auth_manager
from mcp_server.protocol import TokenParam, tool_meta
from mcp_server.utils.responses import dumps, make_auth_error, make_perm_error

logger = logging.getLogger("mcp_server.cartridges")

_VALID_VISIBILITIES = {"PRIVATE", "UNLISTED", "PUBLIC"}
_VALID_RECIPE_TYPES = {"PAPER_CATEGORY", "PAPER", "NOTE", "MINDMAP"}
_VALID_FORK_TYPES = {"PAPER", "NOTE", "MINDMAP"}


def _validate_and_replace_recipe_items(
    cartridge: Cartridge,
    recipe_items: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """校验配方项归属于卡带作者并原子替换草稿配方。"""
    if not isinstance(recipe_items, list):
        raise ValueError("recipe_items 必须是列表，每项形如 {'item_type': 'PAPER', 'object_id': 12}")

    owner = cartridge.owner
    normalized: List[tuple[str, int, int]] = []
    seen: set[tuple[str, int]] = set()

    for idx, raw in enumerate(recipe_items):
        if not isinstance(raw, dict):
            raise ValueError(f"recipe_items[{idx}] 必须是对象")
        item_type = str(raw.get("item_type") or "").strip().upper()
        if item_type not in _VALID_RECIPE_TYPES:
            raise ValueError(
                f"recipe_items[{idx}] 的 item_type '{item_type}' 非法，仅支持 PAPER_CATEGORY / PAPER / NOTE / MINDMAP"
            )
        raw_oid = raw.get("object_id")
        try:
            object_id = int(raw_oid)
        except (TypeError, ValueError):
            raise ValueError(f"recipe_items[{idx}] 的 object_id 必须是整数")

        # 严格校验对象归属于卡带作者，杜绝把他人私有资产打包进自己的卡带
        if item_type == "PAPER_CATEGORY":
            exists = ExamPaperCategory.objects.filter(pk=object_id, owner=owner).exists()
        elif item_type == "PAPER":
            exists = ExamPaper.objects.filter(pk=object_id, owner=owner).exists()
        elif item_type == "NOTE":
            exists = SubjectSpark.objects.filter(pk=object_id, user=owner).exists()
        else:
            exists = MindMap.objects.filter(pk=object_id, user=owner).exists()

        if not exists:
            raise ValueError(
                f"配方项 {item_type}#{object_id} 不存在或不属于卡带作者 '{owner.username}'"
            )

        key = (item_type, object_id)
        if key in seen:
            continue
        seen.add(key)
        sort_order = raw.get("sort_order")
        try:
            sort_val = int(sort_order) if sort_order is not None else idx
        except (TypeError, ValueError):
            sort_val = idx
        normalized.append((item_type, object_id, sort_val))

    with transaction.atomic():
        cartridge.recipe_items.all().delete()
        if normalized:
            CartridgeRecipeItem.objects.bulk_create(
                [
                    CartridgeRecipeItem(
                        cartridge=cartridge,
                        item_type=itype,
                        object_id=oid,
                        sort_order=sorder,
                    )
                    for itype, oid, sorder in normalized
                ]
            )

    return [
        {"item_type": itype, "object_id": oid, "sort_order": sorder}
        for itype, oid, sorder in normalized
    ]


def _resolve_user_slot_id(user, slot_id: Optional[int], cartridge_id: Optional[int]) -> Optional[int]:
    """优先使用 slot_id，未传时尝试按 user + cartridge_id 定位槽位。"""
    if slot_id is not None:
        return int(slot_id)
    if cartridge_id is not None:
        row = (
            UserCartridgeInstall.objects.filter(user=user, cartridge_id=int(cartridge_id))
            .values_list("id", flat=True)
            .first()
        )
        return row
    return None


def _compact_stats(release) -> Dict[str, Any]:
    if not release or not isinstance(release.stats_json, dict):
        return {}
    s = release.stats_json
    return {
        "papers": s.get("papers_count", 0),
        "questions": s.get("questions_count", 0),
        "notes": s.get("notes_count", 0),
        "mindmaps": s.get("mindmaps_count", 0),
    }


def register_cartridge_tools(server: MCPServer) -> None:
    @server.tool(
        name="django_cartridge_list",
        description=(
            "【卡带列表与广场浏览】低 Token 查看卡带信息。"
            "view='slots' 返回当前用户已插/已拔的卡带槽位（含版本号与 has_update）；"
            "view='authored' 返回当前用户创建的卡带与配方摘要；"
            "view='catalog' 返回公开上架的卡带广场（支持 subject_tag 与 search 过滤）。"
        ),
        **tool_meta("查看卡带与槽位", read_only=True),
    )
    async def django_cartridge_list(
        view: Literal["slots", "authored", "catalog"] = "slots",
        subject_tag: Optional[str] = None,
        search: Optional[str] = None,
        token: TokenParam = None,
    ) -> str:
        def _sync():
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)

                v = (view or "slots").strip().lower()
                tag = normalize_subject_tag(subject_tag)
                kw = (search or "").strip()

                if v == "slots":
                    qs = (
                        UserCartridgeInstall.objects.filter(user=user)
                        .select_related(
                            "cartridge",
                            "cartridge__owner",
                            "cartridge__latest_release",
                            "installed_release",
                        )
                        .order_by("-is_mounted", "-updated_at", "-id")
                    )
                    if tag:
                        qs = qs.filter(cartridge__subject_tag=tag)
                    if kw:
                        qs = qs.filter(
                            Q(cartridge__title__icontains=kw)
                            | Q(cartridge__summary__icontains=kw)
                            | Q(cartridge__subject_name__icontains=kw)
                        )
                    items = []
                    for inst in qs[:50]:
                        c = inst.cartridge
                        latest = c.latest_release
                        installed = inst.installed_release
                        has_update = bool(latest and installed and latest.id != installed.id)
                        items.append(
                            {
                                "slot_id": inst.id,
                                "cartridge_id": c.id,
                                "title": c.title,
                                "subject_tag": c.subject_tag,
                                "author": c.owner.username if c.owner_id else "",
                                "is_mounted": inst.is_mounted,
                                "installed_version": installed.version if installed else "",
                                "latest_version": latest.version if latest else "",
                                "has_update": has_update,
                                "allow_fork": bool(c.allow_fork),
                                "origin_type": c.origin_type,
                                "can_export": compute_can_export(user, c),
                                "stats": _compact_stats(installed),
                            }
                        )
                    return dumps({"success": True, "view": "slots", "total": qs.count(), "items": items})

                if v == "authored":
                    qs = (
                        Cartridge.objects.filter(owner=user, origin_type="AUTHORED")
                        .select_related("latest_release")
                        .prefetch_related("recipe_items", "share_codes")
                        .order_by("-updated_at", "-id")
                    )
                    if tag:
                        qs = qs.filter(subject_tag=tag)
                    if kw:
                        qs = qs.filter(
                            Q(title__icontains=kw)
                            | Q(summary__icontains=kw)
                            | Q(subject_name__icontains=kw)
                        )
                    items = []
                    for c in qs[:50]:
                        recipe = [
                            {
                                "item_type": ri.item_type,
                                "object_id": ri.object_id,
                                "sort_order": ri.sort_order,
                            }
                            for ri in c.recipe_items.all()
                        ]
                        active_codes = sum(1 for sc in c.share_codes.all() if not sc.is_revoked)
                        items.append(
                            {
                                "id": c.id,
                                "title": c.title,
                                "summary": (c.summary or "")[:120],
                                "subject_tag": c.subject_tag,
                                "subject_name": c.subject_name,
                                "visibility": c.visibility,
                                "allow_fork": bool(c.allow_fork),
                                "is_archived": bool(c.is_archived),
                                "latest_version": c.latest_release.version if c.latest_release_id else "",
                                "install_count": c.install_count,
                                "active_code_count": active_codes,
                                "recipe_items": recipe,
                                "stats": _compact_stats(c.latest_release),
                            }
                        )
                    return dumps({"success": True, "view": "authored", "total": qs.count(), "items": items})

                if v == "catalog":
                    qs = (
                        Cartridge.objects.filter(
                            visibility="PUBLIC",
                            is_archived=False,
                            latest_release__isnull=False,
                        )
                        .exclude(owner=user)
                        .select_related("owner", "latest_release")
                        .order_by("-install_count", "-updated_at", "-id")
                    )
                    if tag:
                        qs = qs.filter(subject_tag=tag)
                    if kw:
                        qs = qs.filter(
                            Q(title__icontains=kw)
                            | Q(summary__icontains=kw)
                            | Q(subject_name__icontains=kw)
                            | Q(owner__username__icontains=kw)
                        )
                    installed_ids = set(
                        UserCartridgeInstall.objects.filter(user=user).values_list("cartridge_id", flat=True)
                    )
                    items = []
                    for c in qs[:50]:
                        items.append(
                            {
                                "id": c.id,
                                "title": c.title,
                                "summary": (c.summary or "")[:120],
                                "subject_tag": c.subject_tag,
                                "subject_name": c.subject_name,
                                "author": c.owner.username if c.owner_id else "",
                                "latest_version": c.latest_release.version if c.latest_release_id else "",
                                "install_count": c.install_count,
                                "allow_fork": bool(c.allow_fork),
                                "already_installed": c.id in installed_ids,
                                "stats": _compact_stats(c.latest_release),
                            }
                        )
                    return dumps({"success": True, "view": "catalog", "total": qs.count(), "items": items})

                return dumps(
                    {
                        "success": False,
                        "error": f"不支持的 view '{view}'，仅支持 slots / authored / catalog",
                    }
                )
            except Exception as exc:
                logger.exception("django_cartridge_list 执行失败")
                return dumps({"success": False, "error": f"{type(exc).__name__}: {exc}"})
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)

    @server.tool(
        name="django_cartridge_manage",
        description=(
            "【作者卡带管理】创建、更新配方、发布不可变版本快照、生成/撤销分享口令、导出 .spritedeck 离线包或归档卡带。"
            "action 支持 create / update / publish / create_code / revoke_code / archive / export_archive。"
            "recipe_items 每项为 {'item_type': 'PAPER_CATEGORY|PAPER|NOTE|MINDMAP', 'object_id': ID}，仅限卡带作者本人资产。"
            "export_archive 支持可选 release_id、profile ('full'|'light') 与 author_label，返回短期 download_path（严禁硬编码凭证）；"
            "作者或已安装且 allow_fork=True 的用户均可导出。其余写操作严检 cartridge.owner == 当前用户（超管除外），离线导入卡带不可编辑配方、发版或生成口令。"
        ),
        **tool_meta("管理卡带", destructive=True),
    )
    async def django_cartridge_manage(
        action: Literal["create", "update", "publish", "create_code", "revoke_code", "archive", "export_archive"],
        cartridge_id: Optional[int] = None,
        title: Optional[str] = None,
        summary: Optional[str] = None,
        subject_tag: Optional[str] = None,
        subject_name: Optional[str] = None,
        visibility: Optional[str] = None,
        allow_fork: Optional[bool] = None,
        recipe_items: Optional[List[Dict[str, Any]]] = None,
        version: Optional[str] = None,
        changelog: Optional[str] = None,
        code_label: Optional[str] = None,
        max_uses: Optional[int] = None,
        code_id: Optional[int] = None,
        release_id: Optional[int] = None,
        profile: Literal["full", "light"] = "full",
        author_label: Optional[str] = None,
        token: TokenParam = None,
    ) -> str:
        def _sync():
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)

                act = (action or "").strip().lower()

                if act == "create":
                    clean_title = (title or "").strip()
                    if not clean_title:
                        return dumps({"success": False, "error": "create 操作必须提供 title"})
                    vis = (visibility or "PRIVATE").strip().upper()
                    if vis not in _VALID_VISIBILITIES:
                        return dumps({"success": False, "error": f"非法的 visibility '{visibility}'，仅支持 PRIVATE / UNLISTED / PUBLIC"})
                    try:
                        with transaction.atomic():
                            cartridge = Cartridge.objects.create(
                                owner=user,
                                title=clean_title[:120],
                                summary=(summary or "").strip(),
                                subject_tag=normalize_subject_tag(subject_tag)[:50],
                                subject_name=(subject_name or "").strip()[:80],
                                visibility=vis,
                                allow_fork=True if allow_fork is None else bool(allow_fork),
                            )
                            saved_recipe = (
                                _validate_and_replace_recipe_items(cartridge, recipe_items)
                                if recipe_items is not None
                                else []
                            )
                    except ValueError as exc:
                        return dumps({"success": False, "error": str(exc)})

                    return dumps(
                        {
                            "success": True,
                            "action": "created",
                            "id": cartridge.id,
                            "title": cartridge.title,
                            "visibility": cartridge.visibility,
                            "recipe_count": len(saved_recipe),
                        }
                    )

                if cartridge_id is None:
                    return dumps({"success": False, "error": f"{act} 操作必须提供 cartridge_id"})

                cartridge = Cartridge.objects.filter(pk=cartridge_id).select_related("owner", "latest_release").first()
                if cartridge is None:
                    return dumps({"success": False, "error": f"未找到 ID 为 {cartridge_id} 的卡带"})

                # export_archive 允许已安装且 allow_fork=True 的非作者导出，须在 owner_id 拦截之前校验
                if act == "export_archive":
                    from apps.cartridges.services.archive_service import (
                        ArchiveValidationError,
                        build_archive_filename,
                        build_spritedeck_archive,
                        can_export_cartridge,
                    )
                    from mcp_server.lecture_export import (
                        allocate_export_dir,
                        cleanup_old_exports,
                        register_export_file,
                    )

                    allowed, deny_reason = can_export_cartridge(user, cartridge)
                    if not allowed:
                        return make_perm_error(f"【权限拒绝】{deny_reason}")

                    if release_id is not None:
                        target_release = CartridgeRelease.objects.filter(
                            pk=int(release_id), cartridge=cartridge
                        ).first()
                        if target_release is None:
                            return dumps(
                                {"success": False, "error": f"卡带 {cartridge.id} 下未找到版本快照 ID={release_id}"}
                            )
                    else:
                        target_release = cartridge.latest_release
                        if target_release is None:
                            return dumps({"success": False, "error": "该卡带尚未发布任何版本快照，无法导出"})

                    prof = (profile or "full").strip().lower()
                    if prof not in ("full", "light"):
                        return dumps({"success": False, "error": f"不支持的 profile '{profile}'，仅支持 full / light"})

                    try:
                        cleanup_old_exports()
                        export_id, _relative_dir, absolute_dir = allocate_export_dir()
                        filename = build_archive_filename(cartridge, target_release, profile=prof)
                        dest_path = absolute_dir / filename
                        res = build_spritedeck_archive(
                            target_release,
                            dest_path,
                            include_raw_images=(prof == "full"),
                            author_label=(author_label or "").strip(),
                        )
                        actual_path = Path(res.get("path") or dest_path)
                        entry = register_export_file(export_id, actual_path)
                    except PermissionError as exc:
                        return make_perm_error(f"【权限拒绝】{exc}")
                    except (ArchiveValidationError, ValueError) as exc:
                        return dumps({"success": False, "error": str(exc)})

                    return dumps(
                        {
                            "success": True,
                            "action": "exported",
                            "cartridge_id": cartridge.id,
                            "release_id": target_release.id,
                            "version": target_release.version,
                            "filename": entry["filename"],
                            "size_bytes": res.get("size_bytes", entry["size"]),
                            "export_profile": res.get("export_profile", prof),
                            "checksum_sha256": res.get("checksum_sha256", ""),
                            "download_path": entry["download_path"],
                            "stats": res.get("stats") or _compact_stats(target_release),
                        }
                    )

                if not user.is_superuser and cartridge.owner_id != user.id:
                    return make_perm_error(
                        f"【安全越权拦截】用户 '{user.username}' 无权管理他人卡带 (ID: {cartridge_id})。"
                    )

                if act in ("update", "publish", "create_code") and cartridge.origin_type == "IMPORTED":
                    return make_perm_error("离线导入的卡带不可编辑配方、发版或生成口令")

                if act == "update":
                    update_fields: List[str] = []
                    if title is not None:
                        clean_title = title.strip()
                        if not clean_title:
                            return dumps({"success": False, "error": "title 不能为空"})
                        cartridge.title = clean_title[:120]
                        update_fields.append("title")
                    if summary is not None:
                        cartridge.summary = summary.strip()
                        update_fields.append("summary")
                    if subject_tag is not None:
                        cartridge.subject_tag = normalize_subject_tag(subject_tag)[:50]
                        update_fields.append("subject_tag")
                    if subject_name is not None:
                        cartridge.subject_name = subject_name.strip()[:80]
                        update_fields.append("subject_name")
                    if visibility is not None:
                        vis = visibility.strip().upper()
                        if vis not in _VALID_VISIBILITIES:
                            return dumps({"success": False, "error": f"非法的 visibility '{visibility}'"})
                        cartridge.visibility = vis
                        update_fields.append("visibility")
                    if allow_fork is not None:
                        cartridge.allow_fork = bool(allow_fork)
                        update_fields.append("allow_fork")

                    try:
                        with transaction.atomic():
                            if update_fields:
                                cartridge.save(update_fields=update_fields + ["updated_at"])
                            saved_recipe = (
                                _validate_and_replace_recipe_items(cartridge, recipe_items)
                                if recipe_items is not None
                                else None
                            )
                    except ValueError as exc:
                        return dumps({"success": False, "error": str(exc)})

                    resp: Dict[str, Any] = {
                        "success": True,
                        "action": "updated",
                        "id": cartridge.id,
                        "updated_fields": update_fields,
                    }
                    if saved_recipe is not None:
                        resp["recipe_count"] = len(saved_recipe)
                    return dumps(resp)

                if act == "publish":
                    try:
                        release = publish_cartridge_release(
                            cartridge=cartridge,
                            version=version,
                            changelog=changelog or "",
                            actor=user,
                        )
                    except ValueError as exc:
                        return dumps({"success": False, "error": str(exc)})
                    return dumps(
                        {
                            "success": True,
                            "action": "published",
                            "cartridge_id": cartridge.id,
                            "release_id": release.id,
                            "version": release.version,
                            "stats": _compact_stats(release),
                            "checksum_sha256": release.checksum_sha256[:16],
                        }
                    )

                if act == "create_code":
                    try:
                        sc = generate_share_code(
                            cartridge=cartridge,
                            actor=user,
                            label=code_label or "",
                            max_uses=max_uses,
                        )
                    except (ValueError, RuntimeError) as exc:
                        return dumps({"success": False, "error": str(exc)})
                    return dumps(
                        {
                            "success": True,
                            "action": "code_created",
                            "cartridge_id": cartridge.id,
                            "code_id": sc.id,
                            "code": sc.code,
                            "label": sc.label,
                            "max_uses": sc.max_uses,
                            "used_count": sc.used_count,
                        }
                    )

                if act == "revoke_code":
                    if code_id is None:
                        return dumps({"success": False, "error": "revoke_code 操作必须提供 code_id"})
                    sc = CartridgeShareCode.objects.filter(pk=code_id, cartridge=cartridge).first()
                    if sc is None:
                        return dumps({"success": False, "error": f"卡带 {cartridge.id} 下未找到口令 ID={code_id}"})
                    sc.is_revoked = True
                    sc.save(update_fields=["is_revoked"])
                    return dumps(
                        {
                            "success": True,
                            "action": "code_revoked",
                            "cartridge_id": cartridge.id,
                            "code_id": sc.id,
                            "code": sc.code,
                        }
                    )

                if act == "archive":
                    if not cartridge.is_archived:
                        cartridge.is_archived = True
                        cartridge.save(update_fields=["is_archived", "updated_at"])
                    return dumps(
                        {
                            "success": True,
                            "action": "archived",
                            "cartridge_id": cartridge.id,
                            "is_archived": True,
                        }
                    )

                return dumps(
                    {
                        "success": False,
                        "error": f"不支持的 action '{action}'，仅支持 create / update / publish / create_code / revoke_code / archive / export_archive",
                    }
                )
            except Exception as exc:
                logger.exception("django_cartridge_manage 执行失败")
                return dumps({"success": False, "error": f"{type(exc).__name__}: {exc}"})
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)

    @server.tool(
        name="django_cartridge_slot",
        description=(
            "【卡带热插拔、离线包导入与复刻】管理个人卡槽、导入 .spritedeck 离线包及按需复刻卡带内容。"
            "action 支持 install / redeem / mount / eject / upgrade / uninstall / fork / inspect_archive / import_archive。"
            "install 传 cartridge_id（非公开需附 code）；redeem 传 code；"
            "mount/eject/upgrade/uninstall 传 slot_id 或 cartridge_id；"
            "fork 传 item_type (PAPER|NOTE|MINDMAP) 与快照项主键 item_id，将只读内容复刻至个人私有库自由编辑；"
            "inspect_archive/import_archive 传 archive_ref (upload://<ticket>/<file_id>)，import_archive 支持 mode='mount_cartridge'|'import_personal'。"
        ),
        **tool_meta("插拔与复刻卡带"),
    )
    async def django_cartridge_slot(
        action: Literal[
            "install",
            "redeem",
            "mount",
            "eject",
            "upgrade",
            "uninstall",
            "fork",
            "inspect_archive",
            "import_archive",
        ],
        cartridge_id: Optional[int] = None,
        slot_id: Optional[int] = None,
        code: Optional[str] = None,
        item_type: Optional[str] = None,
        item_id: Optional[int] = None,
        archive_ref: Optional[str] = None,
        mode: Literal["mount_cartridge", "import_personal"] = "mount_cartridge",
        token: TokenParam = None,
    ) -> str:
        def _sync():
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)

                act = (action or "").strip().lower()

                if act == "install":
                    if cartridge_id is None:
                        return dumps({"success": False, "error": "install 操作必须提供 cartridge_id"})
                    cartridge = (
                        Cartridge.objects.filter(pk=cartridge_id)
                        .select_related("owner", "latest_release")
                        .first()
                    )
                    if cartridge is None:
                        return dumps({"success": False, "error": f"未找到 ID 为 {cartridge_id} 的卡带"})
                    allowed, deny_reason, code_obj = resolve_cartridge_access(user, cartridge, code_str=code)
                    if not allowed:
                        return make_perm_error(f"【权限拒绝】{deny_reason}")
                    try:
                        install, created = install_cartridge(user, cartridge, code_obj=code_obj)
                    except ValueError as exc:
                        return dumps({"success": False, "error": str(exc)})
                    return dumps(
                        {
                            "success": True,
                            "action": "installed",
                            "created": created,
                            "slot_id": install.id,
                            "cartridge_id": cartridge.id,
                            "title": cartridge.title,
                            "version": install.installed_release.version if install.installed_release_id else "",
                            "is_mounted": install.is_mounted,
                        }
                    )

                if act == "redeem":
                    if not (code or "").strip():
                        return dumps({"success": False, "error": "redeem 操作必须提供分享口令 code"})
                    try:
                        res = redeem_share_code(user, code, preview_only=False)
                    except ValueError as exc:
                        return dumps({"success": False, "error": str(exc)})
                    install = res["install"]
                    cartridge = res["cartridge"]
                    return dumps(
                        {
                            "success": True,
                            "action": "redeemed",
                            "created": res["created"],
                            "already_installed": res["already_installed"],
                            "slot_id": install.id,
                            "cartridge_id": cartridge.id,
                            "title": cartridge.title,
                            "version": install.installed_release.version if install.installed_release_id else "",
                            "is_mounted": install.is_mounted,
                        }
                    )

                if act in ("mount", "eject", "upgrade", "uninstall"):
                    resolved_slot_id = _resolve_user_slot_id(user, slot_id, cartridge_id)
                    if resolved_slot_id is None:
                        return dumps({"success": False, "error": f"{act} 操作必须提供有效的 slot_id 或已安装的 cartridge_id"})
                    try:
                        if act == "mount":
                            inst = toggle_mount(user, resolved_slot_id, is_mounted=True)
                            return dumps(
                                {
                                    "success": True,
                                    "action": "mounted",
                                    "slot_id": inst.id,
                                    "cartridge_id": inst.cartridge_id,
                                    "is_mounted": True,
                                }
                            )
                        if act == "eject":
                            inst = toggle_mount(user, resolved_slot_id, is_mounted=False)
                            return dumps(
                                {
                                    "success": True,
                                    "action": "ejected",
                                    "slot_id": inst.id,
                                    "cartridge_id": inst.cartridge_id,
                                    "is_mounted": False,
                                }
                            )
                        if act == "upgrade":
                            inst = upgrade_install(user, resolved_slot_id)
                            return dumps(
                                {
                                    "success": True,
                                    "action": "upgraded",
                                    "slot_id": inst.id,
                                    "cartridge_id": inst.cartridge_id,
                                    "version": inst.installed_release.version if inst.installed_release_id else "",
                                }
                            )
                        uninstall_cartridge(user, resolved_slot_id)
                        return dumps(
                            {
                                "success": True,
                                "action": "uninstalled",
                                "slot_id": resolved_slot_id,
                            }
                        )
                    except UserCartridgeInstall.DoesNotExist:
                        return dumps({"success": False, "error": f"未找到属于当前用户的卡槽 ID={resolved_slot_id}"})
                    except ValueError as exc:
                        return dumps({"success": False, "error": str(exc)})

                if act == "fork":
                    ftype = (item_type or "").strip().upper()
                    if ftype not in _VALID_FORK_TYPES or item_id is None:
                        return dumps(
                            {
                                "success": False,
                                "error": "fork 操作必须提供 item_type (PAPER / NOTE / MINDMAP) 与快照项主键 item_id",
                            }
                        )
                    try:
                        if ftype == "PAPER":
                            rel_item = (
                                CartridgeReleasePaper.objects.select_related("release", "release__cartridge")
                                .filter(pk=item_id)
                                .first()
                            )
                            if rel_item is None or (cartridge_id and rel_item.release.cartridge_id != cartridge_id):
                                return dumps({"success": False, "error": f"未找到快照试卷 ID={item_id}"})
                            new_paper, q_count = fork_release_paper(user, rel_item)
                            return dumps(
                                {
                                    "success": True,
                                    "action": "forked",
                                    "item_type": "PAPER",
                                    "new_id": new_paper.id,
                                    "sequence": new_paper.sequence,
                                    "question_count": q_count,
                                }
                            )
                        if ftype == "NOTE":
                            rel_item = (
                                CartridgeReleaseNote.objects.select_related("release", "release__cartridge")
                                .filter(pk=item_id)
                                .first()
                            )
                            if rel_item is None or (cartridge_id and rel_item.release.cartridge_id != cartridge_id):
                                return dumps({"success": False, "error": f"未找到快照笔记 ID={item_id}"})
                            new_note = fork_release_note(user, rel_item)
                            return dumps(
                                {
                                    "success": True,
                                    "action": "forked",
                                    "item_type": "NOTE",
                                    "new_id": new_note.id,
                                    "title": new_note.title,
                                }
                            )
                        rel_item = (
                            CartridgeReleaseMindMap.objects.select_related("release", "release__cartridge")
                            .filter(pk=item_id)
                            .first()
                        )
                        if rel_item is None or (cartridge_id and rel_item.release.cartridge_id != cartridge_id):
                            return dumps({"success": False, "error": f"未找到快照思维导图 ID={item_id}"})
                        new_mm = fork_release_mindmap(user, rel_item)
                        return dumps(
                            {
                                "success": True,
                                "action": "forked",
                                "item_type": "MINDMAP",
                                "new_id": new_mm.id,
                                "title": new_mm.title,
                            }
                        )
                    except PermissionError as exc:
                        return make_perm_error(f"【权限拒绝】{exc}")
                    except ValueError as exc:
                        return dumps({"success": False, "error": str(exc)})

                if act in ("inspect_archive", "import_archive"):
                    ref = (archive_ref or "").strip()
                    if not ref:
                        return dumps(
                            {
                                "success": False,
                                "error": f"{act} 操作必须提供 archive_ref（形如 upload://<ticket_id>/<file_id>）",
                            }
                        )

                    from apps.cartridges.services.archive_service import (
                        ArchiveValidationError,
                        commit_spritedeck_import,
                        inspect_spritedeck_archive,
                    )
                    from apps.common.services.media_service import MediaValidationError
                    from mcp_server.media_upload import resolve_staged_archive_path

                    try:
                        archive_path = resolve_staged_archive_path(ref, user=user)
                    except MediaValidationError as exc:
                        msg = str(exc)
                        if "越权" in msg:
                            return make_perm_error(msg)
                        return dumps({"success": False, "error": msg})

                    try:
                        if act == "inspect_archive":
                            info = inspect_spritedeck_archive(archive_path, user=user)
                            manifest = info.get("manifest") if isinstance(info.get("manifest"), dict) else {}
                            payload: Dict[str, Any] = {
                                "success": True,
                                "action": "inspected",
                                "valid": bool(info.get("valid", True)),
                                "cartridge_uid": info.get("cartridge_uid") or manifest.get("cartridge_uid", ""),
                                "release_uid": info.get("release_uid") or manifest.get("release_uid", ""),
                                "version": info.get("version") or manifest.get("version", ""),
                                "title": info.get("title") or manifest.get("title", ""),
                                "subject_tag": info.get("subject_tag") or manifest.get("subject_tag", ""),
                                "subject_name": info.get("subject_name") or manifest.get("subject_name", ""),
                                "author": info.get("author") if "author" in info else manifest.get("author", ""),
                                "export_profile": info.get("export_profile") or manifest.get("export_profile", ""),
                                "allow_fork": bool(info.get("allow_fork", manifest.get("allow_fork", True))),
                                "existing_status": info.get("existing_status", ""),
                                "can_import_personal": bool(info.get("can_import_personal", False)),
                                "stats": info.get("stats") or manifest.get("stats") or {},
                                "preview": info.get("preview") or {},
                            }
                            if info.get("personal_import_disabled_reason"):
                                payload["personal_import_disabled_reason"] = info["personal_import_disabled_reason"]
                            return dumps(payload)

                        import_mode = (mode or "mount_cartridge").strip().lower()
                        if import_mode not in ("mount_cartridge", "import_personal"):
                            return dumps(
                                {
                                    "success": False,
                                    "error": f"不支持的 mode '{mode}'，仅支持 mount_cartridge / import_personal",
                                }
                            )

                        res = commit_spritedeck_import(
                            user,
                            archive_path,
                            mode=import_mode,
                            auto_mount=True,
                        )
                        if import_mode == "mount_cartridge":
                            cart = res.get("cartridge") if isinstance(res.get("cartridge"), dict) else {}
                            rel = res.get("release") if isinstance(res.get("release"), dict) else {}
                            inst = res.get("install") if isinstance(res.get("install"), dict) else {}
                            return dumps(
                                {
                                    "success": True,
                                    "mode": "mount_cartridge",
                                    "action": res.get("action", "installed"),
                                    "idempotent": bool(res.get("idempotent", False)),
                                    "slot_id": inst.get("slot_id") or inst.get("id") or res.get("slot_id"),
                                    "cartridge_id": cart.get("id") or res.get("cartridge_id"),
                                    "title": cart.get("title") or res.get("title", ""),
                                    "version": (
                                        rel.get("version")
                                        or inst.get("installed_version")
                                        or res.get("version", "")
                                    ),
                                    "stats": res.get("stats") or rel.get("stats") or {},
                                }
                            )
                        return dumps(
                            {
                                "success": True,
                                "mode": "import_personal",
                                "subject_id": res.get("subject_id"),
                                "subject_name": res.get("subject_name", ""),
                                "created": res.get("created") or {},
                                "skipped_duplicates": res.get("skipped_duplicates") or {},
                            }
                        )
                    except PermissionError as exc:
                        return make_perm_error(f"【权限拒绝】{exc}")
                    except (ArchiveValidationError, ValueError) as exc:
                        return dumps({"success": False, "error": str(exc)})

                return dumps(
                    {
                        "success": False,
                        "error": (
                            f"不支持的 action '{action}'，仅支持 "
                            "install / redeem / mount / eject / upgrade / uninstall / fork / inspect_archive / import_archive"
                        ),
                    }
                )
            except Exception as exc:
                logger.exception("django_cartridge_slot 执行失败")
                return dumps({"success": False, "error": f"{type(exc).__name__}: {exc}"})
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)
