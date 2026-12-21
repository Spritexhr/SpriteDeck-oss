#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
knowledge_db 独立 MCP 服务启动入口
支持命令行传参启动 Streamable HTTP 服务或 stdio 服务。
http / streamable-http / sse 都会启动同一套双模 Web 应用：正式入口 /mcp，/sse 仍兼容。
例如:
    python mcp_server/run.py --transport http --host 0.0.0.0 --port 8001
"""

import argparse
import os
import sys

# 确保项目根目录在 sys.path 中
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from mcp_server.server import run_server


def main():
    parser = argparse.ArgumentParser(
        description="knowledge_db 独立 MCP (Model Context Protocol) 核心服务"
    )
    parser.add_argument(
        "--transport",
        choices=["http", "streamable-http", "streamable_http", "sse", "stdio"],
        default="http",
        help="传输协议: http / streamable-http / sse 均启动双模 Web 服务（正式入口 /mcp，/sse 兼容），stdio 为命令行管道",
    )
    parser.add_argument(
        "--host",
        type=str,
        default="0.0.0.0",
        help="Web 模式绑定的 IP 地址 (默认 0.0.0.0)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8001,
        help="Web 模式监听的端口 (默认 8001)",
    )

    args = parser.parse_args()
    run_server(transport=args.transport, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
