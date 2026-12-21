# -*- coding: utf-8 -*-
"""
knowledge_db 独立 MCP (Model Context Protocol) 核心服务模块
通过 Streamable HTTP (http://127.0.0.1:48084/mcp) 与 stdio 提供低 Token 的 Django 智能体控制端点。旧版 /sse 仍保留兼容。
"""

from .server import create_mcp_server, run_server

__all__ = ["create_mcp_server", "run_server"]
