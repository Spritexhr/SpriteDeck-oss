import os
import re
import uuid
from pathlib import Path
from datetime import timedelta
from django.utils import timezone
from django.core.files.base import ContentFile
from django.db import transaction
from apps.common.services.media_service import (
    MediaValidationError,
    looks_like_base64_image,
    resolve_media_source,
    rollback_created_files,
)
from exams.models import Subject, Chapter, KnowledgePoint, ExamQuestion, MistakeRecord, MistakeSource


def clean_question_number(raw_num, fallback=""):
    """清洗题号，去除 '一、选择题第' 等前缀，仅保留纯数字题号与小问标识"""
    if not raw_num:
        return fallback
    s = str(raw_num).strip()
    s = re.sub(r'\s*跨页.*$', '', s)
    s = re.sub(r'^[（(]?[一二三四五六七八九十]+[)）]?\s*[、.，,：:\s]*', '', s)
    s = re.sub(r'^(?:单选|多选|选择|填空|简答|计算|综合|概念|证明|是非|判断|改错)*(?:题)?\s*', '', s)
    s = re.sub(r'^第\s*', '', s)
    s = re.sub(r'(\d+)\s*题', r'\1', s)
    s = s.strip()
    return s or fallback


def save_image_from_source(
    source,
    subfolder="mistakes",
    rotation=0,
    crop_box=None,
    *,
    user=None,
    allow_local_fs=True,
):
    """
    处理多种图片源输入，支持自动旋转方向与精准切图 (Crop)，并保存为 Django ContentFile。
    底层统一委托 media_service.resolve_media_source，确保真实图片校验与规范扩展名。
    :param source: 可以是 upload://<ticket>/<file_id>、Base64/Data URI、MEDIA_ROOT 路径、UploadedFile 或本机路径（仅 allow_local_fs=True）
    :param subfolder: 保存子目录（保留参数向后兼容）
    :param rotation: 旋转角度 (90, 180, 270)
    :param crop_box: 裁剪坐标 [left, top, right, bottom] (绝对像素或 0~1 比例)
    :param user: 当前操作用户（校验 upload:// 票据归属权）
    :param allow_local_fs: 是否允许读取 MEDIA_ROOT 之外的本机路径（本地 CLI 为 True，MCP 为 False）
    :return: (ContentFile, filename) 或 (None, None)
    """
    if not source:
        return None, None
    try:
        resolved = resolve_media_source(
            source,
            user=user,
            label="错题原图",
            allow_local_fs=allow_local_fs,
            prefer_existing_rel=False,
            rotation=rotation or 0,
            crop_box=crop_box,
        )
    except MediaValidationError:
        return None, None

    if resolved is None or resolved.content_bytes is None:
        return None, None
    return resolved.to_content_file(), resolved.filename


def _image_source_provided(source):
    """判断调用方是否确实传入了原图。空白字符串视为未传。"""
    if source is None:
        return False
    if isinstance(source, (str, Path)):
        return bool(str(source).strip())
    return True


def _looks_like_base64_image(text):
    """区分 data URL / 纯 Base64 与文件系统路径，避免把长路径误判成 Base64。"""
    return looks_like_base64_image(text)


def describe_unreadable_image_source(source):
    """
    原图已传入但未能解析时，返回可操作的失败原因。
    本机绝对路径在容器内不存在，或 Base64 无法解码，都属于这种情况。
    """
    if isinstance(source, (str, Path)):
        text = str(source).strip()
        if text.startswith("upload://"):
            return "原图上传票据无效、已过期或无权访问，请重新调用 django_create_upload_session 上传图片。"
        if _looks_like_base64_image(text):
            return "原图 Base64 无法解码或不是有效图片，请传入 data:image/...;base64,...、纯 Base64，或改用 django_create_upload_session 上传。"
        return (
            "原图路径在服务端不存在。请优先使用 django_create_upload_session 获取 upload:// 引用，"
            "或传 data URL / 纯 Base64 / 媒体库相对路径，不要传调用方本机绝对路径。"
        )
    if hasattr(source, "read"):
        return "原图文件对象无法读取或不是合法图片。"
    return "原图未能解析，请传 upload:// 引用、data URL、纯 Base64 或服务端媒体库路径。"


def read_image_bytes(image_file):
    """
    把已解析图片读成独立字节。
    ContentFile 读过一次后指针停在末尾，错题与真题必须各用一份新的 ContentFile。
    """
    if image_file is None or not hasattr(image_file, "read"):
        return b""
    if hasattr(image_file, "seek"):
        try:
            image_file.seek(0)
        except Exception:
            pass
    data = image_file.read()
    if isinstance(data, str):
        data = data.encode("utf-8")
    return data or b""


def resolve_or_create_subject(subject_name=None, owner=None):
    """查找或匹配正规考研学科大类 (杜绝将练习册如 660 误建为学科大类)；传入 owner 时按私有归属隔离。"""
    base_qs = Subject.objects.filter(owner=owner) if owner is not None else Subject.objects.all()
    create_kwargs = {"owner": owner} if owner is not None else {}

    if not subject_name:
        sub = base_qs.first()
        return sub or Subject.objects.create(name="考研数学", code="math", **create_kwargs)

    clean_name = subject_name.strip()
    from apps.questions.paper_assignment import WORKBOOK_SUBJECT_MESSAGE, is_workbook_subject_name

    # 练习册名不是学科。考研政治已存在时归回该科目；否则拒绝，避免建成新 Subject。
    if is_workbook_subject_name(clean_name):
        politics = base_qs.filter(name="考研政治").first()
        if politics:
            return politics
        raise ValueError(WORKBOOK_SUBJECT_MESSAGE)

    # 1. 优先完全精确匹配
    exact_sub = base_qs.filter(name=clean_name).first()
    if exact_sub:
        return exact_sub

    # 2. 常见练习册与通用学科别名映射到正规考研科目
    if any(k in clean_name for k in ["政治", "思政", "肖1000", "肖秀荣", "1000题", "马原", "毛中特", "史纲", "思修", "新思想"]):
        sub = base_qs.filter(name="考研政治").first()
        if sub:
            return sub
    if any(k in clean_name for k in ["英语", "英一", "英二", "阅读理解", "完形"]):
        sub = base_qs.filter(name__icontains="英语").first()
        if sub:
            return sub
    if "660" in clean_name or "数学" in clean_name or "高数" in clean_name or "线代" in clean_name:
        sub = base_qs.filter(name="考研数学2").first() or base_qs.filter(name__icontains="数学").first()
        if sub:
            return sub

    sub = base_qs.filter(name__icontains=clean_name).first()
    if not sub:
        sub = Subject.objects.create(name=clean_name, code=f"sub_{uuid.uuid4().hex[:6]}", **create_kwargs)
    return sub



def _chapter_id_value(chapter_name):
    """数字章节按主键解释。布尔值不是编号。"""
    if isinstance(chapter_name, bool):
        return None
    if isinstance(chapter_name, int):
        return chapter_name
    if isinstance(chapter_name, str) and chapter_name.strip().isdigit():
        return int(chapter_name.strip())
    return None


def _match_named_chapter(subject, clean_name):
    """只在已有章节里匹配名称。对不上时返回 None，不新建。"""
    # 1. 尝试完全匹配
    ch = Chapter.objects.filter(subject=subject, name=clean_name).first()
    if ch:
        return ch

    # 2. 优先在二级小节中模糊匹配
    ch = Chapter.objects.filter(subject=subject, parent__isnull=False, name__icontains=clean_name).first()
    if ch:
        return ch

    # 3. 针对考研政治常见的 "马原第一章" / "史纲第4章" / "毛中特第二章" / "思修" 等板块智能定位
    module_mapping = {
        "马原": "马克思主义基本原理",
        "毛中特": "毛泽东思想和中国特色社会主义理论体系概论",
        "新思想": "习近平新时代中国特色社会主义思想概论",
        "史纲": "中国近现代史纲要",
        "思修": "思想道德与法治",
        "当代": "当代世界经济与政治",
    }
    for short_m, full_m in module_mapping.items():
        if short_m in clean_name:
            parent_ch = Chapter.objects.filter(subject=subject, parent__isnull=True, name__icontains=full_m).first()
            if parent_ch:
                sub_query = clean_name.replace(short_m, "").strip()
                if sub_query:
                    sub_ch = Chapter.objects.filter(subject=subject, parent=parent_ch, name__icontains=sub_query).first()
                    if sub_ch:
                        return sub_ch
                num_match = re.search(r'(?:第)?([一二三四五六七八九十\d]+)(?:章)?', clean_name)
                if num_match:
                    num_str = num_match.group(1)
                    num_cn_map = {"1": "一", "2": "二", "3": "三", "4": "四", "5": "五", "6": "六", "7": "七", "8": "八", "9": "九", "10": "十", "11": "十一", "12": "十二", "13": "十三", "14": "十四", "15": "十五", "16": "十六", "17": "十七"}
                    cn_num = num_cn_map.get(num_str, num_str)
                    ch_by_num = Chapter.objects.filter(subject=subject, parent=parent_ch, name__icontains=f"第{cn_num}章").first()
                    if ch_by_num:
                        return ch_by_num

    # 4. 提取关键词在当前科目的章节中动态匹配（自适应化工原理与考研政治等科目）
    keywords = [
        "实验", "精馏", "吸收", "干燥", "离心泵", "输送", "换热", "传热", "导热", "过滤", "沉降", "流态化", "流体", "静力学", "管路", "流量", "萃取", "填料", "板式塔", "压降", "阻力", "物料衡算",
        "唯物论", "辩证法", "认识论", "唯物史观", "政治经济学", "剩余价值", "科学社会主义", "新民主主义", "社会主义改造", "邓小平理论", "习近平", "中国式现代化", "全面从严治党", "辛亥革命", "抗日战争", "人生真谛", "理想信念", "中国精神", "核心价值观", "道德规范", "法治思想"
    ]
    present_kws = [kw for kw in keywords if kw in clean_name]
    if present_kws:
        for kw in present_kws:
            matched_sec = Chapter.objects.filter(subject=subject, parent__isnull=False, name__icontains=kw).first()
            if matched_sec:
                return matched_sec

    # 5. 在一级章中模糊匹配
    ch = Chapter.objects.filter(subject=subject, name__icontains=clean_name).first()
    if ch:
        return ch
    return None


def resolve_or_create_chapter(subject, chapter_name=None, *, explicit=False, owner=None):
    """查找或在科目下智能匹配标准章节（防止随意生成非标准临时章节）；兼容传入 owner 参数。"""
    del owner
    chapter_id = _chapter_id_value(chapter_name)
    if chapter_id is not None:
        chapter = Chapter.objects.filter(subject=subject, pk=chapter_id).first()
        if chapter:
            return chapter
        raise ValueError(f"章节 ID={chapter_id} 不属于科目「{subject.name}」")

    if chapter_name is None or (isinstance(chapter_name, str) and not chapter_name.strip()):
        # 没指定章节时，才回落到该科目已有的第一个小节。
        ch = Chapter.objects.filter(subject=subject, parent__isnull=False).first()
        if ch:
            return ch
        ch = Chapter.objects.filter(subject=subject).first()
        if ch:
            return ch
        return Chapter.objects.create(subject=subject, name="1.1 概述")

    clean_name = str(chapter_name).strip()
    matched = _match_named_chapter(subject, clean_name)
    if matched:
        return matched

    # 调用方点名了章节时，对不上就按这个名字建立，不再塞进科目里第一个小节。
    if explicit or not Chapter.objects.filter(subject=subject).exists():
        return Chapter.objects.create(subject=subject, name=clean_name)

    existing_sec = Chapter.objects.filter(subject=subject, parent__isnull=False).first()
    if existing_sec:
        return existing_sec
    return Chapter.objects.create(subject=subject, name=clean_name)


def resolve_or_create_knowledge_points(chapter, kp_names, default_importance=3):
    """
    智能匹配或新建考点
    :param chapter: 所属章节
    :param kp_names: 考点名称列表 (list of str) 或单个名称 (str)
    :param default_importance: 默认重要程度 1~5
    :return: list of KnowledgePoint instances
    """
    if isinstance(kp_names, str):
        # 支持逗号、顿号、分号分隔
        import re
        kp_names = [n.strip() for n in re.split(r"[,，、;；\n]+", kp_names) if n.strip()]

    if not kp_names:
        return []

    resolved = []
    for name in kp_names:
        clean_name = name.strip()
        if not clean_name:
            continue

        # 1. 优先在本科目/本章节内查找
        kp = KnowledgePoint.objects.filter(chapter=chapter, name__icontains=clean_name).first()

        # 2. 若本章节未找到，在全科目考点库内模糊查找
        if not kp and chapter and chapter.subject:
            kp = KnowledgePoint.objects.filter(
                chapter__subject=chapter.subject, name__icontains=clean_name
            ).first()

        # 3. 若仍未匹配到，则在当前章节下新建考点
        if not kp:
            kp = KnowledgePoint.objects.create(
                chapter=chapter,
                name=clean_name,
                importance=default_importance,
                summary_notes=f"由系统智能录入时自动提取并归类于【{chapter.name}】",
            )

        resolved.append(kp)

    return resolved


def resolve_or_create_mistake_source(source_id=None, source_name=None, user=None, subject=None):
    """
    智能解析或创建错题来源 (MistakeSource)
    - 错题本为每个账户私有，绝无公共错题本；
    - 优先按照 source_id 查询（若指定了用户需匹配用户归属）；
    - 其次按照名称查找当前用户的专属私有错题本；
    - 若未找到，自动为当前用户创建专属私有错题本。
    """
    from apps.common.services.single_user_service import resolve_default_user
    target_user = resolve_default_user(user)

    if source_id:
        qs = MistakeSource.objects.filter(id=source_id)
        if target_user:
            qs = qs.filter(user=target_user)
        src = qs.first()
        if src:
            return src
        if not (source_name or "").strip():
            return None

    raw_name = (source_name or "").strip()
    name = raw_name
    if name:
        # 常见题集别名归一化映射
        if name in ["肖1000", "肖秀荣1000", "肖1000题", "1000题"]:
            name = "肖秀荣1000题"
        elif name in ["660", "数学660", "考研660"]:
            name = "考研数学660"
        elif name in ["880", "数学880"]:
            name = "李林880"

        # 1. 精确查找当前用户的专属错题本
        if target_user:
            src = MistakeSource.objects.filter(user=target_user, name__iexact=name).first()
            if src:
                return src
            # 2. 模糊匹配当前用户专属错题本
            src = MistakeSource.objects.filter(user=target_user, name__icontains=name).first()
            if src:
                return src

        # 3. 未找到则为当前用户创建私有错题本
        is_politics = "政治" in name or "肖" in name or (subject and "政治" in subject.name)
        is_chem = "化工" in name or "化原" in name or (subject and "化工" in subject.name)
        icon = "📕" if is_politics else ("🧪" if is_chem else "📖")
        badge_color = "#ef4444" if is_politics else ("#0d9488" if is_chem else "#f59e0b")
        new_src, _ = MistakeSource.objects.get_or_create(
            user=target_user,
            name=name,
            defaults={
                "subject": subject,
                "icon": icon,
                "badge_color": badge_color,
            }
        )
        return new_src

    # 未指定来源名称时的默认策略（按学科为当前用户指定默认专属题本）
    subj_name = subject.name if subject else ""
    if "数学" in subj_name:
        default_name = "考研数学660"
    elif "政治" in subj_name:
        default_name = "肖秀荣1000题"
    elif "英语" in subj_name:
        default_name = "考研英语真题"
    else:
        default_name = f"{subj_name}错题本" if subj_name else "综合错题本"

    if target_user:
        src = MistakeSource.objects.filter(user=target_user, name=default_name).first()
        if src:
            return src

    is_politics = "政治" in default_name or "肖" in default_name or (subject and "政治" in subject.name)
    is_chem = "化工" in default_name
    icon = "📕" if is_politics else ("🧪" if is_chem else "📖")
    badge_color = "#ef4444" if is_politics else ("#0d9488" if is_chem else "#f59e0b")
    new_src, _ = MistakeSource.objects.get_or_create(
        user=target_user,
        name=default_name,
        defaults={
            "subject": subject,
            "icon": icon,
            "badge_color": badge_color,
        }
    )
    return new_src


def _intake_success_message(mistake, next_review):
    """成功提示。没有错题本来源时不留下空的【】。"""
    head = f"🎉 成功录入错题 #{mistake.id}"
    source_label = (mistake.source_category or "").strip()
    if source_label:
        head += f"【{source_label}】"
    return (
        f"{head}！已归入{mistake.week_label}并排入周末集中复盘"
        f"（{next_review.strftime('%m月%d日')}）。"
    )


def intake_mistake(
    payload,
    image_source=None,
    dual_write_exam=False,
    rotation=0,
    crop_box=None,
    user=None,
    allow_local_fs=True,
):
    """
    错题结构化统一入库服务 (支持一步式图像旋转与切图，支持多用户归属)
    :param payload: 字典格式的结构化数据
    :param image_source: 图片 upload:// 引用、Base64/Data URI、MEDIA_ROOT 路径、UploadedFile 或本机路径（仅 allow_local_fs=True）
    :param dual_write_exam: 是否同时在 ExamQuestion 中沉淀标准题目 (默认为 False，即仅录入错题库)
    :param rotation: 旋转角度 (90, 180, 270)
    :param crop_box: 裁剪坐标 [left, top, right, bottom]
    :param user: 目标归属用户 (User 实例)
    :param allow_local_fs: 是否允许读取 MEDIA_ROOT 之外的本机路径（MCP 通道必须传 False）
    :return: 结果字典包含 ID、摘要与直达 Admin URL
    """
    from django.contrib.auth import get_user_model
    User = get_user_model()

    if not isinstance(payload, dict):
        return {"success": False, "error": "payload 必须是对象，至少包含题干 content，或另传图片。"}

    content = str(payload.get("content") or payload.get("custom_content") or "").strip()
    if isinstance(image_source, str):
        image_source = image_source.strip() or None
    if image_source is None:
        for fallback_key in ("image_path", "image_base64", "custom_image", "image"):
            candidate = payload.get(fallback_key)
            if isinstance(candidate, str) and candidate.strip():
                image_source = candidate.strip()
                break
            elif candidate is not None and not isinstance(candidate, str):
                image_source = candidate
                break

    if not content and not image_source:
        return {
            "success": False,
            "error": "至少要有题干或图片。空 payload 不会建立错题记录。",
        }

    # 调用方已经传入时，记录归该用户，不再改挂到其他账号。
    target_user = user
    if target_user is None:
        if payload.get("user"):
            target_user = payload["user"] if hasattr(payload["user"], "id") else User.objects.filter(id=payload["user"]).first()
        elif payload.get("username"):
            target_user = User.objects.filter(username=str(payload["username"]).strip()).first()
        elif payload.get("user_id"):
            target_user = User.objects.filter(id=payload["user_id"]).first()
    if target_user is None:
        # 命令行未指定用户时，优先落到 DEFAULT_OWNER_USERNAME 或首个有效账号。
        from apps.common.services.single_user_service import get_owner_user
        target_user = get_owner_user()

    # 1. 基础字段解析
    raw_source_hint = str(payload.get("source") or payload.get("source_category") or "")
    subject_name = payload.get("subject_name") or payload.get("subject")
    if not subject_name:
        if any(k in raw_source_hint for k in ["政治", "思政", "肖1000", "肖秀荣", "1000题", "马原", "毛中特", "史纲", "思修", "新思想"]):
            subject_name = "考研政治"
        elif any(k in raw_source_hint for k in ["660", "880", "1800", "330", "李林", "张宇", "武忠祥", "高数", "线代", "数学"]):
            subject_name = "考研数学2"
        elif any(k in raw_source_hint for k in ["英语", "英一", "英二", "阅读", "完形"]):
            subject_name = "考研英语1"
        else:
            subject_name = "考研数学"
    chapter_name = payload.get("chapter_name") or payload.get("chapter") or "综合考查"
    kp_names = payload.get("knowledge_points") or []
    answer = payload.get("answer") or ""
    analysis = payload.get("analysis") or ""
    trap_analysis = payload.get("trap_analysis") or ""
    explicit_custom_answer = payload.get("custom_answer")
    question_type = payload.get("question_type") or "CALCULATION"
    raw_q_num = payload.get("question_number") or ""
    question_number = clean_question_number(raw_q_num, fallback=raw_q_num)
    year = payload.get("year")
    score = payload.get("score") or 10.0
    difficulty = payload.get("difficulty") or 3

    # 图像旋转与裁剪参数（优先使用传参，其次从 payload 中解析）
    final_rotation = rotation or payload.get("rotate") or payload.get("rotation") or 0
    final_crop = crop_box or payload.get("crop") or payload.get("crop_box") or payload.get("crop_coords")

    # 原图先于任何写库解析。路径不存在、越权票据或 Base64 损坏时直接失败，避免建成无图错题。
    if isinstance(image_source, str):
        image_source = image_source.strip() or None
    image_bytes = b""
    img_filename = None
    if _image_source_provided(image_source):
        try:
            resolved_img = resolve_media_source(
                image_source,
                user=target_user,
                label="错题原图",
                allow_local_fs=allow_local_fs,
                prefer_existing_rel=False,
                rotation=final_rotation,
                crop_box=final_crop,
            )
        except MediaValidationError as exc:
            return {
                "success": False,
                "error": str(exc),
                "custom_image": "",
                "image_attached": False,
            }
        if resolved_img is None or not resolved_img.content_bytes:
            return {
                "success": False,
                "error": describe_unreadable_image_source(image_source),
                "custom_image": "",
                "image_attached": False,
            }
        image_bytes = resolved_img.content_bytes
        img_filename = resolved_img.filename

    # 错题专属复盘字段
    error_reason_type = payload.get("error_reason_type") or "CONCEPT"
    my_mistake_detail = payload.get("my_mistake_detail") or ""
    takeaway_notes = payload.get("takeaway_notes") or ""
    mastery_level = int(payload.get("mastery_level", 0))
    is_starred = bool(payload.get("is_starred", False))

    # 2. 关联科目与章节
    subject = resolve_or_create_subject(subject_name)
    chapter = resolve_or_create_chapter(subject, chapter_name)

    # 3. 关联或创建考点
    matched_kps = resolve_or_create_knowledge_points(chapter, kp_names)

    exam_question = None

    # 6. 构造错题复盘参数
    now = timezone.now()
    # 推荐周末复盘节点：推算至本周末 (周六晚20:00)
    weekday = now.weekday()
    days_ahead = (5 - weekday) if weekday < 5 else (12 - weekday)
    next_review = (now + timedelta(days=days_ahead)).replace(hour=20, minute=0, second=0, microsecond=0)

    # 调用方给了 custom_answer 就原样保存。否则把答案、突破口和避坑指南收成一段。
    if explicit_custom_answer not in (None, ""):
        custom_ans_full = str(explicit_custom_answer).strip()
    else:
        custom_ans_full = str(answer or "")
        extra_sections = []
        if analysis and analysis not in custom_ans_full:
            extra_sections.append(f"### 💡 解题突破口与思路分析\n{analysis}")
        if trap_analysis and trap_analysis not in custom_ans_full:
            extra_sections.append(f"### ⚠️ 易错陷阱与避坑警示\n{trap_analysis}")
        if extra_sections:
            custom_ans_full = (custom_ans_full + "\n\n" + "\n\n".join(extra_sections)).strip()

    # 只有调用方明确给了来源才建或挂错题本。没传就不自动补默认来源。
    raw_source = payload.get("source")
    if raw_source in (None, "") and payload.get("source_category"):
        raw_source = payload.get("source_category")
    source_id = payload.get("source_id")
    if not source_id and isinstance(raw_source, int):
        source_id = raw_source
        raw_source = ""
    elif not source_id and isinstance(raw_source, str) and raw_source.isdigit():
        source_id = int(raw_source)
        raw_source = ""

    source_given = bool(source_id) or (isinstance(raw_source, str) and raw_source.strip())
    if source_given:
        source_obj = resolve_or_create_mistake_source(
            source_id=source_id,
            source_name=raw_source if isinstance(raw_source, str) else None,
            user=target_user,
            subject=subject,
        )
        source_category = source_obj.name if source_obj else (raw_source.strip() if isinstance(raw_source, str) else "")
    else:
        source_obj = None
        source_category = ""

    with rollback_created_files() as created_files:
        with transaction.atomic():
            # 5. 若显式开启双重入库，沉淀至 ExamQuestion
            if dual_write_exam:
                exam_question = ExamQuestion.objects.create(
                    created_by=target_user,
                    subject=subject,
                    year=year,
                    source=payload.get("source", "日常模考/自命题错题录入"),
                    source_file=payload.get("source_file", ""),
                    question_type=question_type,
                    question_number=question_number,
                    chapter=chapter,
                    chapter_name=chapter.name,
                    score=score,
                    difficulty=difficulty,
                    content=content,
                    options=payload.get("options", {}),
                    sub_questions=payload.get("sub_questions", []),
                    answer=answer,
                    analysis=analysis,
                    trap_analysis=trap_analysis,
                )
                if image_bytes:
                    exam_question.raw_image.save(
                        img_filename,
                        ContentFile(image_bytes, name=img_filename),
                        save=True,
                    )
                    if exam_question.raw_image:
                        created_files.append(exam_question.raw_image.path)

                if matched_kps:
                    exam_question.knowledge_points.set(matched_kps)

            mistake = MistakeRecord.objects.create(
                user=target_user,
                question=exam_question,
                subject=subject,
                source=source_obj,
                source_category=source_category,
                custom_content=content,
                custom_answer=custom_ans_full,
                error_reason_type=error_reason_type,
                my_mistake_detail=my_mistake_detail,
                takeaway_notes=takeaway_notes,
                mastery_level=mastery_level,
                error_count=1,
                review_count=0,
                last_reviewed_at=now,
                next_review_at=next_review,
                is_starred=is_starred,
                is_resolved=False,
            )

            if image_bytes:
                mistake.custom_image.save(
                    img_filename,
                    ContentFile(image_bytes, name=img_filename),
                    save=True,
                )
                if mistake.custom_image:
                    created_files.append(mistake.custom_image.path)

            if matched_kps:
                mistake.knowledge_points.set(matched_kps)

    # 7. 构建结构化返回
    admin_mistake_url = f"/admin/mistakes/mistakerecord/{mistake.id}/change/"
    admin_question_url = f"/admin/questions/examquestion/{exam_question.id}/change/" if exam_question else None

    return {
        "success": True,
        "mistake_id": mistake.id,
        "question_id": exam_question.id if exam_question else None,
        "subject": subject.name,
        "source_id": mistake.source_id,
        "source_name": mistake.source.name if mistake.source else mistake.source_category,
        "source_category": mistake.source_category,
        "chapter": chapter.name,
        "knowledge_points": [kp.name for kp in matched_kps],
        "error_reason": mistake.get_error_reason_type_display(),
        "mastery_level_display": mistake.get_mastery_level_display(),
        "next_review_at": next_review.strftime("%Y-%m-%d %H:%M"),
        "admin_mistake_url": admin_mistake_url,
        "admin_question_url": admin_question_url,
        "custom_image": mistake.custom_image.name if mistake.custom_image else "",
        "image_attached": bool(mistake.custom_image),
        "message": _intake_success_message(mistake, next_review),
    }

