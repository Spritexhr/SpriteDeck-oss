# -*- coding: utf-8 -*-
from django.apps import AppConfig
from django.db.backends.signals import connection_created


def configure_sqlite_connection(sender, connection, **kwargs):
    """为 SQLite 底层连接全局注入 WAL 模式与高并发防死锁参数"""
    if connection.vendor == 'sqlite':
        try:
            with connection.cursor() as cursor:
                # 启用 WAL 模式 (允许并发读与单写共存)
                cursor.execute("PRAGMA journal_mode = WAL;")
                # NORMAL 模式：兼顾崩溃一致性与高性能，显著减少 fsync 损耗
                cursor.execute("PRAGMA synchronous = NORMAL;")
                # 30秒忙等待超时
                cursor.execute("PRAGMA busy_timeout = 30000;")
                # 64MB 内存缓存加速
                cursor.execute("PRAGMA cache_size = -64000;")
                # 临时表存入内存
                cursor.execute("PRAGMA temp_store = MEMORY;")
                # 引擎每 1000 页自动在后台被动合并，彻底杜绝高频独占截断
                cursor.execute("PRAGMA wal_autocheckpoint = 1000;")
        except Exception:
            pass


class CommonConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.common'
    verbose_name = '通用系统支持'

    def ready(self):
        connection_created.connect(configure_sqlite_connection)
