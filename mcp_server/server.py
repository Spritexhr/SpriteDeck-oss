# -*- coding: utf-8 -*-
"""
Django MCP (Model Context Protocol) 核心服务装配与启动模块
实现高安全性、严格权限隔离与极致节省 Token 的 Django 智能体控制端点。

本模块作为服务装配层：
- 聚合加载 config (核心模型)、utils (序列化与质检)、tools (领域化 15 大业务工具) 与 transport (双模网络传输网关)；
- 提供向后兼容导出的全部核心符号。
"""
import logging
import os
import sys

# ----------------------------------------------------------------------
# 1. 确保 Django 环境正确加载
# ----------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

if not os.environ.get("DJANGO_SETTINGS_MODULE"):
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "knowledge_db.settings")

import django
django.setup()

from mcp.server.mcpserver import MCPServer

# 导入各层组件
from mcp_server.config import CORE_MODELS
from mcp_server.protocol import apply_cursor_surface
from mcp_server.tools import register_all_tools
from mcp_server.transport import MCPAuthASGIApp, create_hybrid_mcp_app
from mcp_server.utils import (
    CompactJSONEncoder,
    get_model_cls,
    inspect_latex_quality,
    make_auth_error,
    make_perm_error,
    serialize_model_instance,
    truncate_value,
)


def create_mcp_server() -> MCPServer:
    """初始化并组装搭载全量业务工具的 Django MCP 服务实例"""
    server = MCPServer(
        name="django_knowledge_db",
        title="轻灵题库 SpriteDeck",
        description="轻灵题库 SpriteDeck — 自托管智能题库、错题复盘与思维导图 MCP 服务",
        instructions=(
            "轻灵题库 SpriteDeck（智能题库与错题复盘工作台）。身份来自连接的 Authorization 头（Cursor / 国产客户端直接配置 Bearer Token；支持 OAuth 2.1 的网页端或桌面端完成授权后携带 Bearer）。"
            "不要在参数里传 token、账号或密码。\n"
            "查题用 django_query，看完整字段用 django_get_detail，字段名先用 django_describe_model。\n"
            "录错题用 django_intake_mistake，录真题用 django_intake_exam_paper，改答案用 django_set_question_answer。\n"
            "复习讲义不走服务端导出：请直接查询题库/错题数据后由 AI 按需排版生成。\n"
            "图片上传：所有含图片的工具均支持 upload://<ticket>/<file_id>、Base64 Data URI 与媒体库相对路径。"
            "高清原图、批量真题切图或 .zip 切图包严禁硬塞超长 Base64，请先调 django_create_upload_session 生成上传链接发给用户"
            "（本地脚本也可用 Bearer 直接 POST /uploads），再用 django_inspect_upload_session 拿到 upload:// 短引用后绑定入库。\n"
            "导出 .spritedeck 离线卡带包时，用返回的 download_path 接到 MCP 入口（本机 http://127.0.0.1:48084）下载，不要把凭证放进网址。\n"
            "导图用 django_mindmap_get 与 django_mindmap_manage。\n"
            "卡带（发布、口令分发、热插拔、复刻与 .spritedeck 导入导出）用 django_cartridge_list、django_cartridge_manage 与 django_cartridge_slot。\n"
            "删除会进入回收站。误删用 django_recycle_list 与 django_recycle_restore，不要新建记录补救。\n"
            "质检用 django_check_quality，格式问题用 django_mutate 原地修改。"
        ),
    )
    # 模块化挂载业务与系统工具（含回收站查看和恢复）
    register_all_tools(server)
    apply_cursor_surface(server)
    return server


def run_server(transport: str = "http", host: str = "0.0.0.0", port: int = 8001):
    """启动 MCP 服务端（正式入口为 Streamable HTTP /mcp，同时兼容旧版 /sse，以及 Stdio 管道）"""
    logging.basicConfig(
        stream=sys.stderr,
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    logger = logging.getLogger("mcp_server")
    logger.info(f"正在初始化安全增强型独立 Django MCP 服务端 (模式: {transport})...")

    server = create_mcp_server()

    if transport in ("sse", "http", "streamable-http", "streamable_http"):
        import uvicorn
        logger.info(
            "Django MCP 服务端启动成功 "
            f"(正式入口 Streamable HTTP: http://{host}:{port}/mcp ，兼容端点 /sse)..."
        )
        app = create_hybrid_mcp_app(server, host=host)
        uvicorn.run(
            app,
            host=host,
            port=port,
            log_level="info",
            timeout_keep_alive=300,
            limit_concurrency=200,
        )

    else:
        logger.info("Django MCP 服务端启动完成 (stdio 模式)，开始监听标准输入/输出通道...")
        server.run(transport="stdio")


__all__ = [
    "create_mcp_server",
    "run_server",
    "CORE_MODELS",
    "get_model_cls",
    "CompactJSONEncoder",
    "truncate_value",
    "serialize_model_instance",
    "inspect_latex_quality",
    "make_auth_error",
    "make_perm_error",
    "MCPAuthASGIApp",
    "create_hybrid_mcp_app",
]
