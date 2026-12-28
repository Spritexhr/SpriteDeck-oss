# -*- coding: utf-8 -*-
"""
MCP 数据原子变更与原地自愈修复工具
支持 create, update, delete 并严格校验模型权限与执行数据库事务
"""
import asyncio
from typing import Any, Dict, Optional
from django.db import close_old_connections, models, transaction
from mcp.server.mcpserver import MCPServer

from apps.common.services.media_service import (
    MediaValidationError,
    assign_image_field,
    clear_image_field,
    resolve_media_source,
    rollback_created_files,
)
from mcp_server.auth import auth_manager
from mcp_server.protocol import MutateAction, TokenParam, tool_meta
from mcp_server.utils.responses import dumps, make_auth_error, make_perm_error
from mcp_server.utils.serialization import get_model_cls

# 模型专属图片字段别名（只在目标模型确实拥有对应字段且未同时提供主字段时生效）
_MODEL_IMAGE_ALIASES: Dict[str, Dict[str, str]] = {
    "ExamQuestion": {
        "raw_image_path": "raw_image",
        "diagram_image_path": "image",
        "answer_image_path": "answer_image",
    },
    "MistakeRecord": {
        "image_path": "custom_image",
        "image_base64": "custom_image",
    },
    "SubjectSpark": {
        "image_path": "image",
        "image_base64": "image",
    },
}


def _normalize_mutate_payload(model, raw_data: Dict[str, Any], *, include_text_aliases: bool) -> Dict[str, Any]:
    """统一处理通用字段别名与模型专属图片字段别名，主字段优先于别名。"""
    text_aliases = (
        {
            "reference_answer": "answer",
            "standard_answer": "answer",
            "solution": "answer",
            "ans": "answer",
            "explanation": "analysis",
            "parse": "analysis",
            "trap": "trap_analysis",
            "points": "score",
            "question_score": "score",
        }
        if include_text_aliases
        else {}
    )
    img_aliases = _MODEL_IMAGE_ALIASES.get(model.__name__, {})
    field_names = {f.name for f in model._meta.fields}

    normalized: Dict[str, Any] = {}
    # 先处理别名，再写入主字段名，确保显式主字段不会被别名覆盖
    for k, v in raw_data.items():
        if k in img_aliases and img_aliases[k] in field_names and img_aliases[k] not in raw_data:
            normalized[img_aliases[k]] = v
        elif k in text_aliases and text_aliases[k] not in raw_data:
            normalized[text_aliases[k]] = v
        else:
            normalized[k] = v
    return normalized


def register_mutation_tools(server: MCPServer) -> None:
    @server.tool(
        name="django_mutate",
        description=(
            "创建、更新或删除一条记录。action 只允许 create、update、delete。"
            "支持所有模型的图片字段（如 ExamQuestion.raw_image/image/answer_image、MistakeRecord.custom_image、SubjectSpark.image）："
            "传入 upload://<ticket>/<file_id>（推荐）、data:image/...;base64,...、纯 Base64 或媒体库相对路径时服务端自动校验并落盘，"
            "传入空字符串 \"\" 或 null 清空图片；非法 Base64 或不存在的路径会直接报错回滚，绝不存入无效路径字符串。"
            "删除进入回收站并返回 recycle_batch_id。误删用 django_recycle_list 与 django_recycle_restore，不要新建记录补救。"
        ),
        **tool_meta("创建、更新或删除记录", destructive=True),
    )
    async def django_mutate(
        action: MutateAction,
        model_name: str,
        id: Optional[int] = None,
        data: Optional[Dict[str, Any]] = None,
        token: TokenParam = None,
    ) -> str:
        def _sync():
            nonlocal data
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)

                model = get_model_cls(model_name)
                if not model:
                    return f"错误: 未找到模型 '{model_name}'"

                act = action.strip().lower()
                perm_action_map = {
                    "create": "add",
                    "update": "change",
                    "save": "change",
                    "delete": "delete",
                }
                req_action = perm_action_map.get(act)
                if not req_action:
                    return dumps(
                        {"success": False, "error": f"不支持的 action '{action}'，仅支持 create / update / delete"},
                    )

                allowed, perm_msg = auth_manager.check_model_perm(user, model, req_action)
                if not allowed:
                    return make_perm_error(perm_msg)

                data = data or {}

                try:
                    with rollback_created_files() as created_files:
                        with transaction.atomic():
                            opts = model._meta
                            field_names = [f.name for f in opts.fields]
                            m2m_names = [f.name for f in opts.many_to_many]

                            if act == "create":
                                m2m_data = {}
                                field_data = {}
                                pending_media = {}

                                field_dict = {f.name: f for f in opts.fields}
                                attname_dict = {f.attname: f for f in opts.fields}
                                normalized_data = _normalize_mutate_payload(model, data, include_text_aliases=False)

                                for k, v in normalized_data.items():
                                    if k in m2m_names:
                                        m2m_data[k] = v
                                    elif k in field_dict:
                                        f_obj = field_dict[k]
                                        if isinstance(f_obj, models.FileField):
                                            if v is None or (isinstance(v, str) and not v.strip()):
                                                continue
                                            pending_media[k] = resolve_media_source(
                                                v,
                                                user=user,
                                                label=f"{model.__name__}.{k}",
                                                allow_local_fs=False,
                                                prefer_existing_rel=True,
                                            )
                                        elif f_obj.is_relation and isinstance(v, (int, str)) and str(v).isdigit():
                                            field_data[f_obj.attname] = int(v)
                                        else:
                                            field_data[k] = v
                                    elif k in attname_dict:
                                        field_data[k] = v
                                    else:
                                        field_data[k] = v

                                from apps.curriculum.models import Chapter, Subject

                                PERSONAL_TENANT_MODELS = {
                                    "MistakeRecord",
                                    "MistakeSource",
                                    "SubjectSpark",
                                    "StudyDailyLog",
                                    "ExamCountdownConfig",
                                    "MindMap",
                                }

                                # 学科归属与授权校验：
                                # 1. 学员个人学习档案模型不受学科管辖限制；
                                # 2. 学科所有者 (subject.owner_id == user.id) 直接放行，他人私有学科明确拒绝；
                                # 3. 含 chapter 外键的模型 (如 KnowledgePoint) 联动核验 chapter.subject；
                                # 4. CartridgeShareCode 联动核验 cartridge.owner。
                                if model.__name__ == "CartridgeShareCode" and not user.is_superuser:
                                    from apps.cartridges.models import Cartridge
                                    target_cart = field_data.get("cartridge")
                                    if not isinstance(target_cart, Cartridge):
                                        cart_pk = field_data.get("cartridge_id") or target_cart
                                        target_cart = Cartridge.objects.filter(pk=cart_pk).first() if cart_pk else None
                                    if not target_cart or target_cart.owner_id != user.id:
                                        return dumps({"success": False, "error": f"【安全越权拦截】用户 '{user.username}' 无权为他人卡带创建分享口令。"})
                                elif model.__name__ not in PERSONAL_TENANT_MODELS:
                                    target_subj = None
                                    if "subject" in field_data and isinstance(field_data["subject"], Subject):
                                        target_subj = field_data["subject"]
                                    elif "subject_id" in field_data and field_data["subject_id"]:
                                        target_subj = Subject.objects.filter(pk=field_data["subject_id"]).first()
                                    elif "subject" in field_data and field_data["subject"]:
                                        target_subj = Subject.objects.filter(pk=field_data["subject"]).first()
                                    elif "chapter" in field_data or "chapter_id" in field_data:
                                        target_chap = field_data.get("chapter")
                                        if not isinstance(target_chap, Chapter):
                                            chap_pk = field_data.get("chapter_id") or target_chap
                                            target_chap = Chapter.objects.select_related("subject").filter(pk=chap_pk).first() if chap_pk else None
                                        target_subj = getattr(target_chap, "subject", None) if target_chap else None

                                    if target_subj:
                                        is_subj_allowed, subj_err = auth_manager.check_subject_access(user, target_subj)
                                        if not is_subj_allowed:
                                            return dumps({"success": False, "error": subj_err})

                                # 强制绑定当前操作用户为归属者/创建者，杜绝伪造公共或他人身份
                                if "owner" in field_names:
                                    field_data.pop("owner_id", None)
                                    field_data["owner"] = user
                                if "user" in field_names:
                                    field_data.pop("user_id", None)
                                    field_data["user"] = user
                                if "created_by" in field_names:
                                    field_data.pop("created_by_id", None)
                                    field_data["created_by"] = user

                                instance = model(**field_data)
                                media_fields: Dict[str, str] = {}
                                for media_key, resolved_media in pending_media.items():
                                    saved_name = assign_image_field(
                                        instance,
                                        media_key,
                                        resolved_media,
                                        created_files=created_files,
                                    )
                                    media_fields[media_key] = saved_name
                                instance.save()

                                for m_name, ids in m2m_data.items():
                                    if isinstance(ids, list):
                                        getattr(instance, m_name).set(ids)

                                resp_payload: Dict[str, Any] = {
                                    "success": True,
                                    "action": "created",
                                    "model": model.__name__,
                                    "id": instance.pk,
                                }
                                if media_fields:
                                    resp_payload["media_fields"] = media_fields
                                return dumps(resp_payload)

                            elif act in ("update", "save"):
                                if not id:
                                    return dumps({"success": False, "error": "更新操作必须提供 id"})
                                try:
                                    instance = model.objects.get(pk=id)
                                except model.DoesNotExist:
                                    return dumps(
                                        {"success": False, "error": f"ID {id} 的 {model.__name__} 记录不存在"},
                                    )

                                # 租户与学科安全隔离：
                                # 1. 超级管理员可直接修改；
                                # 2. 个人学习档案记录严格校验归属人 user/created_by；
                                # 3. UserCartridgeInstall 限制 user == user；
                                # 4. CartridgeShareCode 限制 cartridge.owner == user；
                                # 5. 含 owner 字段的模型 (Subject/ExamPaperCategory/ExamPaper/ExamQuestion/Cartridge) 限制 owner == user；
                                # 6. 含 subject / chapter 外键的模型 (如 Chapter/KnowledgePoint) 限制所属学科 owner == user。
                                PERSONAL_TENANT_MODELS = {
                                    "MistakeRecord",
                                    "MistakeSource",
                                    "SubjectSpark",
                                    "StudyDailyLog",
                                    "ExamCountdownConfig",
                                    "MindMap",
                                }
                                if not user.is_superuser:
                                    if model.__name__ in PERSONAL_TENANT_MODELS:
                                        owner = getattr(instance, "user", None) or getattr(instance, "created_by", None)
                                        if owner is None:
                                            return dumps(
                                                {"success": False, "error": f"【安全越权拦截】用户 '{user.username}' 无权修改系统公共预设模板（ID: {id}）！"},
                                            )
                                        elif owner.id != user.id:
                                            return dumps(
                                                {"success": False, "error": f"【安全越权拦截】用户 '{user.username}' 无权修改属于用户 '{owner.username}' 的记录（ID: {id}）！"},
                                            )
                                    elif model.__name__ == "UserCartridgeInstall":
                                        if instance.user_id != user.id:
                                            return dumps(
                                                {"success": False, "error": f"【安全越权拦截】用户 '{user.username}' 无权修改他人的卡带槽位（ID: {id}）！"},
                                            )
                                    elif model.__name__ == "CartridgeShareCode":
                                        if instance.cartridge.owner_id != user.id:
                                            return dumps(
                                                {"success": False, "error": f"【安全越权拦截】用户 '{user.username}' 无权修改他人卡带的分享口令（ID: {id}）！"},
                                            )
                                    elif "owner" in field_names:
                                        if getattr(instance, "owner_id", None) != user.id:
                                            return dumps(
                                                {"success": False, "error": f"【安全越权拦截】用户 '{user.username}' 无权修改不属于您的 {model.__name__}（ID: {id}）！"},
                                            )
                                    elif "subject" in field_names:
                                        subj_obj = getattr(instance, "subject", None)
                                        if subj_obj is None or getattr(subj_obj, "owner_id", None) != user.id:
                                            return dumps(
                                                {"success": False, "error": f"【安全越权拦截】用户 '{user.username}' 无权修改不属于您私有学科的 {model.__name__}（ID: {id}）！"},
                                            )
                                    elif "chapter" in field_names:
                                        chap_obj = getattr(instance, "chapter", None)
                                        subj_obj = getattr(chap_obj, "subject", None) if chap_obj is not None else None
                                        if subj_obj is None or getattr(subj_obj, "owner_id", None) != user.id:
                                            return dumps(
                                                {"success": False, "error": f"【安全越权拦截】用户 '{user.username}' 无权修改不属于您私有学科的 {model.__name__}（ID: {id}）！"},
                                            )
                                    else:
                                        owner = getattr(instance, "user", None) or getattr(instance, "created_by", None)
                                        if owner is not None and owner.id != user.id:
                                            owner_desc = f"用户 '{owner.username}'"
                                            return dumps(
                                                {"success": False, "error": f"【安全越权拦截】用户 '{user.username}' 无权修改属于 {owner_desc} 的记录（ID: {id}）！"},
                                            )

                                normalized_data = _normalize_mutate_payload(model, data, include_text_aliases=True)
                                if not user.is_superuser:
                                    # 禁止非超管篡改归属字段
                                    for protected_field in ("owner", "owner_id", "user", "user_id", "created_by", "created_by_id"):
                                        normalized_data.pop(protected_field, None)
                                    # 若迁移 subject / chapter / cartridge，必须校验目标仍归当前用户所有
                                    if ("subject" in normalized_data or "subject_id" in normalized_data) and model.__name__ not in PERSONAL_TENANT_MODELS:
                                        from apps.curriculum.models import Subject
                                        new_subj_val = normalized_data.get("subject", normalized_data.get("subject_id"))
                                        new_subj = new_subj_val if isinstance(new_subj_val, Subject) else Subject.objects.filter(pk=new_subj_val).first()
                                        if not new_subj or new_subj.owner_id != user.id:
                                            return dumps({"success": False, "error": f"【安全越权拦截】不能将 {model.__name__} 转移到他人或无主学科！"})
                                    if ("chapter" in normalized_data or "chapter_id" in normalized_data) and model.__name__ not in PERSONAL_TENANT_MODELS:
                                        from apps.curriculum.models import Chapter
                                        new_chap_val = normalized_data.get("chapter", normalized_data.get("chapter_id"))
                                        new_chap = new_chap_val if isinstance(new_chap_val, Chapter) else Chapter.objects.select_related("subject").filter(pk=new_chap_val).first()
                                        new_subj = getattr(new_chap, "subject", None) if new_chap else None
                                        if not new_subj or new_subj.owner_id != user.id:
                                            return dumps({"success": False, "error": f"【安全越权拦截】不能将 {model.__name__} 转移到他人或无主学科章节！"})
                                    if model.__name__ == "CartridgeShareCode" and ("cartridge" in normalized_data or "cartridge_id" in normalized_data):
                                        from apps.cartridges.models import Cartridge
                                        new_cart_val = normalized_data.get("cartridge", normalized_data.get("cartridge_id"))
                                        new_cart = new_cart_val if isinstance(new_cart_val, Cartridge) else Cartridge.objects.filter(pk=new_cart_val).first()
                                        if not new_cart or new_cart.owner_id != user.id:
                                            return dumps({"success": False, "error": "【安全越权拦截】不能将分享口令转移到他人卡带！"})

                                field_dict = {f.name: f for f in opts.fields}
                                attname_dict = {f.attname: f for f in opts.fields}

                                applied_fields = []
                                media_fields = {}
                                for k, v in normalized_data.items():
                                    if k in m2m_names:
                                        if isinstance(v, list):
                                            getattr(instance, k).set(v)
                                            applied_fields.append(k)
                                    elif k in field_dict:
                                        f_obj = field_dict[k]
                                        if isinstance(f_obj, models.FileField):
                                            if v is None or (isinstance(v, str) and not v.strip()):
                                                clear_image_field(instance, k)
                                                media_fields[k] = ""
                                            else:
                                                resolved_media = resolve_media_source(
                                                    v,
                                                    user=user,
                                                    label=f"{model.__name__}.{k}",
                                                    allow_local_fs=False,
                                                    prefer_existing_rel=True,
                                                )
                                                saved_name = assign_image_field(
                                                    instance,
                                                    k,
                                                    resolved_media,
                                                    created_files=created_files,
                                                )
                                                media_fields[k] = saved_name
                                            applied_fields.append(k)
                                        elif f_obj.is_relation and isinstance(v, (int, str)) and str(v).isdigit():
                                            setattr(instance, f_obj.attname, int(v))
                                            applied_fields.append(k)
                                        else:
                                            setattr(instance, k, v)
                                            applied_fields.append(k)
                                    elif k in attname_dict:
                                        setattr(instance, k, v)
                                        applied_fields.append(k)

                                instance.save()

                                resp_payload = {
                                    "success": True,
                                    "action": "updated",
                                    "model": model.__name__,
                                    "id": instance.pk,
                                    "applied_fields": applied_fields,
                                }
                                if media_fields:
                                    resp_payload["media_fields"] = media_fields
                                return dumps(resp_payload)

                            elif act == "delete":
                                if not id:
                                    return dumps({"success": False, "error": "删除操作必须提供 id"})
                                try:
                                    instance = model.objects.get(pk=id)
                                except model.DoesNotExist:
                                    return dumps(
                                        {"success": False, "error": f"ID {id} 的 {model.__name__} 记录不存在"},
                                    )

                                # 租户强安全：非超级管理员只能删除归属于自己的记录，严禁删除他人或无主记录
                                PERSONAL_TENANT_MODELS = {
                                    "MistakeRecord",
                                    "MistakeSource",
                                    "SubjectSpark",
                                    "StudyDailyLog",
                                    "ExamCountdownConfig",
                                    "MindMap",
                                }
                                if not user.is_superuser:
                                    if model.__name__ == "UserCartridgeInstall":
                                        if instance.user_id != user.id:
                                            return dumps(
                                                {"success": False, "error": f"【安全越权拦截】用户 '{user.username}' 无权删除他人的卡带槽位（ID: {id}）！"},
                                            )
                                    elif model.__name__ == "CartridgeShareCode":
                                        if instance.cartridge.owner_id != user.id:
                                            return dumps(
                                                {"success": False, "error": f"【安全越权拦截】用户 '{user.username}' 无权删除他人卡带的分享口令（ID: {id}）！"},
                                            )
                                    elif "owner" in field_names:
                                        if getattr(instance, "owner_id", None) != user.id:
                                            return dumps(
                                                {"success": False, "error": f"【安全越权拦截】用户 '{user.username}' 无权删除不属于您的 {model.__name__}（ID: {id}）！"},
                                            )
                                    elif "subject" in field_names and model.__name__ not in PERSONAL_TENANT_MODELS:
                                        subj_obj = getattr(instance, "subject", None)
                                        if subj_obj is None or getattr(subj_obj, "owner_id", None) != user.id:
                                            return dumps(
                                                {"success": False, "error": f"【安全越权拦截】用户 '{user.username}' 无权删除不属于您私有学科的 {model.__name__}（ID: {id}）！"},
                                            )
                                    elif "chapter" in field_names and model.__name__ not in PERSONAL_TENANT_MODELS:
                                        chap_obj = getattr(instance, "chapter", None)
                                        subj_obj = getattr(chap_obj, "subject", None) if chap_obj is not None else None
                                        if subj_obj is None or getattr(subj_obj, "owner_id", None) != user.id:
                                            return dumps(
                                                {"success": False, "error": f"【安全越权拦截】用户 '{user.username}' 无权删除不属于您私有学科的 {model.__name__}（ID: {id}）！"},
                                            )
                                    else:
                                        owner = getattr(instance, "user", None) or getattr(instance, "created_by", None)
                                        if owner is None or owner.id != user.id:
                                            owner_desc = "公共标准历史真题库" if owner is None else f"用户 '{owner.username}'"
                                            return dumps(
                                                {"success": False, "error": f"【安全越权拦截】用户 '{user.username}' 无权删除属于 {owner_desc} 的记录（ID: {id}）！"},
                                            )

                                # 错题本删除强规则：只要错题本下含有错题，严禁删除，除非移除所有错题
                                if model.__name__ == "MistakeSource":
                                    mistake_count = getattr(instance, "mistakes", None).count() if hasattr(instance, "mistakes") else 0
                                    if mistake_count > 0:
                                        return dumps(
                                            {
                                                "success": False,
                                                "error": f"【防护拦截】无法删除错题本【{instance.name}】：该题本下当前仍含有 {mistake_count} 道错题！必须先清空或转移所有错题后方可删除。",
                                            },
                                        )

                                from django.db.models import ProtectedError
                                from apps.common.services.recycle_service import RecycleError, recycle_delete
                                try:
                                    batch = recycle_delete(instance, user=user, source="mcp_mutate")
                                except ProtectedError as pe:
                                    return dumps(
                                        {
                                            "success": False,
                                            "error": f"【级联保护拦截】无法删除：存在关联数据保护 ({pe})！必须先移除所有关联数据。",
                                        },
                                    )
                                except RecycleError as exc:
                                    return dumps(
                                        {"success": False, "error": str(exc)},
                                    )

                                return dumps(
                                    {
                                        "success": True,
                                        "action": "deleted",
                                        "model": model.__name__,
                                        "id": id,
                                        "recycle_batch_id": batch.id,
                                    },
                                )
                except MediaValidationError as exc:
                    return dumps({"success": False, "error": str(exc)})
                except Exception as e:
                    return dumps({"success": False, "error": f"变更执行异常: {type(e).__name__}: {e}"})
            finally:
                close_old_connections()

        return await asyncio.to_thread(_sync)
