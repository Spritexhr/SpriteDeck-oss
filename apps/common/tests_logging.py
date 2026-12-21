# -*- coding: utf-8 -*-
import logging
from django.test import TestCase, RequestFactory
from django.contrib.auth import get_user_model
from django.http import HttpResponse
from apps.common.middleware import RequestLogMiddleware
from apps.common.logging_filters import _request_locals, RequestContextFilter

User = get_user_model()


class LoggingSystemTestCase(TestCase):
    """测试日志系统中间件与链路追踪过滤器"""

    def setUp(self):
        self.factory = RequestFactory()
        self.middleware = RequestLogMiddleware(lambda req: HttpResponse("OK"))
        self.user = User.objects.create_user(username="test_logger_user", password="password123")

    def test_request_log_middleware_trace_id_generation(self):
        """测试中间件自动生成 trace_id 并注入响应头与上下文"""
        request = self.factory.get("/api/v1/health/")
        response = self.middleware(request)

        self.assertEqual(response.status_code, 200)
        self.assertIn("X-Trace-ID", response)
        self.assertTrue(len(response["X-Trace-ID"]) > 0)
        self.assertEqual(request.trace_id, response["X-Trace-ID"])

    def test_request_log_middleware_inherits_trace_id(self):
        """测试中间件能够继承前端传入的 X-Trace-ID"""
        custom_trace = "client_trace_9999"
        request = self.factory.get("/api/v1/health/", HTTP_X_TRACE_ID=custom_trace)
        response = self.middleware(request)

        self.assertEqual(response["X-Trace-ID"], custom_trace)
        self.assertEqual(request.trace_id, custom_trace)

    def test_request_context_filter_enrichment(self):
        """测试 RequestContextFilter 能够提取当前线程上下文并防止 KeyError"""
        filter_obj = RequestContextFilter()
        record = logging.LogRecord(
            name="test_logger",
            level=logging.INFO,
            pathname=__file__,
            lineno=40,
            msg="测试日志消息",
            args=(),
            exc_info=None,
        )

        _request_locals.trace_id = "trace_abc_123"
        _request_locals.user = "test_user_demo"
        _request_locals.client_ip = "127.0.0.1"

        res = filter_obj.filter(record)
        self.assertTrue(res)
        self.assertEqual(record.trace_id, "trace_abc_123")
        self.assertEqual(record.user, "test_user_demo")
        self.assertEqual(record.client_ip, "127.0.0.1")

    def test_process_exception_logging(self):
        """测试 process_exception 能够正确捕获异常并返回 None 允许 Django 默认处理"""
        request = self.factory.get("/api/v1/broken/")
        request.trace_id = "err_trace_123"
        err = ValueError("测试未处理异常")
        res = self.middleware.process_exception(request, err)
        self.assertIsNone(res)
