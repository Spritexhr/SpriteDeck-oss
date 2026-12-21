# -*- coding: utf-8 -*-
"""
MCP ORM 动态求值沙箱工具
仅限 Django 超级管理员 (superuser) 使用
"""
from django.db.models import Avg, Count, F, Max, Min, Q
from mcp.server.mcpserver import MCPServer

from exams.models import (
    Chapter,
    ExamCountdownConfig,
    ExamQuestion,
    KnowledgePoint,
    MindMap,
    MistakeRecord,
    MistakeSource,
    StudyDailyLog,
    Subject,
    SubjectSpark,
)
from mcp_server.protocol import TokenParam, tool_meta
from mcp_server.utils.decorators import db_sync_tool


def register_orm_tools(server: MCPServer) -> None:
    @server.tool(
        name="django_eval_orm",
        description=(
            "【高危只读求值】在已常驻的 Django 内存环境中快速执行单行只读 ORM 查询或聚合。"
            "【安全策略】此工具具备全库数据透视能力，严格限制只有 Django 超级管理员 (superuser) 方可调用。"
            "始终禁止 delete、save、update、create、bulk_create。read_only 参数不能打开写入。"
            "本工具不出现在公开工具列表里。日常查题用 django_query。"
        ),
        **tool_meta("管理员只读求值", destructive=True),
    )
    @db_sync_tool(admin_only=True)
    def django_eval_orm(
        expression: str,
        read_only: bool = True,
        token: TokenParam = None,
        user=None,
    ) -> str:
        dangerous_words = ["drop", "truncate", "system", "exec", "eval", "shutil", "os.remove", "subprocess"]
        for word in dangerous_words:
            if word in expression.lower():
                return f"错误: 表达式包含受限关键字 '{word}'"

        # read_only 只为兼容旧调用保留，传入 False 也不会放行写入。
        _ = read_only
        write_methods = [".delete(", ".save(", ".update(", ".create(", ".bulk_create("]
        for wm in write_methods:
            if wm in expression:
                return f"错误: django_eval_orm 只允许只读查询，禁止调用写入方法 '{wm}'"

        eval_globals = {
            "Subject": Subject,
            "Chapter": Chapter,
            "KnowledgePoint": KnowledgePoint,
            "MindMap": MindMap,
            "ExamQuestion": ExamQuestion,
            "MistakeRecord": MistakeRecord,
            "MistakeSource": MistakeSource,
            "StudyDailyLog": StudyDailyLog,
            "SubjectSpark": SubjectSpark,
            "ExamCountdownConfig": ExamCountdownConfig,
            "Q": Q,
            "F": F,
            "Count": Count,
            "Avg": Avg,
            "Max": Max,
            "Min": Min,
        }

        try:
            result = eval(expression, eval_globals, {})
            if hasattr(result, "exists") and hasattr(result, "all"):
                total = result.count()
                sample = list(result[:5])
                return f"<QuerySet total={total}, sample_5={sample}>"
            result_str = str(result)
            if len(result_str) > 600:
                result_str = result_str[:600] + f"... [超长截断，总计 {len(result_str)} 字符]"
            return result_str
        except Exception as e:
            return f"求值异常: {type(e).__name__}: {e}"
