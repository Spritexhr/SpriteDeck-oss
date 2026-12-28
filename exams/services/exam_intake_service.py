import os
from difflib import SequenceMatcher

from PIL import Image
from django.conf import settings
from django.db import transaction
from apps.common.services.media_service import (
    MediaValidationError,
    assign_image_field,
    clear_image_field,
    resolve_media_source,
    rollback_created_files,
)
from exams.models import Subject, Chapter, KnowledgePoint, ExamQuestion
from exams.services.intake_service import (
    resolve_or_create_subject,
    resolve_or_create_chapter,
    resolve_or_create_knowledge_points,
    clean_question_number,
    _chapter_id_value,
    _match_named_chapter,
)
from apps.questions.paper_assignment import (
    MOCK_CATEGORY_NAME,
    MOCK_SEQUENCES,
    WORKBOOK_SUBJECT_MESSAGE,
    default_category_name,
    is_real_exam_category,
    is_workbook_subject_name,
)


def get_tight_bbox(img, box_coords, pad_x=12, pad_y=10, dark_threshold=245):
    """
    基于 PIL 的自适应紧凑切图算法 (Tight BBox)
    在粗选框范围内扫描暗像素边界，自适应去除上下多余留白或相邻题目文字干扰
    """
    w, h = img.size
    left, top, right, bottom = box_coords
    left = max(0, min(w, int(left)))
    top = max(0, min(h, int(top)))
    right = max(0, min(w, int(right)))
    bottom = max(0, min(h, int(bottom)))

    if right <= left or bottom <= top:
        return (left, top, right, bottom)

    cropped = img.crop((left, top, right, bottom))
    gray = cropped.convert("L")
    cw, ch = gray.size
    pix = gray.load()

    min_x, max_x = cw, 0
    min_y, max_y = ch, 0
    found_dark = False

    for y in range(ch):
        for x in range(cw):
            if pix[x, y] < dark_threshold:
                found_dark = True
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y

    if not found_dark or min_x > max_x or min_y > max_y:
        return (left, top, right, bottom)

    tight_left = max(0, left + min_x - pad_x)
    tight_top = max(0, top + min_y - pad_y)
    tight_right = min(w, left + max_x + pad_x)
    tight_bottom = min(h, top + max_y + pad_y)

    return (tight_left, tight_top, tight_right, tight_bottom)


def convert_box_coords(box_obj, w, h):
    """将归一化 0~1000 坐标或绝对像素坐标统一转换为 (left, top, right, bottom) 像素坐标"""
    if not box_obj:
        return (0, 0, w, h)

    if isinstance(box_obj, dict):
        ymin = box_obj.get("ymin", 0)
        xmin = box_obj.get("xmin", 0)
        ymax = box_obj.get("ymax", 1000)
        xmax = box_obj.get("xmax", 1000)
        # 若使用的是 0~1 浮点比例
        if all(0.0 <= float(v) <= 1.0 for v in [ymin, xmin, ymax, xmax]):
            left = max(0, int(xmin * w))
            top = max(0, int(ymin * h))
            right = min(w, int(xmax * w))
            bottom = min(h, int(ymax * h))
        else:
            # 默认 0~1000 归一化整数
            left = max(0, int(xmin * w / 1000))
            top = max(0, int(ymin * h / 1000))
            right = min(w, int(xmax * w / 1000))
            bottom = min(h, int(ymax * h / 1000))
        return (left, top, right, bottom)

    if isinstance(box_obj, (list, tuple)) and len(box_obj) == 4:
        vals = [float(v) for v in box_obj]
        if all(0.0 <= v <= 1.0 for v in vals):
            return (int(vals[0] * w), int(vals[1] * h), int(vals[2] * w), int(vals[3] * h))
        if any(v > 1000 for v in vals):
            # 已经是绝对像素坐标
            return (int(vals[0]), int(vals[1]), int(vals[2]), int(vals[3]))
        # 默认 0~1000 归一化 (ymin, xmin, ymax, xmax)
        ymin, xmin, ymax, xmax = vals
        return (
            max(0, int(xmin * w / 1000)),
            max(0, int(ymin * h / 1000)),
            min(w, int(xmax * w / 1000)),
            min(h, int(ymax * h / 1000)),
        )

    return (0, 0, w, h)


def normalize_question_type(raw_type, raw_num="", content="", parent_type=None):
    """规范化题型，支持继承主考题题型"""
    t = str(raw_type).upper().strip()
    if parent_type and ("CONTINUATION" in t or "接续" in t or "续" in t or t == ""):
        return parent_type
    if "是非" in t or "判断" in t or "改错" in t or "TRUE_FALSE" in t or "是非" in str(raw_num) or "是非" in content[:30]:
        return "TRUE_FALSE_CORRECTION"
    if "CHOICE" in t or "SINGLE" in t or "MULTIPLE" in t or "选择" in str(raw_num) or "选" in t:
        return "CHOICE"
    if "FILL" in t or "BLANK" in t or "填空" in str(raw_num) or "填" in t:
        return "FILL_BLANK"
    if "SHORT" in t or "简答" in str(raw_num) or "概念" in str(raw_num):
        return "SHORT_ANSWER"
    if "PROOF" in t or "证明" in str(raw_num):
        return "PROOF"
    if "CALC" in t or "COMPREHENSIVE" in t or "计算" in str(raw_num) or "综合" in str(raw_num):
        return "CALCULATION"
    if parent_type:
        return parent_type
    return "CALCULATION"


class ExamWriteError(Exception):
    """真题写入被拒绝。调用方应中止，不得改用删除后重建。"""


_KNOWN_TYPES = {code for code, _label in ExamQuestion.TYPE_CHOICES}
CLEAR_OLD_MESSAGE = (
    "--clear-old 已废除，系统不再物理删除真题。"
    "直接重新入库会按这一张卷（试卷类别与卷次）、题型、题号更新已有题；"
    "只有显式传入 --sync-paper 时，这一张卷里本次名单没有的在用题才会标为停用。"
    "补答案请使用 set_exam_answers。"
)


def canonicalize_question_type(raw_type, raw_num="", content="", parent_type=None):
    """
    SINGLE、MULTIPLE 与 CHOICE 各自原样保存。
    已经是学科题型代码的原样保留，避免把英语 READING_A、CLOZE 等收成 CALCULATION。
    """
    token = str(raw_type or "").upper().strip()
    if token in _KNOWN_TYPES:
        return token
    return normalize_question_type(raw_type, raw_num=raw_num, content=content, parent_type=parent_type)


def _type_aliases(canonical_type):
    return [canonical_type]


def _canonical_of_stored(question_type):
    return str(question_type or "").upper().strip()


def _assign_media(question, field_name, incoming, label, *, user=None, created_files=None):
    """
    统一解析并写入真题图片字段（支持 upload:// 暂存引用、Base64/Data URI、MEDIA_ROOT 相对路径）。
    空字符串或 None 表示不覆盖已有图片，返回 ""。
    """
    if incoming is None:
        return ""
    if isinstance(incoming, str) and not incoming.strip():
        return ""
    try:
        resolved = resolve_media_source(
            incoming,
            user=user,
            label=label,
            allow_local_fs=False,
            prefer_existing_rel=True,
        )
    except MediaValidationError as exc:
        raise ExamWriteError(str(exc)) from exc
    if resolved is None:
        return ""
    return assign_image_field(question, field_name, resolved, created_files=created_files)


def _truncation_type(q_data):
    raw_type_str = str(q_data.get("question_type", "")).upper()
    trunc_type = q_data.get("truncation_type")
    if not trunc_type:
        if q_data.get("is_truncated_at_bottom"):
            trunc_type = "BOTTOM"
        elif q_data.get("is_cross_page_continuation") or "CONTINUATION" in raw_type_str or "接续" in raw_type_str:
            trunc_type = "TOP"
        else:
            trunc_type = "NONE"
    trunc_type = str(trunc_type).upper()
    if trunc_type not in ("NONE", "BOTTOM", "TOP", "BOTH"):
        return "NONE"
    return trunc_type


def _first_alias(item, *keys):
    for key in keys:
        if key in item and item.get(key) is not None:
            return item.get(key)
    return None


def _text_if_present(q_data, *keys):
    for key in keys:
        if key in q_data and q_data.get(key) not in (None, ""):
            return str(q_data.get(key))
    return None


def _find_page_in_dir(raw_dir, source_file, page_num):
    """只在调用方给出的目录内找底图，不跨学科猜测。"""
    root = os.path.realpath(raw_dir)
    candidates = []
    if source_file:
        if os.path.isabs(source_file):
            candidates.append(source_file)
        else:
            candidates.append(os.path.join(root, source_file))
    if page_num:
        number = int(page_num)
        for pattern in (
            f"page_{number:02d}.png",
            f"page_{number:03d}.png",
            f"page_{number:02d}.jpeg",
            f"page_{number:03d}.jpeg",
            f"page_{number:02d}.jpg",
            f"page_{number:03d}.jpg",
        ):
            candidates.append(os.path.join(root, pattern))
    for path in candidates:
        real = os.path.realpath(path)
        if real != root and not real.startswith(root + os.sep):
            continue
        if os.path.isfile(real):
            return real
    return None


def crop_questions_from_raw_dir(questions_list, raw_dir, subject_name, target_year=None):
    """
    离线切图。全部成功后才把相对路径写回题目字典。
    任一题缺少底图、坐标或保存失败，立即失败，此时尚未写数据库。
    """
    if not raw_dir or not os.path.isdir(raw_dir):
        raise ExamWriteError("切图必须显式提供存在的 --raw-dir，不再按年份猜测底图目录")

    subject_text = str(subject_name or "")
    subj_tag = "math2_" if ("数学" in subject_text or "math" in subject_text.lower()) else ""
    prepared = []

    for idx, q_data in enumerate(questions_list, 1):
        year = q_data.get("year") or target_year
        if not year:
            raise ExamWriteError(f"第 {idx} 题缺少年份，无法切图")
        page_num = q_data.get("page")
        q_idx_in_page = q_data.get("q_index_in_page", idx)
        source_file = q_data.get("source_file") or ""
        existing_raw = str(q_data.get("raw_image_path") or q_data.get("raw_image") or "").strip()
        if existing_raw and not q_data.get("question_box"):
            prepared.append(q_data)
            continue
        if not q_data.get("question_box"):
            raise ExamWriteError(f"第 {idx} 题缺少 question_box，无法切图")

        page_path = _find_page_in_dir(raw_dir, source_file, page_num)
        if not page_path:
            raise ExamWriteError(f"第 {idx} 题在 {raw_dir} 中找不到底图")

        raw_scans_save_dir = os.path.join(settings.MEDIA_ROOT, "questions", "raw_scans", str(year))
        diag_images_save_dir = os.path.join(settings.MEDIA_ROOT, "questions", "images", str(year))
        os.makedirs(raw_scans_save_dir, exist_ok=True)
        os.makedirs(diag_images_save_dir, exist_ok=True)

        try:
            with Image.open(page_path) as img:
                width, height = img.size
                clean_filename = f"{year}_{subj_tag}P{int(page_num or 0):02d}_Q{int(q_idx_in_page):02d}.png"
                raw_box = convert_box_coords(q_data.get("question_box"), width, height)
                tight_coords = get_tight_bbox(img, raw_box, pad_x=12, pad_y=10)
                abs_save_path = os.path.join(raw_scans_save_dir, clean_filename)
                img.crop(tight_coords).save(abs_save_path, quality=95)
                q_data["raw_image_path"] = f"questions/raw_scans/{year}/{clean_filename}"
                q_data["crop_coords_pixel"] = {
                    "left": tight_coords[0],
                    "top": tight_coords[1],
                    "right": tight_coords[2],
                    "bottom": tight_coords[3],
                }
                q_data["source_file"] = source_file or os.path.basename(page_path)

                if q_data.get("diagram_box"):
                    diag_filename = f"{year}_{subj_tag}P{int(page_num or 0):02d}_Q{int(q_idx_in_page):02d}_diagram.png"
                    diag_box = convert_box_coords(q_data.get("diagram_box"), width, height)
                    diag_tight = get_tight_bbox(img, diag_box, pad_x=6, pad_y=6)
                    diag_abs = os.path.join(diag_images_save_dir, diag_filename)
                    img.crop(diag_tight).save(diag_abs, quality=95)
                    q_data["diagram_image_path"] = f"questions/images/{year}/{diag_filename}"
        except ExamWriteError:
            raise
        except Exception as exc:
            raise ExamWriteError(f"第 {idx} 题切图失败: {exc}") from exc
        prepared.append(q_data)
    return prepared


def _reject_workbook_subject(subject_name=None, subject=None):
    """练习册名只能做试卷类别，不能变成 Subject。"""
    if is_workbook_subject_name(subject_name or ""):
        raise ExamWriteError(WORKBOOK_SUBJECT_MESSAGE)
    if subject is not None and is_workbook_subject_name(getattr(subject, "name", "")):
        raise ExamWriteError(WORKBOOK_SUBJECT_MESSAGE)


def _category_and_sequence(subject, year, paper_category, paper_sequence):
    """
    解析这一张卷。

    未指定类别时，用该科目的真题类别（政治是「政治真题」，数学2是「数学2真题」），卷次是年份。
    「2027肖秀荣8套模拟卷」必须单独给出第一套到第八套，不能靠年份和真题卷挤在一起。
    """
    category_name = (paper_category or "").strip() or default_category_name(subject)
    sequence = "" if paper_sequence in (None, "") else str(paper_sequence).strip()
    if category_name == MOCK_CATEGORY_NAME:
        if sequence not in MOCK_SEQUENCES:
            raise ExamWriteError("2027肖秀荣8套模拟卷的卷次必须是第一套到第八套")
        return category_name, sequence
    if is_real_exam_category(category_name):
        if not sequence:
            if not year:
                raise ExamWriteError("真题卷次是年份，缺少年份，已拒绝写入")
            sequence = str(int(year))
        if not str(sequence).isdigit():
            raise ExamWriteError(f"{category_name}的卷次是年份")
        if year and int(year) != int(sequence):
            raise ExamWriteError(f"{category_name}的卷次就是年份，与题目年份不一致")
        return category_name, str(int(sequence))
    if not sequence:
        raise ExamWriteError(f"试卷类别「{category_name}」必须给出卷次")
    return category_name, sequence


def _get_paper(subject, category_name, sequence, create, owner=None):
    """按科目下的试卷类别和卷次取得这一张卷。查答案时不顺手建空卷。"""
    from apps.questions.models import ExamPaper, ExamPaperCategory

    resolved_owner = owner if owner is not None else getattr(subject, "owner", None)
    if create:
        category, _created = ExamPaperCategory.objects.get_or_create(
            subject=subject,
            name=category_name,
            defaults={"owner": resolved_owner},
        )
        paper_owner = resolved_owner if resolved_owner is not None else getattr(category, "owner", None)
        paper, _created = ExamPaper.objects.get_or_create(
            category=category,
            sequence=sequence,
            defaults={"owner": paper_owner},
        )
        return paper
    category = ExamPaperCategory.objects.filter(subject=subject, name=category_name).first()
    if category is None:
        return None
    return ExamPaper.objects.filter(category=category, sequence=sequence).first()


def _questions_on_paper(subject, paper, category_name, sequence, *, active):
    """
    这一张卷上的题。

    已经挂上 paper 的题按试卷过滤。尚未挂卷、且属于该科目默认真题类别的旧题，
    仍算这一年的真题卷。模拟卷不收录 paper 为空的同年题目。
    """
    from django.db.models import Q

    query = Q(paper=paper) if paper is not None else Q(pk__in=[])
    if category_name == default_category_name(subject) and str(sequence).isdigit():
        query |= Q(paper__isnull=True, subject=subject, year=int(sequence))
    queryset = ExamQuestion.objects.filter(query)
    if active is True:
        queryset = queryset.filter(is_active=True)
    elif active is False:
        queryset = queryset.filter(is_active=False)
    return queryset


def _scoped_queryset(subject, paper, category_name, sequence, canonical_type, question_number, *, active):
    return _questions_on_paper(subject, paper, category_name, sequence, active=active).filter(
        question_number=question_number,
        question_type__in=_type_aliases(canonical_type),
    )


def _paper_label(category_name, sequence):
    return f"{category_name} {sequence}"


def _pick_inactive(subject, paper, category_name, sequence, canonical_type, question_number):
    rows = list(
        _scoped_queryset(
            subject,
            paper,
            category_name,
            sequence,
            canonical_type,
            question_number,
            active=False,
        ).order_by("id")
    )
    if not rows:
        return None

    def rank(question):
        has_image = 1 if question.raw_image else 0
        has_answer = 1 if (question.answer or "").strip() else 0
        return (has_image, has_answer, -question.id)

    return max(rows, key=rank)


# 章节很多时只回最相近的若干条，落在 5 到 10 之间，避免把整棵章节树塞进错误信息。
_CLOSEST_CHAPTER_LIMIT = 8


def _chapter_path(chapter, by_id):
    """从根到当前章节的路径，例如「马克思主义基本原理 / 第一章」。"""
    names = []
    seen = set()
    current = chapter
    while current is not None and current.id not in seen:
        seen.add(current.id)
        names.append(current.name)
        parent_id = current.parent_id
        current = by_id.get(parent_id) if parent_id else None
    return " / ".join(reversed(names))


def _chapter_similarity(raw_value, chapter, path):
    """章节名或路径与输入越像，分数越高。"""
    query = str(raw_value).strip().casefold()
    name = chapter.name.casefold()
    folded_path = path.casefold()
    score = max(
        SequenceMatcher(None, query, name).ratio(),
        SequenceMatcher(None, query, folded_path).ratio(),
    )
    if query and (query in folded_path or name in query or query in name):
        score += 0.35
    return score


def _closest_chapter_candidates(subject, raw_value):
    """返回最相近的章节。不足 10 个时全部返回，超过 10 个时只留 8 个。"""
    rows = list(Chapter.objects.filter(subject=subject))
    if not rows:
        return []
    by_id = {row.id: row for row in rows}
    query_id = _chapter_id_value(raw_value)
    ranked = []
    for chapter in rows:
        path = _chapter_path(chapter, by_id)
        similarity = _chapter_similarity(raw_value, chapter, path)
        # 传入的是章节 id 时，先按主键距离，再看名称。名称对不上时只比名称。
        distance = abs(chapter.id - query_id) if query_id is not None else 0
        ranked.append((distance, -similarity, chapter.order, chapter.id, path))
    ranked.sort()
    if len(ranked) > 10:
        ranked = ranked[:_CLOSEST_CHAPTER_LIMIT]
    return [(item[3], item[4]) for item in ranked]


def _missing_chapter_message(subject, raw_value):
    shown = raw_value if isinstance(raw_value, str) else str(raw_value)
    candidates = _closest_chapter_candidates(subject, raw_value)
    if candidates:
        listed = "；".join(f"{chapter_id} {path}" for chapter_id, path in candidates)
        catalog = f"相近候选：{listed}。"
    else:
        catalog = "该科目下还没有章节。"
    return (
        f"章节「{shown}」不在科目「{subject.name}」中，没有写入题目。"
        f"{catalog}"
        f"请改用候选中的章节 id，或传 create_missing_chapter=true 新建章节。"
    )


def _resolve_intake_chapter(subject, chapter_value, create_missing, created_chapter_ids):
    """
    真题录入挂章节。对不上时默认报错且不新建。
    create_missing 为真时才按名称建立顶层章节，并把新主键记入 created_chapter_ids。
    """
    chapter_id = _chapter_id_value(chapter_value)
    if chapter_id is not None:
        chapter = Chapter.objects.filter(subject=subject, pk=chapter_id).first()
        if chapter is None:
            raise ExamWriteError(_missing_chapter_message(subject, chapter_value))
        return chapter

    clean_name = str(chapter_value).strip()
    matched = _match_named_chapter(subject, clean_name)
    if matched is not None:
        return matched
    if not create_missing:
        raise ExamWriteError(_missing_chapter_message(subject, clean_name))
    chapter = Chapter.objects.create(subject=subject, name=clean_name)
    if chapter.id not in created_chapter_ids:
        created_chapter_ids.append(chapter.id)
    return chapter


def _upsert_one(
    subject,
    q_data,
    idx,
    target_year,
    created_by,
    paper_category=None,
    paper_sequence=None,
    create_missing_chapter=False,
    created_chapter_ids=None,
    created_files=None,
    owner=None,
):
    year = q_data.get("year") or target_year
    raw_num = q_data.get("question_number", "")
    clean_num = clean_question_number(raw_num, fallback="")
    content_text = str(q_data.get("content") or "").strip()
    canonical_type = canonicalize_question_type(
        q_data.get("question_type", ""),
        raw_num=raw_num,
        content=content_text,
    )
    if not year or not clean_num or not canonical_type:
        raise ExamWriteError(f"第 {idx} 题缺少年份、题型或题号，已拒绝写入")

    category_name, sequence = _category_and_sequence(
        subject,
        year,
        q_data.get("paper_category") or paper_category,
        q_data.get("paper_sequence") if q_data.get("paper_sequence") not in (None, "") else paper_sequence,
    )
    if is_real_exam_category(category_name):
        year = int(sequence)
    effective_owner = owner if owner is not None else (getattr(subject, "owner", None) or created_by)
    paper = _get_paper(subject, category_name, sequence, create=True, owner=effective_owner)
    matches = list(
        _scoped_queryset(subject, paper, category_name, sequence, canonical_type, clean_num, active=True)
    )
    if len(matches) > 1:
        raise ExamWriteError(
            f"{subject.name} {_paper_label(category_name, sequence)} {canonical_type} 第 {clean_num} 题"
            f"命中 {len(matches)} 道在用题，已拒绝更新"
        )

    created = False
    revived = False
    if len(matches) == 1:
        question = matches[0]
    else:
        question = _pick_inactive(subject, paper, category_name, sequence, canonical_type, clean_num)
        if question is None:
            if not content_text:
                raise ExamWriteError(f"第 {idx} 题是新题，但题干为空")
            question = ExamQuestion(
                subject=subject,
                year=year,
                question_number=clean_num,
                paper=paper,
                owner=effective_owner,
            )
            if created_by is not None:
                question.created_by = created_by
            created = True
        else:
            revived = True
        question.is_active = True
    if question.owner_id is None and effective_owner is not None:
        question.owner = effective_owner

    if content_text:
        question.content = content_text
    question.paper = paper
    question.year = year
    question.question_type = canonical_type
    question.question_number = clean_num
    question.truncation_type = _truncation_type(q_data)
    if q_data.get("page") is not None:
        question.page = q_data.get("page")
    if q_data.get("source_file"):
        question.source_file = q_data.get("source_file")
    source_title = q_data.get("source")
    if source_title:
        question.source = source_title
    elif created and not question.source:
        question.source = f"{year}年{subject.name}真题"

    default_score = 3.0 if canonical_type == "TRUE_FALSE_CORRECTION" else (2.0 if canonical_type in ["CHOICE", "FILL_BLANK"] else 10.0)
    if q_data.get("score") not in (None, ""):
        question.score = float(q_data.get("score"))
    elif created:
        question.score = default_score
    if q_data.get("difficulty") not in (None, ""):
        question.difficulty = int(q_data.get("difficulty"))
    if q_data.get("options"):
        question.options = q_data.get("options") or {}
    if q_data.get("sub_questions"):
        question.sub_questions = q_data.get("sub_questions") or []
    if q_data.get("crop_coords_pixel"):
        question.crop_coords = q_data.get("crop_coords_pixel") or {}

    answer_text = _text_if_present(q_data, "answer")
    analysis_text = _text_if_present(q_data, "analysis")
    trap_text = _text_if_present(q_data, "trap_analysis")
    if answer_text is not None:
        question.answer = answer_text
    if analysis_text is not None:
        question.analysis = analysis_text
    if trap_text is not None:
        question.trap_analysis = trap_text

    raw_incoming = q_data.get("raw_image_path", q_data.get("raw_image", ""))
    diag_incoming = q_data.get("diagram_image_path", q_data.get("image", ""))
    ans_img_incoming = q_data.get("answer_image_path", q_data.get("answer_image", ""))

    saved_raw = _assign_media(
        question,
        "raw_image",
        raw_incoming,
        f"第 {idx} 题原卷切图",
        user=created_by,
        created_files=created_files,
    )
    saved_diag = _assign_media(
        question,
        "image",
        diag_incoming,
        f"第 {idx} 题示意图",
        user=created_by,
        created_files=created_files,
    )
    saved_ans_img = _assign_media(
        question,
        "answer_image",
        ans_img_incoming,
        f"第 {idx} 题答案配图",
        user=created_by,
        created_files=created_files,
    )
    images_attached = sum(1 for item in (saved_raw, saved_diag, saved_ans_img) if item)
    if saved_diag and question.content and "![" not in question.content:
        media_url = getattr(settings, "MEDIA_URL", "/media/").rstrip("/") + "/"
        diag_url = f"{media_url}{saved_diag}"
        question.content += f"\n\n![示意图]({diag_url})"

    if question.content and "](questions/images/" in question.content:
        media_url = getattr(settings, "MEDIA_URL", "/media/").rstrip("/") + "/"
        question.content = question.content.replace("](questions/images/", f"]({media_url}questions/images/")

    chapter_value = _first_alias(q_data, "chapter", "chapter_name")
    if isinstance(chapter_value, str) and not chapter_value.strip():
        chapter_value = None
    if chapter_value not in (None, ""):
        chapter = _resolve_intake_chapter(
            subject,
            chapter_value,
            create_missing_chapter,
            created_chapter_ids if created_chapter_ids is not None else [],
        )
        question.chapter = chapter
        question.chapter_name = chapter.name
    elif created:
        chapter = resolve_or_create_chapter(subject, None, owner=effective_owner)
        question.chapter = chapter
        question.chapter_name = chapter.name
    question.save()

    kp_names = q_data.get("knowledge_points") or q_data.get("knowledge_point") or []
    if isinstance(kp_names, str):
        kp_names = [kp_names]
    kp_names = [name for name in kp_names if name]
    if kp_names and question.chapter_id:
        matched = resolve_or_create_knowledge_points(question.chapter, kp_names)
        if matched:
            question.knowledge_points.set(matched)

    q_data["year"] = year
    q_data["question_type"] = canonical_type
    q_data["question_number"] = clean_num
    q_data["truncation_type"] = question.truncation_type
    return question, created, revived, images_attached


def upsert_exam_questions(
    questions_list,
    target_year=None,
    subject_name="化工原理",
    subject=None,
    sync_paper=False,
    created_by=None,
    backup=False,
    paper_category=None,
    paper_sequence=None,
    create_missing_chapter=False,
    owner=None,
):
    """
    按这一张卷 upsert。空切图与空答案不覆盖已有值。
    自然键是试卷类别 + 卷次 + 题型 + 题号。
    在用命中数大于 1 时整批回滚。sync_paper 只停用这一张卷里的缺席题，不删除。
    """
    if isinstance(questions_list, dict):
        questions_list = [questions_list]
    if not questions_list:
        raise ExamWriteError("题目列表为空")

    if backup:
        from exams.services.db_backup import backup_default_sqlite
        backup_default_sqlite()

    _reject_workbook_subject(subject_name, subject)
    lookup_owner = owner if owner is not None else created_by
    subject = subject or resolve_or_create_subject(subject_name, owner=lookup_owner)
    _reject_workbook_subject(subject=subject)
    effective_owner = owner if owner is not None else (getattr(subject, "owner", None) or created_by)
    written = []
    created_ids = []
    created_chapter_ids = []
    inserted = 0
    updated = 0
    images_saved_count = 0

    with rollback_created_files() as created_files:
        with transaction.atomic():
            for idx, q_data in enumerate(questions_list, 1):
                question, created, _revived, img_cnt = _upsert_one(
                    subject,
                    q_data,
                    idx,
                    target_year,
                    created_by,
                    paper_category=paper_category,
                    paper_sequence=paper_sequence,
                    create_missing_chapter=create_missing_chapter,
                    created_chapter_ids=created_chapter_ids,
                    created_files=created_files,
                    owner=effective_owner,
                )
                written.append(question)
                images_saved_count += img_cnt
                if created:
                    inserted += 1
                    created_ids.append(question.id)
                else:
                    updated += 1

            retired_count = 0
            if sync_paper:
                papers = {}
                for question in written:
                    if question.paper_id:
                        papers[question.paper_id] = question.paper
                for paper in papers.values():
                    category_name = paper.category.name
                    sequence = paper.sequence
                    payload_keys = {
                        (_canonical_of_stored(question.question_type), question.question_number)
                        for question in written
                        if question.paper_id == paper.id
                    }
                    rows = _questions_on_paper(
                        subject,
                        paper,
                        category_name,
                        sequence,
                        active=True,
                    )
                    for row in rows:
                        row_key = (_canonical_of_stored(row.question_type), row.question_number)
                        if row_key not in payload_keys:
                            row.is_active = False
                            row.save(update_fields=["is_active", "updated_at"])
                            retired_count += 1

    try:
        from apps.curriculum.services.frequency_service import sync_all_knowledge_point_frequencies
        sync_all_knowledge_point_frequencies(subject=subject)
    except Exception as exc:
        print(f"Warning: 自动反推同步考点频次异常: {exc}")

    return {
        "success": True,
        "year": target_year or (written[0].year if written else None),
        "subject": subject.name,
        "deleted_count": 0,
        "retired_count": retired_count,
        "created_count": inserted,
        "updated_count": updated,
        "images_saved_count": images_saved_count,
        "total_questions_in_db": ExamQuestion.objects.filter(subject=subject, is_active=True).count(),
        "created_ids": created_ids,
        "created_chapter_ids": list(created_chapter_ids),
        "paper_ids": sorted({question.paper_id for question in written if question.paper_id}),
    }


def intake_exam_questions(
    questions_list,
    target_year=None,
    subject_name="化工原理",
    auto_crop=False,
    clear_old=False,
    data_extract_dir=None,
    raw_dir=None,
    sync_paper=False,
    created_by=None,
    backup=False,
    subject=None,
    paper_category=None,
    paper_sequence=None,
    create_missing_chapter=False,
    owner=None,
):
    """
    真题批量录入。默认只 upsert，不切图、不删除。
    auto_crop 为真时，必须先给出 raw_dir，切图全部成功后才写数据库。
    data_extract_dir 保留给旧调用方，入库不再扫描该目录。
    """
    if clear_old:
        raise ExamWriteError(CLEAR_OLD_MESSAGE)
    _reject_workbook_subject(subject_name, subject)
    if isinstance(questions_list, dict):
        questions_list = [questions_list]
    if auto_crop:
        crop_questions_from_raw_dir(
            questions_list,
            raw_dir=raw_dir,
            subject_name=subject.name if subject is not None else subject_name,
            target_year=target_year,
        )
    return upsert_exam_questions(
        questions_list,
        target_year=target_year,
        subject_name=subject_name,
        subject=subject,
        sync_paper=sync_paper,
        created_by=created_by,
        backup=backup,
        paper_category=paper_category,
        paper_sequence=paper_sequence,
        create_missing_chapter=create_missing_chapter,
        owner=owner,
    )


def _answer_queryset(
    subject,
    year,
    question_number,
    question_type=None,
    paper_category=None,
    paper_sequence=None,
):
    """按这一张卷定位题目。同年的另一类卷不会被命中。"""
    clean_num = clean_question_number(str(question_number), fallback="")
    if not clean_num:
        raise ExamWriteError("更新答案必须提供题号")
    category_name, sequence = _category_and_sequence(subject, year, paper_category, paper_sequence)
    paper = _get_paper(subject, category_name, sequence, create=False)
    base = _questions_on_paper(subject, paper, category_name, sequence, active=True)
    if question_type:
        canonical = canonicalize_question_type(question_type)
        qs = base.filter(
            question_number=clean_num,
            question_type__in=_type_aliases(canonical),
        )
        return qs, clean_num, paper
    qs = base.filter(question_number=clean_num)
    stored_types = {_canonical_of_stored(token) for token in qs.values_list("question_type", flat=True)}
    if len(stored_types) > 1:
        raise ExamWriteError(f"第 {clean_num} 题对应多种题型，请指定 question_type")
    return qs, clean_num, paper


def _require_single_question(qs, label):
    count = qs.count()
    if count != 1:
        raise ExamWriteError(f"{label} 命中 {count} 道在用题，已拒绝更新")
    return qs.get()


def set_exam_answers(
    subject_name=None,
    subject=None,
    year=None,
    question_number=None,
    question_type=None,
    question_id=None,
    answer=None,
    analysis=None,
    trap_analysis=None,
    answer_image=None,
    answers=None,
    backup=False,
    paper_category=None,
    paper_sequence=None,
    user=None,
    owner=None,
):
    """只写答案、答案配图、解析、陷阱。按这一张卷定位，命中数不是 1 时整批拒绝。"""
    if backup:
        from exams.services.db_backup import backup_default_sqlite
        backup_default_sqlite()

    effective_owner = owner if owner is not None else user

    def apply_fields(question, answer_value, analysis_value, trap_value, answer_image_value, created_files, label):
        changed = []
        if answer_value is not None:
            question.answer = str(answer_value).strip()
            changed.append("answer")
        if analysis_value is not None:
            question.analysis = str(analysis_value).strip()
            changed.append("analysis")
        if trap_value is not None:
            question.trap_analysis = str(trap_value).strip()
            changed.append("trap_analysis")
        if answer_image_value is not None:
            if isinstance(answer_image_value, str) and not answer_image_value.strip():
                clear_image_field(question, "answer_image")
                changed.append("answer_image")
            else:
                _assign_media(
                    question,
                    "answer_image",
                    answer_image_value,
                    f"{label}答案配图",
                    user=user,
                    created_files=created_files,
                )
                changed.append("answer_image")
        if changed:
            question.save(update_fields=changed + ["updated_at"])
        return changed

    def attach_paper(question, item_year, item_category, item_sequence, located_paper):
        """旧题第一次按这一张卷写答案时挂上试卷，主键不变。"""
        if question.paper_id:
            return
        category_name, sequence = _category_and_sequence(subject, item_year, item_category, item_sequence)
        paper_owner = getattr(subject, "owner", None) or effective_owner
        paper = located_paper or _get_paper(subject, category_name, sequence, create=True, owner=paper_owner)
        question.paper = paper
        question.save(update_fields=["paper", "updated_at"])

    with rollback_created_files() as created_files:
        with transaction.atomic():
            _reject_workbook_subject(subject_name, subject)
            if answers is not None:
                if subject is None:
                    if not subject_name:
                        raise ExamWriteError("批量更新答案必须指定学科")
                    subject = resolve_or_create_subject(subject_name, owner=effective_owner)
                    _reject_workbook_subject(subject=subject)
                updated_items = []
                for item in answers:
                    raw_num = item.get("question_number") or item.get("number") or item.get("num")
                    item_year = item.get("year") or year
                    item_type = item.get("question_type") or question_type
                    item_category = item.get("paper_category") or paper_category
                    item_sequence = item.get("paper_sequence") if item.get("paper_sequence") not in (None, "") else paper_sequence
                    qs, clean_num, located_paper = _answer_queryset(
                        subject,
                        item_year,
                        raw_num,
                        item_type,
                        paper_category=item_category,
                        paper_sequence=item_sequence,
                    )
                    category_name, sequence = _category_and_sequence(subject, item_year, item_category, item_sequence)
                    label = f"{subject.name} {_paper_label(category_name, sequence)} 第 {clean_num} 题"
                    question = _require_single_question(qs, label)
                    attach_paper(question, item_year, item_category, item_sequence, located_paper)
                    changed = apply_fields(
                        question,
                        _first_alias(item, "answer", "reference_answer", "solution"),
                        _first_alias(item, "analysis", "explanation"),
                        _first_alias(item, "trap_analysis", "trap"),
                        _first_alias(item, "answer_image", "answer_image_path"),
                        created_files,
                        label,
                    )
                    updated_items.append({
                        "id": question.id,
                        "question_number": question.question_number,
                        "question_type": question.question_type,
                        "year": question.year,
                        "updated_fields": changed,
                        "answer_image": question.answer_image.name if question.answer_image else "",
                    })
                return {
                    "action": "batch_answers_updated",
                    "subject": subject.name,
                    "updated_count": len(updated_items),
                    "updated_items": updated_items,
                }

            if question_id:
                question = ExamQuestion.objects.filter(pk=question_id, is_active=True).select_related("subject").first()
                if question is None:
                    inactive = ExamQuestion.objects.filter(pk=question_id).first()
                    if inactive is not None and not inactive.is_active:
                        raise ExamWriteError(f"题目 {question_id} 已停用，拒绝更新答案")
                    raise ExamWriteError(f"未找到 ID 为 {question_id} 的在用真题")
                label = f"题目 ID={question_id}"
            else:
                if subject is None:
                    if not subject_name:
                        raise ExamWriteError("请提供 question_id，或提供学科与题号")
                    subject = resolve_or_create_subject(subject_name, owner=effective_owner)
                    _reject_workbook_subject(subject=subject)
                qs, clean_num, located_paper = _answer_queryset(
                    subject,
                    year,
                    question_number,
                    question_type,
                    paper_category=paper_category,
                    paper_sequence=paper_sequence,
                )
                category_name, sequence = _category_and_sequence(subject, year, paper_category, paper_sequence)
                label = f"{subject.name} {_paper_label(category_name, sequence)} 第 {clean_num} 题"
                question = _require_single_question(qs, label)
                attach_paper(question, year, paper_category, paper_sequence, located_paper)

            changed = apply_fields(question, answer, analysis, trap_analysis, answer_image, created_files, label)
            return {
                "action": "answer_updated",
                "id": question.id,
                "subject": question.subject.name if question.subject_id else "",
                "year": question.year,
                "question_number": question.question_number,
                "question_type": question.question_type,
                "updated_fields": changed,
                "answer": question.answer,
                "answer_image": question.answer_image.name if question.answer_image else "",
                "analysis": question.analysis,
                "trap_analysis": question.trap_analysis,
            }
