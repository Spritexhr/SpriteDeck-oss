# -*- coding: utf-8 -*-
"""
公共 API 数据校验与 Schema 工具层 (基于 Pydantic v2)

提供统一的 JSON 请求体解析、Query 参数解析、标准 400 错误响应转换，
以及适用于 Django HttpRequest 的常见表单/查询参数清洗验证器。
"""
import json
from typing import Annotated, Any, Optional, TypeVar

from django.http import JsonResponse
from pydantic import BaseModel, BeforeValidator, ValidationError

T = TypeVar("T", bound=BaseModel)


class SchemaValidationError(Exception):
    """Pydantic 请求参数校验失败时抛出的统一业务异常"""

    def __init__(self, message: str, details: Optional[list[dict[str, Any]]] = None):
        super().__init__(message)
        self.message = message
        self.details = details or []

    def to_response(self, status: int = 400) -> JsonResponse:
        """转换为标准 JSON 错误响应（保留前端通用的 error 字段并附带 details 明细）"""
        payload: dict[str, Any] = {"error": self.message}
        if self.details:
            payload["details"] = self.details
        return JsonResponse(payload, status=status)


def _humanize_error_item(err: dict[str, Any]) -> tuple[str, str]:
    """将单条 Pydantic ErrorDetails 转换为对用户友好的中文描述"""
    loc = ".".join(str(part) for part in err.get("loc", ()))
    err_type = err.get("type", "")
    raw_msg = str(err.get("msg", "参数校验失败"))
    ctx = err.get("ctx") or {}

    # 自定义 validator 抛出的中文 ValueError，去掉 Pydantic 自动拼接的前缀
    if raw_msg.startswith("Value error, "):
        msg = raw_msg[len("Value error, "):]
        return loc, msg

    if err_type == "missing":
        return loc, f"缺少必填参数「{loc}」" if loc else "缺少必填参数"
    if err_type in ("int_parsing", "int_type"):
        return loc, f"参数「{loc}」必须为整数" if loc else "参数必须为整数"
    if err_type in ("bool_parsing", "bool_type"):
        return loc, f"参数「{loc}」必须为布尔值" if loc else "参数必须为布尔值"
    if err_type == "dict_type":
        return loc, f"参数「{loc}」必须为 JSON 对象" if loc else "参数必须为 JSON 对象"
    if err_type == "string_type":
        return loc, f"参数「{loc}」必须为字符串" if loc else "参数必须为字符串"
    if err_type == "greater_than_equal":
        ge = ctx.get("ge")
        return loc, f"参数「{loc}」不能小于 {ge}" if loc else f"参数不能小于 {ge}"
    if err_type == "less_than_equal":
        le = ctx.get("le")
        return loc, f"参数「{loc}」不能大于 {le}" if loc else f"参数不能大于 {le}"
    if err_type == "string_too_short":
        min_len = ctx.get("min_length")
        return loc, f"参数「{loc}」长度不能少于 {min_len}" if loc else f"参数长度不能少于 {min_len}"
    if err_type == "string_too_long":
        max_len = ctx.get("max_length")
        return loc, f"参数「{loc}」长度不能超过 {max_len}" if loc else f"参数长度不能超过 {max_len}"
    if err_type == "literal_error":
        expected = ctx.get("expected", "")
        return loc, f"参数「{loc}」取值无效，可选值: {expected}" if loc else f"参数取值无效，可选值: {expected}"

    return loc, f"参数「{loc}」无效: {raw_msg}" if loc else raw_msg


def format_pydantic_error(exc: ValidationError) -> tuple[str, list[dict[str, Any]]]:
    """将 Pydantic ValidationError 格式化为 (主错误文案, 字段明细列表)"""
    details: list[dict[str, Any]] = []
    for err in exc.errors():
        field, msg = _humanize_error_item(err)
        details.append({
            "field": field,
            "message": msg,
            "type": err.get("type", ""),
        })

    summary = details[0]["message"] if details else "请求参数校验失败"
    return summary, details


def parse_json_body(request, schema_cls: type[T], *, allow_empty: bool = True) -> T:
    """
    解析并校验 Django HttpRequest 的 JSON 请求体

    参数:
      - request: Django HttpRequest
      - schema_cls: 目标 Pydantic BaseModel 子类
      - allow_empty: 当请求体为空时是否按空对象 `{}` 解析（默认允许，适合全可选字段的 PATCH/POST）
    """
    body_bytes = getattr(request, "body", b"")
    if not body_bytes or not body_bytes.strip():
        if allow_empty:
            raw: Any = {}
        else:
            raise SchemaValidationError("请求体不能为空")
    else:
        try:
            raw = json.loads(body_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise SchemaValidationError("无效的 JSON 请求体")

    if not isinstance(raw, dict):
        raise SchemaValidationError("JSON 请求体必须为对象")

    try:
        return schema_cls.model_validate(raw)
    except ValidationError as exc:
        message, details = format_pydantic_error(exc)
        raise SchemaValidationError(message, details)


def parse_query_params(request, schema_cls: type[T]) -> T:
    """解析并校验 Django HttpRequest.GET 查询参数"""
    raw = {k: v for k, v in request.GET.items()}
    try:
        return schema_cls.model_validate(raw)
    except ValidationError as exc:
        message, details = format_pydantic_error(exc)
        raise SchemaValidationError(message, details)


# ==============================================================================
# 通用字段清洗与类型转换验证器（用于 Query 与 JSON 表单兼容）
# ==============================================================================

def coerce_optional_int(value: Any) -> Optional[int]:
    """将空字符串/None 转为 None；将整数或纯数字字符串转为 int；拒绝布尔值与非法字符串"""
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError("参数必须为整数")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        cleaned = value.strip()
        if cleaned == "":
            return None
        try:
            return int(cleaned)
        except ValueError:
            raise ValueError("参数必须为整数")
    raise ValueError("参数必须为整数")


def coerce_strict_int(value: Any) -> Any:
    """用于必填或带默认值的整数字段：拒绝布尔值，允许空字符串回退由调用方处理"""
    if isinstance(value, bool):
        raise ValueError("参数必须为整数")
    if isinstance(value, str):
        cleaned = value.strip()
        try:
            return int(cleaned)
        except ValueError:
            raise ValueError("参数必须为整数")
    return value


def coerce_optional_bool(value: Any) -> Optional[bool]:
    """将常见前端 Query/JSON 布尔值（1/0/true/false/yes/no）转为 bool，空字符串转为 None"""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        cleaned = value.strip().lower()
        if cleaned == "":
            return None
        if cleaned in ("1", "true", "yes"):
            return True
        if cleaned in ("0", "false", "no"):
            return False
    raise ValueError("布尔参数必须为 true/false 或 1/0")


def coerce_optional_stripped_str(value: Any) -> Optional[str]:
    """将 None 或纯空白字符串转为 None，否则返回去首尾空白后的字符串"""
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned if cleaned else None


def coerce_stripped_str(value: Any) -> str:
    """将 None 视为空串，其他转为去首尾空白的字符串"""
    if value is None:
        return ""
    return str(value).strip()


OptionalInt = Annotated[Optional[int], BeforeValidator(coerce_optional_int)]
StrictInt = Annotated[int, BeforeValidator(coerce_strict_int)]
OptionalBool = Annotated[Optional[bool], BeforeValidator(coerce_optional_bool)]
OptionalStrippedStr = Annotated[Optional[str], BeforeValidator(coerce_optional_stripped_str)]
StrippedStr = Annotated[str, BeforeValidator(coerce_stripped_str)]
