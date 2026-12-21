# -*- coding: utf-8 -*-
"""
Django MCP 管理命令向后兼容入口
实际核心实现已解耦并独立位于项目根目录下的 mcp_server/ 模块中。
"""
from django.core.management.base import BaseCommand
from mcp_server.server import run_server


class Command(BaseCommand):
    help = "启动极致节省 Token 的 Django MCP (Model Context Protocol) 核心服务"

    def add_arguments(self, parser):
        parser.add_argument(
            "--transport",
            type=str,
            choices=["stdio", "sse"],
            default="sse",
            help="MCP 传输协议: sse (HTTP Web 服务，默认，供 dev.sh 与多端共享) 或 stdio (命令行管道)",
        )
        parser.add_argument(
            "--host",
            type=str,
            default="0.0.0.0",
            help="SSE 模式绑定主机地址 (默认 0.0.0.0，允许局域网与本地多端访问)",
        )
        parser.add_argument(
            "--port",
            type=int,
            default=8001,
            help="SSE 模式服务端口 (默认 8001)",
        )

    def handle(self, *args, **options):
        transport = options.get("transport", "sse")
        host = options.get("host", "0.0.0.0")
        port = options.get("port", 8001)
        run_server(transport=transport, host=host, port=port)
