# -*- coding: utf-8 -*-
"""
Cursor 客户端可见的 MCP 协议表面。

工具注解、参数说明，以及把业务失败标成协议级 isError。
凭证仍由 HTTP Authorization 进入请求上下文，不在这里签发或回显。
"""
import json
from typing import Annotated, Any, Dict, Literal, Optional, Union

from mcp.types import CallToolResult, ToolAnnotations
from pydantic import Field

# 公开 tools/list 不暴露任意表达式求值。函数仍注册在服务端，供直接排障调用。
HIDDEN_FROM_CLIENT = frozenset({"django_eval_orm"})

TOKEN_PARAM_DESCRIPTION = "留空。凭证已在连接的 Authorization 头里，不要填写 token、账号或密码。"

TokenParam = Annotated[
    Optional[str],
    Field(description=TOKEN_PARAM_DESCRIPTION),
]

QueryFilters = Annotated[
    Optional[Dict[str, Any]],
    Field(
        description=(
            "字段查找，只使用 django_describe_model 返回的字段名。"
            "真题认卷用 paper_category 和 paper_sequence，或 paper__category__name 与 paper__sequence。"
            "科目加 year 不能指定一张卷。错题等其他模型仍可按 mastery_level__lte 这类字段过滤。"
        )
    ),
]

QueryLimit = Annotated[
    int,
    Field(description="返回条数，默认 5，最大 20。超出范围时服务端夹到 1 到 20。"),
]

PaperCategoryParam = Annotated[
    Optional[str],
    Field(
        description=(
            "这一张卷的试卷类别。必须是该科目已有类别，例如数学2真题、政治真题、2027肖秀荣8套模拟卷。"
            "没有 question_id 时必须和 paper_sequence 一起传。科目加年份不能代替一张卷。"
        )
    ),
]

PaperSequenceParam = Annotated[
    Optional[str],
    Field(
        description=(
            "这一张卷的卷次。真题类别填年份，如 2026；模拟卷填该类别已有卷次，如第一套。"
            "没有 question_id 时必须和 paper_category 一起传。"
        )
    ),
]

PaperIdParam = Annotated[
    Optional[int],
    Field(description="这一张卷的试卷主键。传入后可不再传 paper_category 和 paper_sequence，且必须属于本次科目。"),
]

CreateMissingChapterParam = Annotated[
    bool,
    Field(
        description=(
            "布尔值，默认 false，不新建章节。"
            "chapter 或 chapter_name 对不上已有章节时直接报错，不写入题目。"
            "只有显式传 true 才按名称新建章节，并在响应的 created_chapter_ids 里返回新建章节主键。"
        )
    ),
]

MapIdParam = Annotated[
    Optional[Union[int, str]],
    Field(
        description=(
            "导图编号，可以是数字，也可以是字符串。"
            "自定义导图传数字，例如 12。系统导图传 django_mindmap_get 返回的字符串，例如 system-4。"
            "update 与 node_mistakes 都接受 system-4 这种字符串。"
        )
    ),
]

MistakePayload = Annotated[
    Dict[str, Any],
    Field(
        description=(
            "错题字段。content 或 custom_content 是题干；也可以只传 image_path 原图，二者至少有一个。"
            "subject 或 subject_name 是科目；chapter 或 chapter_name 是章节；knowledge_points 是考点名列表。"
            "answer、custom_answer、analysis、trap_analysis 是答案与解析；传了 custom_answer 会原样保存。"
            "source、source_category 或 source_id 是错题本来源，都不传则不挂来源。"
            "error_reason_type、my_mistake_detail、takeaway_notes、mastery_level、is_starred 是复盘字段。"
            "question_number、year、question_type 可选。空对象且没有图片不会建记录。记录归当前调用者。"
        )
    ),
]

MutateAction = Annotated[
    Literal["create", "update", "delete"],
    Field(description="只允许 create、update、delete。delete 进入回收站并返回 recycle_batch_id。"),
]

MindmapAction = Annotated[
    Literal["create", "save", "update", "delete", "link_mistake", "node_mistakes"],
    Field(
        description=(
            "create 新建；save 或 update 保存结构；delete 删除；"
            "link_mistake 把错题绑到考点；node_mistakes 查看节点上的错题。"
        )
    ),
]

ImagePath = Annotated[
    Optional[str],
    Field(
        description=(
            "错题原图。优先传 django_create_upload_session / POST /uploads 返回的 upload://<ticket>/<file_id> 短引用（零 Token 推荐）；"
            "也支持 data:image/jpeg;base64,...、纯 Base64 或服务端媒体库路径（如 /app/media/mistakes/images/...）。"
            "不要传调用方本机绝对路径，服务端读不到该文件。"
        )
    ),
]

AnswerImageParam = Annotated[
    Optional[str],
    Field(
        description=(
            "答案配图/手写演算图。支持 upload://<ticket>/<file_id> 暂存引用（推荐）、"
            "data:image/...;base64,...、纯 Base64 或媒体库相对路径；传空字符串 \"\" 可清空已有配图。"
        )
    ),
]

UploadTicketParam = Annotated[
    str,
    Field(description="django_create_upload_session 或 POST /uploads 返回的上传票据 ticket_id。"),
]

_ERROR_PREFIXES = (
    "错误:",
    "错误：",
    "【权限拒绝】",
    "【安全越权拦截】",
    "导出失败:",
    "导出失败：",
    "求值异常:",
    "求值异常：",
)


def tool_meta(
    title: str,
    *,
    read_only: bool = False,
    destructive: bool = False,
    idempotent: bool = False,
) -> dict[str, Any]:
    """生成 @server.tool 需要的中文标题与行为注解。封闭题库，不标记为开放世界。"""
    return {
        "title": title,
        "annotations": ToolAnnotations(
            title=title,
            read_only_hint=read_only,
            destructive_hint=False if read_only else destructive,
            idempotent_hint=False if read_only else idempotent,
            open_world_hint=False,
        ),
    }


def payload_is_failure(text: str) -> bool:
    """业务失败仍用原来的 JSON 或短句，但要让 Cursor 把这次调用标成失败。"""
    stripped = (text or "").strip()
    if not stripped:
        return False
    if stripped.startswith(_ERROR_PREFIXES):
        return True
    if not stripped.startswith("{") and not stripped.startswith("["):
        return False
    try:
        data = json.loads(stripped)
    except json.JSONDecodeError:
        return False
    if not isinstance(data, dict):
        return False
    if data.get("success") is False:
        return True
    return data.get("error_type") in {"AUTHENTICATION_REQUIRED", "PERMISSION_DENIED"}


def _result_text(result: CallToolResult) -> str:
    parts: list[str] = []
    for block in result.content or []:
        text = getattr(block, "text", None)
        if isinstance(text, str):
            parts.append(text)
    return "\n".join(parts)


def apply_cursor_surface(server: Any) -> None:
    """公开工具列表去掉求值工具，并把业务失败标成 isError。"""
    original_list = server.list_tools
    original_call = server.call_tool

    async def list_tools():
        tools = await original_list()
        return [tool for tool in tools if tool.name not in HIDDEN_FROM_CLIENT]

    async def call_tool(name, arguments, context=None):
        result = await original_call(name, arguments, context)
        if isinstance(result, CallToolResult) and not result.is_error:
            if payload_is_failure(_result_text(result)):
                result.is_error = True
        return result

    server.list_tools = list_tools
    server.call_tool = call_tool
