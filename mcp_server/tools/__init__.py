# -*- coding: utf-8 -*-
"""
MCP 工具自动聚合注册中心
按业务领域将认证、元数据、查询、ORM求值、原子变更、业务工作流、排版质检与导图工具统一装配至 MCPServer 服务端
"""
from typing import Any

from mcp_server.tools.auth_tools import register_auth_tools
from mcp_server.tools.business_tools import register_business_tools
from mcp_server.tools.cartridge_tools import register_cartridge_tools
from mcp_server.tools.mindmap_tools import register_mindmap_tools
from mcp_server.tools.mutation_tools import register_mutation_tools
from mcp_server.tools.orm_tools import register_orm_tools
from mcp_server.tools.quality_tools import register_quality_tools
from mcp_server.tools.query_tools import register_query_tools
from mcp_server.tools.recycle_tools import register_recycle_tools
from mcp_server.tools.schema_tools import register_schema_tools
from mcp_server.tools.upload_tools import register_upload_tools


def register_all_tools(server: Any) -> None:
    """注册全部 MCP 业务与系统工具"""
    register_auth_tools(server)
    register_schema_tools(server)
    register_query_tools(server)
    register_orm_tools(server)
    register_mutation_tools(server)
    register_recycle_tools(server)
    register_business_tools(server)
    register_upload_tools(server)
    register_quality_tools(server)
    register_mindmap_tools(server)
    register_cartridge_tools(server)


__all__ = ["register_all_tools"]
