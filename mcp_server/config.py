# -*- coding: utf-8 -*-
"""
Django MCP 服务器核心配置与模型映射
"""
import os
import sys
from typing import Dict
from django.db.models import Model

from exams.models import (
    Cartridge,
    CartridgeRelease,
    CartridgeShareCode,
    Chapter,
    ExamCountdownConfig,
    ExamPaper,
    ExamPaperCategory,
    ExamQuestion,
    KnowledgePoint,
    MindMap,
    MistakeRecord,
    MistakeSource,
    StudyDailyLog,
    Subject,
    SubjectSpark,
    UserCartridgeInstall,
)

# 核心业务模型注册表 (优先匹配与低Token暴露)
CORE_MODELS: Dict[str, type[Model]] = {
    "ExamPaperCategory": ExamPaperCategory,
    "ExamPaper": ExamPaper,
    "ExamQuestion": ExamQuestion,
    "MistakeRecord": MistakeRecord,
    "MistakeSource": MistakeSource,
    "KnowledgePoint": KnowledgePoint,
    "Chapter": Chapter,
    "Subject": Subject,
    "MindMap": MindMap,
    "StudyDailyLog": StudyDailyLog,
    "SubjectSpark": SubjectSpark,
    "ExamCountdownConfig": ExamCountdownConfig,
    "Cartridge": Cartridge,
    "CartridgeRelease": CartridgeRelease,
    "UserCartridgeInstall": UserCartridgeInstall,
    "CartridgeShareCode": CartridgeShareCode,
}
