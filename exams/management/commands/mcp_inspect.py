# -*- coding: utf-8 -*-
"""
Django MCP 服务器与工具自检管理命令 (mcp_inspect)
借鉴 django-mcp-server 的 mcp_inspect 规范，结合 knowledge_db 专用权限与双模架构。

用法：
    python manage.py mcp_inspect                   # 打印所有已注册工具与服务概况
    python manage.py mcp_inspect --tool django_query # 查看单个工具详细 Schema
    python manage.py mcp_inspect --check           # 执行网络端口与数据库连通性健康体检
    python manage.py mcp_inspect --json            # 输出机器可读的结构化 JSON
"""
import json
import os
import socket
import sys
from typing import Any, Dict, List, Optional
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.management.base import BaseCommand

# 导入 MCP 服务工厂与工具元数据
import mcp_server
from mcp_server.auth import auth_manager
from mcp_server.config import CORE_MODELS


# 预置工具的权限和标签映射（用于丰富自检展示）
TOOL_SECURITY_METADATA = {
    "django_auth_login": {"perm": "公共免鉴权", "category": "安全认证", "tags": ["auth", "session"]},
    "django_auth_status": {"perm": "登录用户", "category": "安全认证", "tags": ["auth", "status"]},
    "django_auth_logout": {"perm": "登录用户", "category": "安全认证", "tags": ["auth", "logout"]},
    "django_list_models": {"perm": "模型任一权限", "category": "元数据探查", "tags": ["schema", "read"]},
    "django_describe_model": {"perm": "具备该模型权限", "category": "元数据探查", "tags": ["schema", "describe"]},
    "django_query": {"perm": "<app>.view_<model>", "category": "数据查询与聚合", "tags": ["query", "aggregate", "search"]},
    "django_get_detail": {"perm": "<app>.view_<model>", "category": "数据查询与提取", "tags": ["query", "detail"]},
    "django_eval_orm": {"perm": "仅超级管理员 (is_superuser)", "category": "高级控制", "tags": ["admin", "orm"]},
    "django_mutate": {"perm": "add/change/delete_<model>", "category": "原子变更与自愈", "tags": ["mutation", "write"]},
    "django_recycle_list": {"perm": "登录用户（仅可见自己的批次）", "category": "回收站", "tags": ["recycle", "read"]},
    "django_recycle_restore": {"perm": "delete_<model> 且为归属人或学科授权", "category": "回收站", "tags": ["recycle", "restore"]},
    "django_intake_mistake": {"perm": "mistakes.add_mistakerecord", "category": "业务工作流", "tags": ["business", "mistake"]},
    "django_intake_exam_paper": {"perm": "questions.add_examquestion", "category": "业务工作流", "tags": ["business", "exam"]},
    "django_get_db_stats": {"perm": "登录用户 (自动按权限展示)", "category": "统计看板", "tags": ["dashboard", "stats"]},
    "django_set_question_answer": {"perm": "questions.change_examquestion", "category": "业务工作流", "tags": ["questions", "answer"]},
    "django_create_upload_session": {"perm": "错题/真题/笔记任一写权限", "category": "媒体上传", "tags": ["media", "upload"]},
    "django_inspect_upload_session": {"perm": "票据创建者本人或超管", "category": "媒体上传", "tags": ["media", "read"]},
    "django_check_quality": {"perm": "<app>.view_<model>", "category": "质检自愈", "tags": ["quality", "lint"]},
    "django_mindmap_get": {"perm": "curriculum.view_mindmap", "category": "思维导图", "tags": ["mindmap", "read"]},
    "django_mindmap_manage": {"perm": "add/change/delete_mindmap", "category": "思维导图", "tags": ["mindmap", "write"]},
}


class Command(BaseCommand):
    help = "审查与检测 Django MCP 服务器的工具集声明、参数结构、安全权限与运行健康状态 (借鉴 django-mcp-server)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--tool",
            type=str,
            default=None,
            help="指定查看单个工具的详细 Schema 与调用参数说明",
        )
        parser.add_argument(
            "--check",
            action="store_true",
            default=False,
            help="主动检测 MCP 服务网络端口连通性与底层数据库健康状态",
        )
        parser.add_argument(
            "--port",
            type=int,
            default=48084,
            help="指定需要探测的 MCP 服务端口 (宿主机默认 48084，容器内 8001)",
        )
        parser.add_argument(
            "--json",
            action="store_true",
            default=False,
            help="以紧凑格式化 JSON 输出工具结构，便于自动化脚本消费",
        )

    def handle(self, *args, **options):
        single_tool = options["tool"]
        do_check = options["check"]
        port = options["port"]
        as_json = options["json"]

        # 1. 组装 MCP 服务实例并提取 ToolManager 中的工具定义
        server = mcp_server.create_mcp_server()
        tool_manager = getattr(server, "_tool_manager", None)
        tools = tool_manager.list_tools() if tool_manager else []

        # 2. 结构化汇总
        tool_data = []
        for t in tools:
            name = t.name
            sec_info = TOOL_SECURITY_METADATA.get(
                name, {"perm": "未登记", "category": "常规工具", "tags": []}
            )
            schema = getattr(t, "parameters", {}) or getattr(t, "inputSchema", {})

            item = {
                "name": name,
                "category": sec_info["category"],
                "required_permission": sec_info["perm"],
                "tags": sec_info["tags"],
                "description": (t.description or "").strip(),
                "schema": schema,
            }
            tool_data.append(item)

        # 3. 若指定单个工具，直接过滤
        if single_tool:
            matched = [t for t in tool_data if t["name"] == single_tool]
            if not matched:
                self.stderr.write(self.style.ERROR(f"未找到指定的 MCP 工具: '{single_tool}'"))
                all_names = ", ".join([t["name"] for t in tool_data])
                self.stderr.write(f"当前可用工具: {all_names}")
                return

            target = matched[0]
            if as_json:
                self.stdout.write(json.dumps(target, ensure_ascii=False, indent=2))
            else:
                self._print_single_tool(target)
            return

        # 4. 健康连通性体检
        health_info = {}
        if do_check:
            health_info = self._run_health_checks(port)

        # 5. 若要求 JSON 输出
        if as_json:
            result = {
                "server_name": server.name,
                "total_tools": len(tool_data),
                "tools": tool_data,
                "health": health_info if do_check else None,
                "auth_state": {
                    "storage_file": auth_manager.storage_file,
                    "active_sessions_count": len(auth_manager._sessions),
                    "static_admin_token_set": bool(os.environ.get("MCP_STATIC_ADMIN_TOKEN")),
                },
                "registered_models": list(CORE_MODELS.keys()),
            }
            self.stdout.write(json.dumps(result, ensure_ascii=False, indent=2))
            return

        # 6. 控制台富文本美观输出
        self._print_overview(server, tool_data, port, do_check, health_info)

    def _print_overview(self, server, tool_data, port, do_check, health_info):
        """格式化打印终端概览报告"""
        self.stdout.write(self.style.SUCCESS("=" * 78))
        self.stdout.write(self.style.SUCCESS(f"🚀 Django MCP Server 工具审查与服务看板 ({server.name})"))
        self.stdout.write(self.style.SUCCESS("=" * 78))

        # 基本环境与鉴权状态
        active_sess = len(auth_manager._sessions)
        has_perm_tok = "已配置 (落盘持久化)" if os.environ.get("MCP_STATIC_ADMIN_TOKEN") else "未设置"
        self.stdout.write(f"📌 服务标识 (Name)      : {server.name}")
        self.stdout.write(f"🔐 会话持久化文件 (Auth) : {auth_manager.storage_file}")
        self.stdout.write(f"👥 活跃会话数 (Sessions) : {active_sess} 个有效会话")
        self.stdout.write(f"🔑 永久管理员密钥 (Admin): {has_perm_tok}")
        self.stdout.write(f"🗄️ 核心纳管业务模型数   : {len(CORE_MODELS)} 个模型 ({', '.join(CORE_MODELS.keys())})")

        # 健康体检
        if do_check:
            self.stdout.write("\n" + self.style.WARNING("🔍 运行健康体检 (Health Check):"))
            status_color = self.style.SUCCESS if health_info.get("port_reachable") else self.style.ERROR
            self.stdout.write(f"  * 网络端口连通性 (Port {port}): {status_color(health_info.get('port_status', '未知'))}")
            db_color = self.style.SUCCESS if health_info.get("database_ok") else self.style.ERROR
            self.stdout.write(f"  * 数据库状态 (SQLite ORM): {db_color(health_info.get('database_status', '未知'))}")

        # 工具清单
        self.stdout.write("\n" + self.style.MIGRATE_HEADING(f"🛠️ 已注册声明式 MCP 工具清单 (共计 {len(tool_data)} 个):"))
        self.stdout.write("-" * 78)
        self.stdout.write(f"{'序号':<4} {'工具名称 (Tool Name)':<28} {'业务分类':<12} {'所需 Django 权限'}")
        self.stdout.write("-" * 78)

        for idx, t in enumerate(tool_data, 1):
            name = t["name"]
            cat = t["category"]
            perm = t["required_permission"]
            self.stdout.write(f"{idx:<4} {name:<28} {cat:<12} {perm}")

        self.stdout.write("-" * 78)
        self.stdout.write(
            self.style.NOTICE(
                "💡 提示: 执行 'python manage.py mcp_inspect --tool <tool_name>' 查看单个工具参数 Schema；\n"
                "       执行 'python manage.py mcp_inspect --check' 检查端点连通性；\n"
                "       执行 'python manage.py mcp_inspect --json' 导出结构化数据。"
            )
        )
        self.stdout.write(self.style.SUCCESS("=" * 78))

    def _print_single_tool(self, tool_info: Dict[str, Any]):
        """打印单个工具的详细参数 Schema 说明"""
        name = tool_info["name"]
        desc = tool_info["description"]
        cat = tool_info["category"]
        perm = tool_info["required_permission"]
        schema = tool_info["schema"]
        props = schema.get("properties", {})
        required_fields = set(schema.get("required", []))

        self.stdout.write(self.style.SUCCESS("=" * 78))
        self.stdout.write(self.style.SUCCESS(f"🛠️ MCP 工具详细规范: {name}"))
        self.stdout.write(self.style.SUCCESS("=" * 78))
        self.stdout.write(f"【所属分类】: {cat}")
        self.stdout.write(f"【所需权限】: {perm}")
        self.stdout.write(f"【功能说明】: {desc}")
        self.stdout.write(f"【标签清单】: {', '.join(tool_info.get('tags', []))}")

        self.stdout.write("\n" + self.style.MIGRATE_HEADING("📋 输入参数定义 (Input Parameters):"))
        if not props:
            self.stdout.write("  (无需任何输入参数)")
        else:
            for p_name, p_info in props.items():
                is_req = p_name in required_fields
                req_badge = self.style.ERROR("[必填]") if is_req else "[可选]"
                p_type = p_info.get("type")
                if not p_type and "anyOf" in p_info:
                    types = [item.get("type", "unknown") for item in p_info["anyOf"]]
                    p_type = "/".join(types)
                default_val = p_info.get("default", "无")
                title = p_info.get("title", "")
                self.stdout.write(f"  * {self.style.WARNING(p_name)} ({p_type}) {req_badge}: {title} (默认值: {default_val})")

        self.stdout.write(self.style.SUCCESS("=" * 78))

    def _run_health_checks(self, port: int) -> Dict[str, Any]:
        """主动检测网络端口连通性与底层数据库健康"""
        info = {
            "port": port,
            "port_reachable": False,
            "port_status": "未连接",
            "database_ok": False,
            "database_status": "未测试",
        }

        # 1. TCP 端口探测
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(2.0)
        try:
            res = s.connect_ex(("127.0.0.1", port))
            if res == 0:
                info["port_reachable"] = True
                info["port_status"] = f"连通就绪 (127.0.0.1:{port} 正常接收请求)"
            else:
                info["port_status"] = f"无法连接 (错误代码: {res})，请确认 Docker 容器或独立进程是否启动"
        except Exception as e:
            info["port_status"] = f"检测异常 ({e})"
        finally:
            s.close()

        # 2. 数据库健康探测
        try:
            from django.contrib.auth.models import User
            count = User.objects.count()
            info["database_ok"] = True
            info["database_status"] = f"正常 (数据库已连接，系统存在 {count} 个用户账号)"
        except Exception as e:
            info["database_status"] = f"异常 ({e})"

        return info
