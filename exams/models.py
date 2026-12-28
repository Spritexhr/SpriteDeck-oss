# -*- coding: utf-8 -*-
"""
exams 向后兼容模型层
为保障既有外部脚本、Skill 指令以及第三方调用的 100% 向后兼容，此处 re-export 全部核心模型。
实际模型定义已解耦并模块化归属于 apps/ 各业务子应用：
- apps.curriculum: Subject, Chapter, KnowledgePoint
- apps.questions: ExamPaperCategory, ExamPaper, ExamQuestion
- apps.mistakes: MistakeRecord
- apps.study_logs: StudyDailyLog
- apps.sparks: SubjectSpark
"""

from apps.curriculum.models import Subject, Chapter, KnowledgePoint, MindMap, SubjectQuestionType
from apps.questions.models import ExamPaper, ExamPaperCategory, ExamQuestion
from apps.mistakes.models import MistakeRecord, MistakeSource
from apps.study_logs.models import StudyDailyLog, ExamCountdownConfig, PomodoroSession, PomodoroSubject
from apps.sparks.models import SubjectSpark, SubjectNote
from apps.cartridges.models import (
    MediaBlob,
    Cartridge,
    CartridgeRecipeItem,
    CartridgeRelease,
    CartridgeReleaseChapter,
    CartridgeReleaseKnowledgePoint,
    CartridgeReleasePaper,
    CartridgeReleaseQuestion,
    CartridgeReleaseNote,
    CartridgeReleaseMindMap,
    CartridgeShareCode,
    UserCartridgeInstall,
)

__all__ = [
    "Subject",
    "SubjectQuestionType",
    "Chapter",
    "KnowledgePoint",
    "MindMap",
    "ExamPaperCategory",
    "ExamPaper",
    "ExamQuestion",
    "MistakeRecord",
    "MistakeSource",
    "StudyDailyLog",
    "ExamCountdownConfig",
    "PomodoroSession",
    "PomodoroSubject",
    "SubjectSpark",
    "SubjectNote",
    "MediaBlob",
    "Cartridge",
    "CartridgeRecipeItem",
    "CartridgeRelease",
    "CartridgeReleaseChapter",
    "CartridgeReleaseKnowledgePoint",
    "CartridgeReleasePaper",
    "CartridgeReleaseQuestion",
    "CartridgeReleaseNote",
    "CartridgeReleaseMindMap",
    "CartridgeShareCode",
    "UserCartridgeInstall",
]

