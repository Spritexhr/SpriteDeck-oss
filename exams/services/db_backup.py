# -*- coding: utf-8 -*-
"""生产 SQLite 在线备份。测试库与内存库跳过。"""
import os
import sqlite3
from datetime import datetime

from django.conf import settings


def backup_default_sqlite():
    """
    用 SQLite backup API 把当前默认库复制到 data/backups/。
    备份失败时抛出异常，调用方不得继续改库。
    """
    db_path = str(settings.DATABASES["default"]["NAME"])
    if not db_path or db_path == ":memory:" or "mode=memory" in db_path:
        return None
    if not os.path.isfile(db_path):
        return None
    if os.path.basename(db_path).startswith("test_"):
        return None

    backup_dir = os.path.join(str(settings.BASE_DIR), "data", "backups")
    os.makedirs(backup_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = os.path.join(backup_dir, f"db_backup_{stamp}.sqlite3")

    source = sqlite3.connect(db_path)
    try:
        target = sqlite3.connect(dest)
        try:
            source.backup(target)
        finally:
            target.close()
    except Exception:
        if os.path.isfile(dest):
            os.remove(dest)
        raise
    finally:
        source.close()
    return dest
