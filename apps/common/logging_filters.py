# -*- coding: utf-8 -*-
"""
纯轻量日志上下文过滤器与线程本地变量
不依赖任何 Django ORM / App 模块，确保在 django.setup() logging 初始化阶段安全加载
"""
import logging
import threading

_request_locals = threading.local()


class RequestContextFilter(logging.Filter):
    """
    链路追踪过滤器：
    在日志输出时自动提取当前线程中的 trace_id, user, client_ip，
    若不存在则提供安全默认值，杜绝 KeyError 异常。
    """
    def filter(self, record):
        record.trace_id = getattr(_request_locals, 'trace_id', 'no_trace')
        record.user = getattr(_request_locals, 'user', 'anonymous')
        record.client_ip = getattr(_request_locals, 'client_ip', '-')
        return True
