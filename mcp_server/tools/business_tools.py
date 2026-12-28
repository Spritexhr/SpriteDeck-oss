# -*- coding: utf-8 -*-
"""
MCP 核心业务工作流工具
包含拍照错题录入、讲义文档排版导出、全库宏观看板

【P0 修复】所有工具函数均已包装为异步执行 (asyncio.to_thread)，
避免同步 Django ORM 操作阻塞 uvicorn 异步事件循环导致 SSE 超时。
"""
import asyncio
import datetime
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger("mcp_server.business")
from django.db import close_old_connections
from django.db.models import Count
from mcp.server.mcpserver import MCPServer

from exams.models import ExamQuestion, MindMap, MistakeRecord
from exams.services.intake_service import intake_mistake
from mcp_server.auth import auth_manager
from mcp_server.protocol import (
    AnswerImageParam,
    ImagePath,
    MistakePayload,
    CreateMissingChapterParam,
    PaperCategoryParam,
    PaperIdParam,
    PaperSequenceParam,
    TokenParam,
    tool_meta,
)
from mcp_server.utils.responses import dumps, make_auth_error, make_perm_error


def register_business_tools(server: MCPServer) -> None:
    @server.tool(
        name="django_intake_mistake",
        description=(
            "【错题智能录入】执行拍照错题的结构化录入与考点对齐。记录归当前调用者，不会改挂到其他用户。"
            "payload 字段：content 或 custom_content 为题干；subject 或 subject_name 为科目；chapter 或 chapter_name 为章节；"
            "knowledge_points 为考点名列表；answer、analysis、trap_analysis 为答案与解析；"
            "source、source_category 或 source_id 为错题本来源（如李林880、张宇1000题），都不传则不挂来源；"
            "error_reason_type、my_mistake_detail、takeaway_notes、mastery_level、is_starred 为复盘字段；"
            "question_number、year、question_type 可选。至少要有题干或图片，空 payload 不会建记录，传入的题干会写入 custom_content。"
            "原图通过 image_path 传入（或在 payload.image_path/custom_image 中传入）："
            "优先传 upload://<ticket_id>/<file_id>（由 django_create_upload_session 或 POST /uploads 生成，零 Token 推荐），"
            "也接受 data:image/jpeg;base64,...、纯 Base64（服务端校验真实图片并自动识别格式后写入 MistakeRecord.custom_image），"
            "或服务端媒体库路径（如 mistakes/images/... 或 /app/media/mistakes/images/...）。不要传调用方本机绝对路径。"
            "传入原图但解析失败时返回 success=false，不会建成无图错题。返回值含 custom_image 与 image_attached。"
            "要求当前用户具备 MistakeRecord 的新增权限（若 dual_write_exam 为 True 则需具备 ExamQuestion 的新增权限）。"
        ),
        **tool_meta("录入错题"),
    )
    async def django_intake_mistake(
        payload: MistakePayload,
        image_path: ImagePath = None,
        rotate: Optional[int] = None,
        dual_write_exam: bool = True,
        token: TokenParam = None,
    ) -> str:
        def _sync():
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)

                allowed, perm_msg = auth_manager.check_model_perm(user, MistakeRecord, "add")
                if not allowed:
                    return make_perm_error(perm_msg)

                # 检查是否具备公共真题录入权限；若无则自动降级为仅录入个人错题，避免学员录错题报错
                actual_dual_write = dual_write_exam
                notice_msg = None
                if dual_write_exam:
                    allowed_exam, _ = auth_manager.check_model_perm(user, ExamQuestion, "add")
                    if not allowed_exam:
                        actual_dual_write = False
                        notice_msg = "提示: 当前身份属于学员角色，已安全录入个人专属错题本，未修改系统公共真题库。"

                try:
                    res = intake_mistake(
                        payload=payload,
                        image_source=image_path,
                        rotation=rotate or 0,
                        dual_write_exam=actual_dual_write,
                        user=user,
                        allow_local_fs=False,
                    )
                    if notice_msg and isinstance(res, dict):
                        res["role_notice"] = notice_msg
                    return dumps(res)
                except Exception as e:
                    return dumps({"success": False, "error": f"录入失败: {type(e).__name__}: {e}"})
            finally:
                close_old_connections()
        return await asyncio.to_thread(_sync)

    @server.tool(
        name="django_intake_exam_paper",
        description=(
            "【真题试卷批量数字化入库】按这一张卷录入。这一张卷等于试卷类别加卷次，再加题型、题号。"
            "顶层传 paper_category 与 paper_sequence，或传 paper_id。科目必须已经存在，工具不会新建科目。"
            "先确认科目，再核对试卷。2027肖秀荣8套模拟卷的卷次可以是第一套到第八套，录入时会建出这一张卷。"
            "题目里的 question_type 为 SINGLE 或 MULTIPLE 时原样保存，不会收成 CHOICE。"
            "带 chapter 或 chapter_name 时挂到该科目已有章节；chapter 可以是章节主键数字。"
            "create_missing_chapter 是布尔值，默认 false，不新建章节。"
            "章节名或章节 id 对不上时默认报错，只给出最相近的 5 到 10 个候选，每个含章节 id 和路径，不列出全部章节，也不写入题目。"
            "只有 create_missing_chapter 为 true 时才按名称新建章节，并在响应里返回 created_chapter_ids。"
            "created_ids 只列出本次新建的题目，更新已有题时不放进 created_ids。"
            "类别名对不上时，错误里列出该科目已有类别，不写死某一个学科。"
            "真题类别的卷次是年份。year 只是版本年，不能和科目一起代替一张卷。"
            "不要把练习册名当成 subject。"
            "题目图片支持 raw_image（或 raw_image_path，原卷切图）、image（或 diagram_image_path，题干示意图）与 answer_image（或 answer_image_path，答案配图），"
            "均接受 upload://<ticket>/<file_id>（批量切图/ZIP 强烈推荐先调 django_create_upload_session 上传）、data:image/...;base64,...、纯 Base64 或媒体库相对路径。"
            "图片无效或越权时整批回滚且不残留磁盘文件。"
            "要求当前用户具备 ExamQuestion 的新增权限 (add_examquestion)，且操作自己的私有学科（超管或存量无主学科授权人员亦可）。"
            "sync_paper 只停用这一张卷里本次没提交的题，不扫该年整个科目。"
        ),
        **tool_meta("录入真题试卷"),
    )
    async def django_intake_exam_paper(
        questions: list[Dict[str, Any]],
        subject: str,
        year: Optional[int] = None,
        source: Optional[str] = None,
        sync_paper: bool = False,
        paper_category: PaperCategoryParam = None,
        paper_sequence: PaperSequenceParam = None,
        paper_id: PaperIdParam = None,
        create_missing_chapter: CreateMissingChapterParam = False,
        token: TokenParam = None,
    ) -> str:
        def _sync():
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)

                allowed, perm_msg = auth_manager.check_model_perm(user, ExamQuestion, "add")
                if not allowed:
                    return make_perm_error(perm_msg)
                allowed_change, change_msg = auth_manager.check_model_perm(user, ExamQuestion, "change")
                if not allowed_change:
                    return make_perm_error(change_msg)

                if not questions:
                    return dumps({"success": False, "error": "题目列表 questions 不能为空"})

                q_count = len(questions) if isinstance(questions, list) else 0
                logger.info(
                    "==> [TOOL INVOKED] django_intake_exam_paper: "
                    f"user={user.username}, subject={subject}, year={year}, "
                    f"paper_category={paper_category}, paper_sequence={paper_sequence}, "
                    f"paper_id={paper_id}, count={q_count}, sync_paper={sync_paper}"
                )

                from apps.questions.paper_assignment import (
                    WORKBOOK_SUBJECT_MESSAGE,
                    find_existing_subject,
                    is_workbook_subject_name,
                    resolve_intake_paper,
                )
                from exams.services.exam_intake_service import ExamWriteError, upsert_exam_questions

                try:
                    if is_workbook_subject_name(subject):
                        return dumps({"success": False, "error": WORKBOOK_SUBJECT_MESSAGE})
                    if user.is_superuser:
                        subject_obj = find_existing_subject(subject, owner=user) or find_existing_subject(subject)
                    else:
                        subject_obj = find_existing_subject(subject, owner=user)
                    if subject_obj is None:
                        return dumps({
                            "success": False,
                            "error": f"科目「{subject}」不存在（或不属于当前用户私有库），不会新建科目。请先使用或创建自己的私有学科。",
                        })
                    category_name, sequence, paper_error = resolve_intake_paper(
                        subject_obj,
                        paper_category=paper_category,
                        paper_sequence=paper_sequence,
                        paper_id=paper_id,
                    )
                    if paper_error:
                        return dumps({"success": False, "error": paper_error})
                    # 统一学科归属/授权校验（私有学科所有者直接放行）
                    is_subj_allowed, subj_perm_err = auth_manager.check_subject_access(user, subject_obj)
                    if not is_subj_allowed:
                        logger.warning(f"学科授权拦截: user={user.username}, subject={subject_obj.name}, err={subj_perm_err}")
                        return dumps({"success": False, "error": subj_perm_err})

                    payload = []
                    for item in questions:
                        row = dict(item)
                        if source and not row.get("source"):
                            row["source"] = source
                        if year and not row.get("year"):
                            row["year"] = year
                        payload.append(row)

                    target_owner = subject_obj.owner if subject_obj.owner_id else user
                    res = upsert_exam_questions(
                        payload,
                        target_year=year,
                        subject=subject_obj,
                        sync_paper=sync_paper,
                        created_by=user,
                        backup=True,
                        paper_category=category_name,
                        paper_sequence=sequence,
                        create_missing_chapter=bool(create_missing_chapter),
                        owner=target_owner,
                    )
                    logger.info(
                        "<== [TOOL SUCCESS] django_intake_exam_paper: "
                        f"created {res['created_count']} updated {res['updated_count']} retired {res['retired_count']}"
                    )
                    return dumps(res)
                except ExamWriteError as e:
                    logger.warning(f"<== [TOOL REJECT] django_intake_exam_paper: {e}")
                    return dumps({"success": False, "error": str(e)})
                except Exception as e:
                    logger.error(f"<== [TOOL ERROR] django_intake_exam_paper: {type(e).__name__}: {e}", exc_info=True)
                    return dumps({"success": False, "error": f"批量入库失败: {type(e).__name__}: {e}"})
            finally:
                close_old_connections()
        return await asyncio.to_thread(_sync)


    @server.tool(
        name="django_get_db_stats",
        description="一次性获取考题题型分布、错题星级、导图数量。按当前用户权限展示。",
        **tool_meta("查看题库统计", read_only=True),
    )
    async def django_get_db_stats(token: TokenParam = None) -> str:
        def _sync():
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)

                stats: Dict[str, Any] = {"user": user.username, "generated_at": datetime.datetime.now().isoformat()}

                # 检查各个模型的 view 权限
                if auth_manager.check_model_perm(user, ExamQuestion, "view")[0]:
                    try:
                        q_total = ExamQuestion.objects.filter(is_active=True).count()
                        by_type = list(ExamQuestion.objects.filter(is_active=True).values("question_type").annotate(count=Count("id")))
                        stats["exam_questions"] = {"total": q_total, "by_type": by_type}
                    except Exception as e:
                        stats["exam_questions"] = {"error": str(e)}
                else:
                    stats["exam_questions"] = "【无权查看】"

                if auth_manager.check_model_perm(user, MistakeRecord, "view")[0]:
                    try:
                        if not user.is_superuser:
                            m_qs = MistakeRecord.objects.filter(user=user)
                        else:
                            m_qs = MistakeRecord.objects.all()

                        m_total = m_qs.count()
                        by_mastery = list(m_qs.values("mastery_level").annotate(count=Count("id")))
                        by_source = list(m_qs.values("source__name").annotate(count=Count("id")))
                        stats["mistakes"] = {"total": m_total, "by_mastery": by_mastery, "by_source": by_source}
                    except Exception as e:
                        stats["mistakes"] = {"error": str(e)}
                else:
                    stats["mistakes"] = "【无权查看】"

                if auth_manager.check_model_perm(user, MindMap, "view")[0]:
                    try:
                        if not user.is_superuser:
                            from django.db.models import Q
                            stats["mindmaps"] = {"total": MindMap.objects.filter(Q(user=user) | Q(user__isnull=True)).count()}
                        else:
                            stats["mindmaps"] = {"total": MindMap.objects.count()}
                    except Exception as e:
                        stats["mindmaps"] = {"error": str(e)}
                else:
                    stats["mindmaps"] = "【无权查看】"

                return dumps(stats)
            finally:
                close_old_connections()
        return await asyncio.to_thread(_sync)

    @server.tool(
        name="django_set_question_answer",
        description=(
            "【录入/补充试题参考答案与解析】为真题库中的试题录入或更新参考答案 (answer)、答案配图 (answer_image)、详细推导与解题突破口 (analysis) 以及命题陷阱避坑指南 (trap_analysis)。\n"
            "支持两种模式：\n"
            "1. 单题录入：可直接传入 question_id，或按这一张卷定位：subject + paper_category + paper_sequence + question_number。\n"
            "没有 question_id 时必须传 paper_category 和 paper_sequence。真题类别的卷次是年份；"
            "模拟卷的卷次用该科目已有类别里的名称。year 只是版本年，不能和科目一起代替一张卷。"
            "有 question_id 时只传编号即可。科目不存在时不会新建。\n"
            "2. 批量录入：传入同一张卷的 subject、paper_category、paper_sequence，并在 answers 列表中传入题号、答案与可选 answer_image。\n"
            "answer_image 接受 upload://<ticket>/<file_id>（推荐）、data:image/...;base64,...、纯 Base64 或媒体库相对路径；传空字符串 \"\" 清空配图。\n"
            "系统严格校验当前教研人员对目标学科的管辖权限与 ExamQuestion 修改权限。"
        ),
        **tool_meta("写入试题答案", idempotent=True),
    )
    async def django_set_question_answer(
        question_id: Optional[int] = None,
        subject: Optional[str] = None,
        year: Optional[int] = None,
        question_number: Optional[str] = None,
        question_type: Optional[str] = None,
        paper_category: PaperCategoryParam = None,
        paper_sequence: PaperSequenceParam = None,
        answer: Optional[str] = None,
        analysis: Optional[str] = None,
        trap_analysis: Optional[str] = None,
        answer_image: AnswerImageParam = None,
        answers: Optional[list[Dict[str, Any]]] = None,
        token: TokenParam = None,
    ) -> str:
        def _sync():
            close_old_connections()
            try:
                user, err = auth_manager.get_current_user(token)
                if not user:
                    return make_auth_error(err)

                allowed, perm_msg = auth_manager.check_model_perm(user, ExamQuestion, "change")
                if not allowed:
                    return make_perm_error(perm_msg)

                from apps.questions.paper_assignment import (
                    WORKBOOK_SUBJECT_MESSAGE,
                    find_existing_subject,
                    is_workbook_subject_name,
                    missing_paper_identity_message,
                    subject_paper_catalog,
                )
                from exams.services.exam_intake_service import ExamWriteError, set_exam_answers

                subject_obj = None
                if subject and is_workbook_subject_name(subject):
                    return dumps({"success": False, "error": WORKBOOK_SUBJECT_MESSAGE})
                if subject:
                    if user.is_superuser:
                        subject_obj = find_existing_subject(subject, owner=user) or find_existing_subject(subject)
                    else:
                        subject_obj = find_existing_subject(subject, owner=user)
                    if subject_obj is None and not question_id:
                        return dumps({
                            "success": False,
                            "error": f"科目「{subject}」不存在（或不属于当前用户私有库），不会新建科目。",
                        })
                elif question_id and not user.is_superuser:
                    existing = ExamQuestion.objects.filter(pk=question_id).select_related("subject").first()
                    if existing and existing.owner_id != user.id:
                        return dumps({
                            "success": False,
                            "error": f"【安全越权拦截】用户 '{user.username}' 无权修改他人私有题目 (ID: {question_id})。",
                        })
                    subject_obj = existing.subject if existing else None

                # 按题号或批量答案定位时必须点名这一张卷。question_id 已经唯一，不必再传卷。
                if answers is not None or not question_id:
                    paper_error = missing_paper_identity_message(paper_category, paper_sequence, year)
                    if paper_error:
                        catalog = subject_paper_catalog(subject_obj)
                        return dumps({"success": False, "error": f"{paper_error}{catalog}"})

                if subject_obj is not None and not user.is_superuser:
                    is_subj_allowed, subj_err = auth_manager.check_subject_access(user, subject_obj)
                    if not is_subj_allowed:
                        return dumps({"success": False, "error": subj_err})

                target_owner = subject_obj.owner if (subject_obj and subject_obj.owner_id) else user
                try:
                    result = set_exam_answers(
                        subject=subject_obj,
                        subject_name=subject,
                        year=year,
                        question_number=question_number,
                        question_type=question_type,
                        question_id=question_id,
                        answer=answer,
                        analysis=analysis,
                        trap_analysis=trap_analysis,
                        answer_image=answer_image,
                        answers=answers,
                        backup=True,
                        paper_category=(paper_category or "").strip() or None,
                        paper_sequence=str(paper_sequence).strip() if paper_sequence not in (None, "") else None,
                        user=user,
                        owner=target_owner,
                    )
                except ExamWriteError as exc:
                    return dumps({"success": False, "error": str(exc)})

                result["success"] = True
                return dumps(result)
            except Exception as exc:
                logger.exception("django_set_question_answer 失败")
                return dumps({"success": False, "error": f"写入答案失败: {type(exc).__name__}: {exc}"})
            finally:
                close_old_connections()
        return await asyncio.to_thread(_sync)
