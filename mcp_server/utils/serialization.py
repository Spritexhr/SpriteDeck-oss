# -*- coding: utf-8 -*-
"""
数据模型序列化与紧凑表示工具
"""
import datetime
import json
from decimal import Decimal
from typing import Any, Dict, List, Optional
from django.apps import apps
from django.db.models import Model
from django.db.models.fields.files import FieldFile

from mcp_server.config import CORE_MODELS


def get_model_cls(model_name: str) -> Optional[type[Model]]:
    """根据模型名获取模型类（大小写不敏感）"""
    # 1. 优先查核心业务模型
    for name, cls in CORE_MODELS.items():
        if name.lower() == model_name.strip().lower():
            return cls
    # 2. 全局 Django Apps 查找
    try:
        for model in apps.get_models():
            if model.__name__.lower() == model_name.strip().lower():
                return model
    except Exception:
        pass
    return None


class CompactJSONEncoder(json.JSONEncoder):
    """紧凑 JSON 序列化器，处理 Django 日期、Decimal、FieldFile 等"""

    def default(self, obj):
        if isinstance(obj, (datetime.date, datetime.datetime)):
            return obj.isoformat()
        if isinstance(obj, Decimal):
            return float(obj)
        if isinstance(obj, FieldFile):
            return obj.url if obj and hasattr(obj, "url") else str(obj or "")
        if isinstance(obj, Model):
            return {"id": obj.pk, "label": str(obj)[:50]}
        if hasattr(obj, "__str__"):
            return str(obj)
        return super().default(obj)


def truncate_value(val: Any, max_len: int = 80) -> Any:
    """智能截断文本，避免长题干与 LaTeX 爆上下文"""
    if isinstance(val, str) and len(val) > max_len:
        return val[:max_len] + f"...[共{len(val)}字]"
    return val


def serialize_model_instance(
    instance: Model,
    fields: Optional[List[str]] = None,
    truncate_len: int = 80,
    full: bool = False,
) -> Dict[str, Any]:
    """将模型实例序列化为紧凑字典"""
    data = {}
    if fields:
        for f in fields:
            if hasattr(instance, f):
                val = getattr(instance, f)
                if isinstance(val, Model):
                    data[f] = {"id": val.pk, "label": str(val)[:50]}
                elif hasattr(val, "all") and callable(val.all):  # m2m
                    data[f] = [
                        {"id": item.pk, "label": str(item)[:50]}
                        for item in val.all()[:5]
                    ]
                else:
                    data[f] = val if full else truncate_value(val, truncate_len)
        return data

    opts = instance._meta
    skip_types = (
        ("TextField", "ImageField", "FileField")
        if not full
        else ()
    )

    data["id"] = instance.pk
    for field in opts.fields:
        field_name = field.name
        if field_name == "id":
            continue
        field_type = field.get_internal_type()
        if field_type in skip_types and not full:
            raw_val = getattr(instance, field_name, None)
            if raw_val:
                data[field_name] = f"[{field_type}, 长度:{len(str(raw_val))}]"
            continue

        val = getattr(instance, field_name)
        if isinstance(val, Model):
            data[field_name] = {"id": val.pk, "label": str(val)[:40]}
        else:
            data[field_name] = val if full else truncate_value(val, truncate_len)

    return data
