# -*- coding: utf-8 -*-
"""
卡带系统 (Cartridges) RESTful JSON API 视图
"""
import json
import uuid as uuid_lib

from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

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
from apps.cartridges.schemas import (
    ArchiveCommitSchema,
    ArchiveUploadInitSchema,
    CartridgeCreateSchema,
    CartridgePublishSchema,
    CartridgeUpdateSchema,
    ForkRequestSchema,
    RecipeItemInput,
    RedeemCodeSchema,
    ShareCodeCreateSchema,
    SlotToggleSchema,
    serialize_cartridge,
    serialize_install,
    serialize_release,
    serialize_share_code,
)
from apps.cartridges.services.archive_service import (
    ArchiveValidationError,
    can_export_cartridge,
    commit_spritedeck_import,
    create_streaming_export_response,
    estimate_release_archive,
    inspect_spritedeck_archive,
)
from apps.cartridges.services.archive_staging_service import (
    STAGING_TTL_SECONDS,
    assemble_chunks,
    cleanup_staging,
    init_chunked_upload,
    resolve_staged_archive,
    save_chunk,
    stage_single_upload,
)
from apps.cartridges.services.fork_service import (
    fork_release_mindmap,
    fork_release_note,
    fork_release_paper,
)
from apps.cartridges.services.publish_service import (
    publish_cartridge_release,
    suggest_next_version,
)
from apps.cartridges.services.scope_service import (
    STANDARD_SUBJECT_TAGS,
    normalize_subject_tag,
)
from apps.cartridges.services.slot_service import (
    generate_share_code,
    install_cartridge,
    redeem_share_code,
    resolve_cartridge_access,
    toggle_mount,
    uninstall_cartridge,
    upgrade_install,
)
from apps.common.schemas import SchemaValidationError, parse_json_body
from apps.common.views_auth import login_required_api


def _replace_recipe_items(cartridge: Cartridge, items: list[RecipeItemInput]) -> None:
    """原子替换卡带的配方项列表（自动按 item_type + object_id 去重）"""
    seen: set[tuple[str, int]] = set()
    to_create: list[CartridgeRecipeItem] = []
    for idx, item in enumerate(items):
        key = (item.item_type, item.object_id)
        if key in seen:
            continue
        seen.add(key)
        to_create.append(
            CartridgeRecipeItem(
                cartridge=cartridge,
                item_type=item.item_type,
                object_id=item.object_id,
                sort_order=item.sort_order if item.sort_order else idx,
            )
        )
    cartridge.recipe_items.all().delete()
    if to_create:
        CartridgeRecipeItem.objects.bulk_create(to_create)


def _get_cartridge_by_identifier(identifier: str):
    """支持通过数字主键 ID 或 UUID 查询卡带"""
    raw = (identifier or "").strip()
    qs = Cartridge.objects.select_related("owner", "latest_release")
    if raw.isdigit():
        return qs.filter(id=int(raw)).first()
    try:
        parsed_uuid = uuid_lib.UUID(raw)
        return qs.filter(uid=parsed_uuid).first()
    except ValueError:
        return None


@login_required_api
@require_http_methods(["GET"])
def api_standard_tags(request):
    """返回系统标准化学科聚合标签清单"""
    return JsonResponse({"tags": STANDARD_SUBJECT_TAGS})


@login_required_api
@require_http_methods(["GET"])
def api_my_slots(request):
    """获取当前用户的热插拔卡带盒列表"""
    installs = (
        UserCartridgeInstall.objects.filter(user=request.user)
        .select_related(
            "cartridge",
            "cartridge__owner",
            "cartridge__latest_release",
            "installed_release",
        )
        .order_by("-is_mounted", "-updated_at", "-id")
    )
    items = [serialize_install(inst) for inst in installs]
    return JsonResponse({
        "slots": items,
        "count": len(items),
        "mounted_count": sum(1 for x in items if x["is_mounted"]),
        "update_count": sum(1 for x in items if x["has_update"]),
    })


@login_required_api
@require_http_methods(["GET"])
def api_authored_cartridges(request):
    """获取当前用户制作的卡带列表（含配方、分享口令与待发版标识）"""
    cartridges = (
        Cartridge.objects.filter(owner=request.user, origin_type="AUTHORED")
        .select_related("owner", "latest_release")
        .prefetch_related("recipe_items", "share_codes")
        .order_by("is_archived", "-updated_at", "-id")
    )
    installed_map = {
        inst.cartridge_id: inst
        for inst in UserCartridgeInstall.objects.filter(user=request.user)
        .select_related("installed_release")
    }
    items = [
        serialize_cartridge(
            c,
            user=request.user,
            include_recipe=True,
            include_share_codes=True,
            installed_map=installed_map,
        )
        for c in cartridges
    ]
    return JsonResponse({
        "cartridges": items,
        "count": len(items),
    })


@login_required_api
@require_http_methods(["GET"])
def api_catalog(request):
    """公开卡带广场检索（支持学科标签、内容类型与关键词过滤）"""
    subject_tag = normalize_subject_tag(request.GET.get("subject_tag"))
    content_type = (request.GET.get("content_type") or "").strip().lower()
    search = (request.GET.get("search") or "").strip()

    qs = (
        Cartridge.objects.filter(
            visibility="PUBLIC",
            is_archived=False,
            latest_release__isnull=False,
        )
        .exclude(owner=request.user)
        .select_related("owner", "latest_release")
        .order_by("-install_count", "-updated_at", "-id")
    )

    if subject_tag:
        qs = qs.filter(subject_tag__iexact=subject_tag)

    if search:
        qs = qs.filter(
            Q(title__icontains=search)
            | Q(summary__icontains=search)
            | Q(subject_name__icontains=search)
            | Q(owner__username__icontains=search)
        )

    if content_type == "paper":
        qs = qs.filter(latest_release__papers__isnull=False).distinct()
    elif content_type == "note":
        qs = qs.filter(latest_release__notes__isnull=False).distinct()
    elif content_type == "mindmap":
        qs = qs.filter(latest_release__mindmaps__isnull=False).distinct()

    cartridges = list(qs)
    installed_map = {
        inst.cartridge_id: inst
        for inst in UserCartridgeInstall.objects.filter(
            user=request.user,
            cartridge_id__in=[c.id for c in cartridges],
        ).select_related("installed_release")
    }
    items = [
        serialize_cartridge(c, user=request.user, installed_map=installed_map)
        for c in cartridges
    ]
    return JsonResponse({
        "cartridges": items,
        "count": len(items),
    })


@csrf_exempt
@login_required_api
@require_http_methods(["POST"])
def api_create_cartridge(request):
    """创建新卡带（可同时提交配方项并可选立即发版）"""
    try:
        data = parse_json_body(request, CartridgeCreateSchema, allow_empty=False)
    except SchemaValidationError as exc:
        return exc.to_response()

    try:
        with transaction.atomic():
            cartridge = Cartridge.objects.create(
                owner=request.user,
                title=data.title,
                summary=data.summary,
                subject_tag=data.subject_tag,
                subject_name=data.subject_name,
                cover_icon=data.cover_icon,
                cover_color=data.cover_color,
                visibility=data.visibility,
                allow_fork=data.allow_fork,
            )
            if data.recipe_items:
                _replace_recipe_items(cartridge, data.recipe_items)

            release = None
            if data.publish_immediately:
                release = publish_cartridge_release(
                    cartridge,
                    version=data.version,
                    changelog=data.changelog,
                    actor=request.user,
                )
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    payload = serialize_cartridge(
        cartridge,
        user=request.user,
        include_recipe=True,
        include_share_codes=True,
    )
    return JsonResponse({
        "success": True,
        "cartridge": payload,
        "published_release": serialize_release(release) if release else None,
    }, status=201)


@login_required_api
@require_http_methods(["GET"])
def api_cartridge_detail(request, identifier: str):
    """获取卡带详情与快照预览目录（支持 ID 或 UUID，可选 ?code=...）"""
    cartridge = _get_cartridge_by_identifier(identifier)
    if cartridge is None:
        return JsonResponse({"error": "卡带不存在"}, status=404)

    code_str = (request.GET.get("code") or "").strip() or None
    allowed, err, _ = resolve_cartridge_access(request.user, cartridge, code_str=code_str)
    if not allowed:
        return JsonResponse({"error": err}, status=403)

    is_owner = cartridge.owner_id == request.user.id
    payload = serialize_cartridge(
        cartridge,
        user=request.user,
        include_recipe=is_owner,
        include_share_codes=is_owner,
        include_releases=True,
    )

    # 若存在已发布版本，附带预览目录（试卷列表、笔记标题、导图标题）
    preview_release = cartridge.latest_release
    papers_preview = []
    notes_preview = []
    mindmaps_preview = []
    if preview_release is not None:
        for p in preview_release.papers.order_by("category_name", "order", "id"):
            papers_preview.append({
                "id": p.id,
                "source_uid": str(p.source_uid),
                "category_name": p.category_name,
                "sequence": p.sequence,
                "question_count": p.questions.count(),
            })
        for n in preview_release.notes.order_by("id"):
            notes_preview.append({
                "id": n.id,
                "source_uid": str(n.source_uid),
                "title": n.title,
                "note_type": n.note_type,
                "spark_type": n.spark_type,
            })
        for m in preview_release.mindmaps.order_by("id"):
            mindmaps_preview.append({
                "id": m.id,
                "source_uid": str(m.source_uid),
                "title": m.title,
                "description": m.description,
            })

    payload["preview"] = {
        "release_id": preview_release.id if preview_release else None,
        "version": preview_release.version if preview_release else None,
        "papers": papers_preview,
        "notes": notes_preview,
        "mindmaps": mindmaps_preview,
    }
    payload["next_version_suggestion"] = suggest_next_version(cartridge) if is_owner else None

    return JsonResponse({"cartridge": payload})


@csrf_exempt
@login_required_api
@require_http_methods(["POST", "PATCH", "PUT"])
def api_update_cartridge(request, cartridge_id: int):
    """编辑卡带元数据与配方（仅限作者本人）"""
    cartridge = Cartridge.objects.filter(id=cartridge_id, owner=request.user).first()
    if cartridge is None:
        return JsonResponse({"error": "卡带不存在或无编辑权限"}, status=404)
    if cartridge.origin_type == "IMPORTED":
        return JsonResponse({"error": "离线导入的卡带为只读快照，不支持编辑元数据或配方"}, status=403)

    try:
        data = parse_json_body(request, CartridgeUpdateSchema, allow_empty=True)
    except SchemaValidationError as exc:
        return exc.to_response()

    with transaction.atomic():
        update_fields = ["updated_at"]
        if data.title is not None:
            cartridge.title = data.title
            update_fields.append("title")
        if data.summary is not None:
            cartridge.summary = data.summary
            update_fields.append("summary")
        if data.subject_tag is not None:
            cartridge.subject_tag = data.subject_tag
            update_fields.append("subject_tag")
        if data.subject_name is not None:
            cartridge.subject_name = data.subject_name.strip()[:80]
            update_fields.append("subject_name")
        if data.cover_icon is not None:
            cartridge.cover_icon = data.cover_icon[:32]
            update_fields.append("cover_icon")
        if data.cover_color is not None:
            cartridge.cover_color = data.cover_color[:30]
            update_fields.append("cover_color")
        if data.visibility is not None:
            cartridge.visibility = data.visibility
            update_fields.append("visibility")
        if data.allow_fork is not None:
            cartridge.allow_fork = data.allow_fork
            update_fields.append("allow_fork")

        cartridge.save(update_fields=update_fields)

        if data.recipe_items is not None:
            _replace_recipe_items(cartridge, data.recipe_items)

    return JsonResponse({
        "success": True,
        "cartridge": serialize_cartridge(
            cartridge,
            user=request.user,
            include_recipe=True,
            include_share_codes=True,
        ),
    })


@csrf_exempt
@login_required_api
@require_http_methods(["POST", "DELETE"])
def api_delete_cartridge(request, cartridge_id: int):
    """删除或归档卡带（若存在安装槽位则自动归档以保护快照外键）"""
    cartridge = Cartridge.objects.filter(id=cartridge_id, owner=request.user).first()
    if cartridge is None:
        return JsonResponse({"error": "卡带不存在或无删除权限"}, status=404)

    has_installs = UserCartridgeInstall.objects.filter(cartridge=cartridge).exists()
    if has_installs:
        cartridge.is_archived = True
        cartridge.visibility = "PRIVATE"
        cartridge.save(update_fields=["is_archived", "visibility", "updated_at"])
        return JsonResponse({
            "success": True,
            "archived": True,
            "message": "该卡带已被用户安装，已安全归档并下架以保护历史快照",
        })

    cartridge.delete()
    return JsonResponse({
        "success": True,
        "archived": False,
        "message": "卡带已彻底删除",
    })


@csrf_exempt
@login_required_api
@require_http_methods(["POST"])
def api_publish_cartridge(request, cartridge_id: int):
    """一键将卡带当前配方发布为新的不可变版本快照（仅限作者本人）"""
    cartridge = (
        Cartridge.objects.select_related("owner", "latest_release")
        .filter(id=cartridge_id, owner=request.user)
        .first()
    )
    if cartridge is None:
        return JsonResponse({"error": "卡带不存在或无发布权限"}, status=404)
    if cartridge.origin_type == "IMPORTED":
        return JsonResponse({"error": "离线导入的卡带为只读快照，不支持重新发版"}, status=403)

    try:
        data = parse_json_body(request, CartridgePublishSchema, allow_empty=True)
    except SchemaValidationError as exc:
        return exc.to_response()

    try:
        release = publish_cartridge_release(
            cartridge,
            version=data.version,
            changelog=data.changelog,
            actor=request.user,
        )
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    cartridge.refresh_from_db()
    return JsonResponse({
        "success": True,
        "release": serialize_release(release, include_manifest=True),
        "cartridge": serialize_cartridge(
            cartridge,
            user=request.user,
            include_recipe=True,
            include_share_codes=True,
        ),
    })


@csrf_exempt
@login_required_api
@require_http_methods(["GET", "POST"])
def api_share_codes(request, cartridge_id: int):
    """查看或生成卡带分享口令（仅限作者本人）"""
    cartridge = Cartridge.objects.filter(id=cartridge_id, owner=request.user).first()
    if cartridge is None:
        return JsonResponse({"error": "卡带不存在或无操作权限"}, status=404)
    if cartridge.origin_type == "IMPORTED":
        return JsonResponse({"error": "离线导入的卡带不支持生成或管理分享口令"}, status=403)

    if request.method == "GET":
        codes = cartridge.share_codes.order_by("-created_at", "-id")
        return JsonResponse({
            "share_codes": [serialize_share_code(c) for c in codes],
        })

    try:
        data = parse_json_body(request, ShareCodeCreateSchema, allow_empty=True)
        expires_at = data.resolve_expires_at()
    except SchemaValidationError as exc:
        return exc.to_response()
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    try:
        code_obj = generate_share_code(
            cartridge,
            actor=request.user,
            label=data.label,
            max_uses=data.max_uses,
            expires_at=expires_at,
        )
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse({
        "success": True,
        "share_code": serialize_share_code(code_obj),
    }, status=201)


@csrf_exempt
@login_required_api
@require_http_methods(["POST"])
def api_revoke_share_code(request, code_id: int):
    """撤销指定分享口令（仅限创建者或卡带作者）"""
    code_obj = (
        CartridgeShareCode.objects.select_related("cartridge")
        .filter(id=code_id)
        .filter(Q(created_by=request.user) | Q(cartridge__owner=request.user))
        .first()
    )
    if code_obj is None:
        return JsonResponse({"error": "分享口令不存在或无操作权限"}, status=404)

    if not code_obj.is_revoked:
        code_obj.is_revoked = True
        code_obj.save(update_fields=["is_revoked"])

    return JsonResponse({
        "success": True,
        "share_code": serialize_share_code(code_obj),
    })


@csrf_exempt
@login_required_api
@require_http_methods(["POST"])
def api_redeem_share_code(request):
    """凭口令预览或直接兑换插卡"""
    try:
        data = parse_json_body(request, RedeemCodeSchema, allow_empty=False)
    except SchemaValidationError as exc:
        return exc.to_response()

    try:
        res = redeem_share_code(request.user, data.code, preview_only=data.preview_only)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse({
        "success": True,
        "preview": res["preview"],
        "already_installed": res["already_installed"],
        "created": res["created"],
        "cartridge": serialize_cartridge(res["cartridge"], user=request.user),
        "slot": serialize_install(res["install"]) if res["install"] else None,
        "share_code": serialize_share_code(res["share_code"]),
    })


@csrf_exempt
@login_required_api
@require_http_methods(["POST"])
def api_install_cartridge(request, cartridge_id: int):
    """直接将公开卡带或有权访问的卡带插入卡槽"""
    cartridge = (
        Cartridge.objects.select_related("owner", "latest_release")
        .filter(id=cartridge_id)
        .first()
    )
    if cartridge is None:
        return JsonResponse({"error": "卡带不存在"}, status=404)

    allowed, err, code_obj = resolve_cartridge_access(request.user, cartridge)
    if not allowed:
        return JsonResponse({"error": err}, status=403)

    try:
        install, created = install_cartridge(request.user, cartridge, code_obj=code_obj)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse({
        "success": True,
        "created": created,
        "slot": serialize_install(install),
    })


@csrf_exempt
@login_required_api
@require_http_methods(["POST"])
def api_toggle_slot(request, slot_id: int):
    """热插拔切换卡带槽位生效状态"""
    try:
        data = parse_json_body(request, SlotToggleSchema, allow_empty=False)
    except SchemaValidationError as exc:
        return exc.to_response()

    try:
        install = toggle_mount(request.user, slot_id, data.is_mounted)
    except UserCartridgeInstall.DoesNotExist:
        return JsonResponse({"error": "未找到对应的卡带槽位"}, status=404)

    return JsonResponse({
        "success": True,
        "slot": serialize_install(install),
    })


@csrf_exempt
@login_required_api
@require_http_methods(["POST"])
def api_upgrade_slot(request, slot_id: int):
    """将卡带槽位一键升级至最新发布版本"""
    try:
        install = upgrade_install(request.user, slot_id)
    except UserCartridgeInstall.DoesNotExist:
        return JsonResponse({"error": "未找到对应的卡带槽位"}, status=404)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse({
        "success": True,
        "slot": serialize_install(install),
    })


@csrf_exempt
@login_required_api
@require_http_methods(["POST", "DELETE"])
def api_delete_slot(request, slot_id: int):
    """从用户卡带盒卸载卡带"""
    try:
        uninstall_cartridge(request.user, slot_id)
    except UserCartridgeInstall.DoesNotExist:
        return JsonResponse({"error": "未找到对应的卡带槽位"}, status=404)

    return JsonResponse({
        "success": True,
        "message": "已卸载该卡带",
    })


@csrf_exempt
@login_required_api
@require_http_methods(["POST"])
def api_fork_item(request):
    """按需将只读卡带快照中的单篇笔记、思维导图或试卷复刻至个人库"""
    try:
        data = parse_json_body(request, ForkRequestSchema, allow_empty=False)
    except SchemaValidationError as exc:
        return exc.to_response()

    try:
        if data.item_type == "note":
            rel_note = (
                CartridgeReleaseNote.objects.select_related(
                    "release",
                    "release__cartridge",
                    "release__cartridge__owner",
                    "chapter",
                    "chapter__parent",
                    "image_blob",
                )
                .filter(id=data.item_id)
                .first()
            )
            if rel_note is None:
                return JsonResponse({"error": "未找到对应的快照笔记"}, status=404)
            new_note = fork_release_note(request.user, rel_note)
            return JsonResponse({
                "success": True,
                "item_type": "note",
                "new_id": new_note.id,
                "title": new_note.title,
                "subject_id": new_note.subject_id,
            })

        if data.item_type == "mindmap":
            rel_mm = (
                CartridgeReleaseMindMap.objects.select_related(
                    "release",
                    "release__cartridge",
                    "release__cartridge__owner",
                )
                .filter(id=data.item_id)
                .first()
            )
            if rel_mm is None:
                return JsonResponse({"error": "未找到对应的快照思维导图"}, status=404)
            new_mm = fork_release_mindmap(request.user, rel_mm)
            return JsonResponse({
                "success": True,
                "item_type": "mindmap",
                "new_id": new_mm.id,
                "title": new_mm.title,
                "subject_id": new_mm.subject_id,
            })

        if data.item_type == "paper":
            rel_paper = (
                CartridgeReleasePaper.objects.select_related(
                    "release",
                    "release__cartridge",
                    "release__cartridge__owner",
                )
                .filter(id=data.item_id)
                .first()
            )
            if rel_paper is None:
                return JsonResponse({"error": "未找到对应的快照试卷"}, status=404)
            new_paper, q_count = fork_release_paper(request.user, rel_paper)
            return JsonResponse({
                "success": True,
                "item_type": "paper",
                "new_id": new_paper.id,
                "category_id": new_paper.category_id,
                "category_name": new_paper.category.name,
                "sequence": new_paper.sequence,
                "question_count": q_count,
                "subject_id": new_paper.category.subject_id,
            })
    except PermissionError as exc:
        return JsonResponse({"error": str(exc)}, status=403)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse({"error": "不支持的复刻类型"}, status=400)


# ==============================================================================
# 离线归档包 (.spritedeck) 导出与分片导入端点
# ==============================================================================

def _resolve_export_target_release(cartridge: Cartridge, raw_release_id: str):
    """解析要导出的快照版本；未传 release_id 时默认使用 latest_release"""
    raw = (raw_release_id or "").strip()
    if not raw:
        return cartridge.latest_release, None
    if not raw.isdigit():
        return None, JsonResponse({"error": "release_id 必须为正整数"}, status=400)
    release = (
        CartridgeRelease.objects.select_related("cartridge")
        .filter(id=int(raw), cartridge=cartridge)
        .first()
    )
    if release is None:
        return None, JsonResponse({"error": "未找到对应的卡带版本快照"}, status=404)
    return release, None


def _parse_bool_flag(raw_value: str, default: bool) -> bool:
    val = (raw_value or "").strip().lower()
    if not val:
        return default
    if val in ("1", "true", "yes", "on"):
        return True
    if val in ("0", "false", "no", "off"):
        return False
    return default


@login_required_api
@require_http_methods(["GET"])
def api_export_estimate(request, cartridge_id: int):
    """估算卡带完整包与轻享包的预估体积（纯 DB 聚合统计）"""
    cartridge = (
        Cartridge.objects.select_related("owner", "latest_release")
        .filter(id=cartridge_id)
        .first()
    )
    if cartridge is None:
        return JsonResponse({"error": "卡带不存在"}, status=404)
    if not cartridge.latest_release_id:
        return JsonResponse({"error": "该卡带尚未发布任何版本快照，暂无法导出"}, status=400)

    allowed, err = can_export_cartridge(request.user, cartridge)
    if not allowed:
        return JsonResponse({"error": err}, status=403)

    release, err_resp = _resolve_export_target_release(
        cartridge,
        request.GET.get("release_id") or "",
    )
    if err_resp is not None:
        return err_resp
    if release is None:
        return JsonResponse({"error": "该卡带暂无可导出的版本快照"}, status=400)

    estimate = estimate_release_archive(release)
    releases_list = [
        {
            "id": r.id,
            "version": r.version,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "stats": r.stats_json or {},
        }
        for r in cartridge.releases.order_by("-created_at", "-id")
    ]
    return JsonResponse({
        "success": True,
        "cartridge_id": cartridge.id,
        "title": cartridge.title,
        "releases": releases_list,
        "estimate": estimate,
    })


@login_required_api
@require_http_methods(["GET"])
def api_export_cartridge(request, cartridge_id: int):
    """流式导出卡带为 .spritedeck 离线归档包"""
    cartridge = (
        Cartridge.objects.select_related("owner", "latest_release")
        .filter(id=cartridge_id)
        .first()
    )
    if cartridge is None:
        return JsonResponse({"error": "卡带不存在"}, status=404)
    if not cartridge.latest_release_id:
        return JsonResponse({"error": "该卡带尚未发布任何版本快照，暂无法导出"}, status=400)

    allowed, err = can_export_cartridge(request.user, cartridge)
    if not allowed:
        return JsonResponse({"error": err}, status=403)

    release, err_resp = _resolve_export_target_release(
        cartridge,
        request.GET.get("release_id") or "",
    )
    if err_resp is not None:
        return err_resp
    if release is None:
        return JsonResponse({"error": "该卡带暂无可导出的版本快照"}, status=400)

    profile = (request.GET.get("profile") or "").strip().lower()
    if profile == "light":
        include_raw_images = False
    elif profile == "full":
        include_raw_images = True
    else:
        include_raw_images = _parse_bool_flag(
            request.GET.get("include_raw_images") or request.GET.get("include_raw") or "",
            default=True,
        )

    author_label = request.GET.get("author_label") or ""
    try:
        return create_streaming_export_response(
            release,
            include_raw_images=include_raw_images,
            author_label=author_label,
        )
    except PermissionError as exc:
        return JsonResponse({"error": str(exc)}, status=403)
    except (ArchiveValidationError, ValueError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)


@csrf_exempt
@login_required_api
@require_http_methods(["POST"])
def api_import_inspect(request):
    """上传单文件或凭 staging_token 对 .spritedeck 离线包进行安全体检与预查重"""
    uploaded_file = request.FILES.get("file") or request.FILES.get("archive")
    created_staging_token = None
    staging_token = ""

    try:
        if uploaded_file is not None:
            staged = stage_single_upload(request.user, uploaded_file)
            staging_token = staged["staging_token"]
            created_staging_token = staging_token
            archive_path = resolve_staged_archive(request.user, staging_token)
        else:
            raw_token = (request.POST.get("staging_token") or "").strip()
            if not raw_token and request.body:
                try:
                    body = json.loads(request.body.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    return JsonResponse({"error": "无效的 JSON 请求体"}, status=400)
                if isinstance(body, dict):
                    raw_token = str(body.get("staging_token") or "").strip()
            if not raw_token:
                return JsonResponse({"error": "请上传 .spritedeck 文件或提供 staging_token"}, status=400)
            staging_token = raw_token
            archive_path = resolve_staged_archive(request.user, staging_token)

        report = inspect_spritedeck_archive(archive_path, user=request.user)
        return JsonResponse({
            "success": True,
            "staging_token": staging_token,
            "expires_in_seconds": STAGING_TTL_SECONDS,
            "inspection": report,
        })
    except PermissionError as exc:
        if created_staging_token:
            cleanup_staging(request.user, created_staging_token)
        return JsonResponse({"error": str(exc)}, status=403)
    except FileNotFoundError as exc:
        return JsonResponse({"error": str(exc)}, status=404)
    except ArchiveValidationError as exc:
        if created_staging_token:
            cleanup_staging(request.user, created_staging_token)
        return JsonResponse({"error": str(exc)}, status=400)


@csrf_exempt
@login_required_api
@require_http_methods(["POST"])
def api_import_upload_init(request):
    """初始化 .spritedeck 大文件分片上传会话"""
    try:
        data = parse_json_body(request, ArchiveUploadInitSchema, allow_empty=False)
    except SchemaValidationError as exc:
        return exc.to_response()

    try:
        session = init_chunked_upload(
            request.user,
            filename=data.filename,
            total_size=data.total_size,
            total_chunks=data.total_chunks,
            sha256=data.sha256,
        )
        return JsonResponse({
            "success": True,
            "expires_in_seconds": STAGING_TTL_SECONDS,
            **session,
        }, status=201)
    except PermissionError as exc:
        return JsonResponse({"error": str(exc)}, status=403)
    except ArchiveValidationError as exc:
        return JsonResponse({"error": str(exc)}, status=400)


@csrf_exempt
@login_required_api
@require_http_methods(["POST"])
def api_import_upload_chunk(request, staging_token: str):
    """上传 .spritedeck 单个分片"""
    raw_index = request.POST.get("chunk_index")
    if raw_index is None:
        raw_index = request.GET.get("chunk_index")
    try:
        chunk_index = int(str(raw_index).strip())
    except (TypeError, ValueError):
        return JsonResponse({"error": "chunk_index 必须为非负整数"}, status=400)

    uploaded_chunk = request.FILES.get("chunk") or request.FILES.get("file")
    if uploaded_chunk is None:
        return JsonResponse({"error": "请上传分片文件 (chunk)"}, status=400)

    try:
        res = save_chunk(request.user, staging_token, chunk_index, uploaded_chunk)
        return JsonResponse({
            "success": True,
            "received_bytes": res["chunk_size"],
            **res,
        })
    except PermissionError as exc:
        return JsonResponse({"error": str(exc)}, status=403)
    except FileNotFoundError as exc:
        return JsonResponse({"error": str(exc)}, status=404)
    except ArchiveValidationError as exc:
        return JsonResponse({"error": str(exc)}, status=400)


@csrf_exempt
@login_required_api
@require_http_methods(["POST"])
def api_import_upload_complete(request, staging_token: str):
    """流式按序合并已上传分片"""
    try:
        res = assemble_chunks(request.user, staging_token)
        archive_path = resolve_staged_archive(request.user, staging_token)
        report = inspect_spritedeck_archive(archive_path, user=request.user)
        return JsonResponse({
            "success": True,
            "expires_in_seconds": STAGING_TTL_SECONDS,
            "inspection": report,
            **res,
        })
    except PermissionError as exc:
        return JsonResponse({"error": str(exc)}, status=403)
    except FileNotFoundError as exc:
        return JsonResponse({"error": str(exc)}, status=404)
    except ArchiveValidationError as exc:
        return JsonResponse({"error": str(exc)}, status=400)


@csrf_exempt
@login_required_api
@require_http_methods(["DELETE"])
def api_import_upload_delete(request, staging_token: str):
    """取消并清理当前用户的分片上传暂存目录"""
    try:
        deleted = cleanup_staging(request.user, staging_token)
        return JsonResponse({"success": True, "deleted": deleted})
    except PermissionError as exc:
        return JsonResponse({"error": str(exc)}, status=403)
    except ArchiveValidationError as exc:
        return JsonResponse({"error": str(exc)}, status=400)


@csrf_exempt
@login_required_api
@require_http_methods(["POST"])
def api_import_commit(request):
    """提交导入暂存的 .spritedeck 离线包（挂载卡带或解包克隆至个人库）"""
    try:
        data = parse_json_body(request, ArchiveCommitSchema, allow_empty=False)
    except SchemaValidationError as exc:
        return exc.to_response()

    try:
        archive_path = resolve_staged_archive(request.user, data.staging_token)
        result = commit_spritedeck_import(
            request.user,
            archive_path,
            mode=data.mode,
            auto_mount=data.auto_mount,
        )
        if result.get("mode") == "mount_cartridge" and "slot" not in result:
            result["slot"] = result.get("install")
        cleanup_staging(request.user, data.staging_token)
        return JsonResponse(result)
    except PermissionError as exc:
        # 权限拒绝时保留暂存包，方便用户改选 mount_cartridge 模式重试
        return JsonResponse({"error": str(exc)}, status=403)
    except FileNotFoundError as exc:
        return JsonResponse({"error": str(exc)}, status=404)
    except (ArchiveValidationError, ValueError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
