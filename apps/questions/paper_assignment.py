# -*- coding: utf-8 -*-
"""
试卷类别与卷次。

政治真题的卷次是年份。2027肖秀荣8套模拟卷的卷次是第一套到第八套。
练习册名只作为试卷类别，不新建 Subject。
"""

POLITICS_SUBJECT_NAME = "考研政治"
POLITICS_SUBJECT_CODE = "politics"
REAL_CATEGORY_NAME = "政治真题"
MOCK_CATEGORY_NAME = "2027肖秀荣8套模拟卷"
DEFAULT_REAL_CATEGORY_NAME = "真题"
MOCK_SEQUENCES = (
    "第一套",
    "第二套",
    "第三套",
    "第四套",
    "第五套",
    "第六套",
    "第七套",
    "第八套",
)
MOCK_QUESTION_ID_START = 4567
MOCK_QUESTION_ID_END = 4604
REAL_YEAR_START = 2010
REAL_YEAR_END = 2026

WORKBOOK_SUBJECT_MESSAGE = (
    "练习册名不能作为科目。请使用科目「考研政治」，"
    "试卷类别填「2027肖秀荣8套模拟卷」，卷次填第一套到第八套。"
)


def is_politics_subject(subject) -> bool:
    """考研政治仍是学科，不因模拟卷另建科目。"""
    if subject is None:
        return False
    name = getattr(subject, "name", "") or ""
    code = getattr(subject, "code", "") or ""
    return name == POLITICS_SUBJECT_NAME or code == POLITICS_SUBJECT_CODE


def is_workbook_subject_name(name: str) -> bool:
    """练习册、套卷名称不能当作 Subject。"""
    text = (name or "").strip()
    if not text:
        return False
    if text in {MOCK_CATEGORY_NAME, "肖秀荣8套模拟卷"}:
        return True
    return "肖秀荣" in text and "套" in text


def real_category_name(subject_name: str) -> str:
    """
    各科真题类别与「政治真题」同一规则。

    去掉科目名称开头的「考研」，末尾加上「真题」。
    考研政治 → 政治真题，考研数学2 → 数学2真题，考研英语1 → 英语1真题。
    没有「考研」前缀的科目直接用全名，如专业课综合真题。
    """
    name = (subject_name or "").strip()
    if name.startswith("考研"):
        name = name[len("考研"):].strip()
    if not name:
        return DEFAULT_REAL_CATEGORY_NAME
    if name.endswith("真题"):
        return name
    return f"{name}真题"


def default_category_name(subject) -> str:
    """未指定类别时归入该科目的真题类别，卷次仍是年份。"""
    if subject is None:
        return DEFAULT_REAL_CATEGORY_NAME
    return real_category_name(getattr(subject, "name", "") or "")


def is_real_exam_category(name: str) -> bool:
    """真题类别的卷次是年份。肖8 这类模拟卷不在此列。"""
    text = (name or "").strip()
    if not text or text == MOCK_CATEGORY_NAME:
        return False
    return text.endswith("真题")


PAPER_IDENTITY_HINT = (
    "认一张卷要同时给出试卷类别 paper_category 和卷次 paper_sequence。"
    "科目加年份不能代替一张卷。"
    "真题类别的卷次是年份；模拟卷的卷次用该类别已有的名称，例如第一套。"
)


def missing_paper_identity_message(paper_category, paper_sequence, year=None) -> str:
    """
    调用方还没指出这一张卷时，返回要补的说明。
    类别和卷次都有时返回空。年份不能顶替卷次。
    """
    del year
    category = (paper_category or "").strip()
    sequence = "" if paper_sequence in (None, "") else str(paper_sequence).strip()
    if category and sequence:
        return ""
    if not category:
        return PAPER_IDENTITY_HINT
    return "请传入卷次 paper_sequence。真题类别填年份，模拟卷填该类别已有卷次。"


def find_existing_subject(name: str, owner=None):
    """只查找已经存在的科目。传入 owner 时按 owner 精确查找，防止不同用户同名学科串号。名称或代码对不上时不新建。"""
    from apps.curriculum.models import Subject

    text = (name or "").strip()
    if not text:
        return None
    qs = Subject.objects.all()
    if owner is not None:
        qs = qs.filter(owner=owner)
    found = qs.filter(name=text).first()
    if found is not None:
        return found
    return qs.filter(code__iexact=text).first()


def subject_paper_catalog(subject) -> str:
    """按该科目已有类别和卷次生成说明，不写死某一个学科。"""
    if subject is None:
        return ""
    categories = list(subject.paper_categories.order_by("id"))
    if not categories:
        return f"科目「{subject.name}」还没有试卷类别。"
    parts = []
    for category in categories:
        sequences = list(category.papers.order_by("id").values_list("sequence", flat=True))
        shown = "、".join(sequences[:12])
        if len(sequences) > 12:
            shown += f" 等 {len(sequences)} 个卷次"
        if not shown:
            shown = "尚无卷次"
        parts.append(f"「{category.name}」卷次：{shown}")
    return f"科目「{subject.name}」已有类别：" + "；".join(parts)


def resolve_intake_paper(subject, paper_category=None, paper_sequence=None, paper_id=None):
    """
    科目已经确认存在之后，核对这一张卷。

    返回 (类别名, 卷次, 错误说明)。
    肖8 和以「真题」结尾的类别可以在录入时建出来；其它没见过的类别名会按该科目已有类别报错。
    paper_id 能唯一定位时，可以不再传类别和卷次。
    """
    from apps.questions.models import ExamPaper, ExamPaperCategory

    catalog = subject_paper_catalog(subject)
    if paper_id not in (None, ""):
        try:
            paper_pk = int(paper_id)
        except (TypeError, ValueError):
            return "", "", f"paper_id 必须是整数。{catalog}"
        paper = (
            ExamPaper.objects.select_related("category")
            .filter(pk=paper_pk, category__subject=subject)
            .first()
        )
        if paper is None:
            return "", "", f"科目「{subject.name}」下没有 paper_id={paper_pk} 的试卷。{catalog}"
        category_name = paper.category.name
        sequence = paper.sequence
        given_category = (paper_category or "").strip()
        given_sequence = "" if paper_sequence in (None, "") else str(paper_sequence).strip()
        if given_category and given_category != category_name:
            return "", "", f"paper_id={paper_pk} 属于「{category_name}」，与传入的 paper_category 不一致。"
        if given_sequence and given_sequence != sequence:
            return "", "", f"paper_id={paper_pk} 的卷次是「{sequence}」，与传入的 paper_sequence 不一致。"
        return category_name, sequence, ""

    category_name = (paper_category or "").strip()
    sequence = "" if paper_sequence in (None, "") else str(paper_sequence).strip()
    if not category_name or not sequence:
        return "", "", (
            "请传入 paper_category 和 paper_sequence，或传入 paper_id。"
            "科目加年份不能代替一张卷。"
            + catalog
        )

    category = ExamPaperCategory.objects.filter(subject=subject, name=category_name).first()
    named_mock = category_name == MOCK_CATEGORY_NAME
    named_real = is_real_exam_category(category_name)
    if category is None and not named_mock and not named_real:
        return "", "", f"科目「{subject.name}」没有试卷类别「{category_name}」。{catalog}"

    if named_mock:
        already = category is not None and category.papers.filter(sequence=sequence).exists()
        if sequence not in MOCK_SEQUENCES and not already:
            return "", "", (
                f"「{category_name}」的卷次是第一套到第八套，不能用「{sequence}」。{catalog}"
            )
        return category_name, sequence, ""

    if named_real:
        if not sequence.isdigit():
            return "", "", f"「{category_name}」的卷次是年份，不能用「{sequence}」。{catalog}"
        return category_name, str(int(sequence)), ""

    # 该科目已有的其他类别：调用方点名的卷次可以新建，不要求事先有这张卷。
    return category_name, sequence, ""


def question_paper_fields(question) -> dict:
    """摘要里标明题目属于哪一张卷。没有挂卷时两个字段都是空字符串。"""
    paper = getattr(question, "paper", None) if question is not None else None
    category = getattr(paper, "category", None) if paper is not None else None
    if paper is None or category is None:
        return {"paper_category": "", "paper_sequence": ""}
    return {"paper_category": category.name, "paper_sequence": paper.sequence}


def normalize_exam_question_filters(model, filters):
    """
    ExamQuestion 认卷用试卷类别和卷次。

    paper_category、paper_sequence 会改写成外键查找。
    科目和 year 一起出现、又没有试卷条件时，拒绝这次查询。
    """
    if getattr(model, "__name__", "") != "ExamQuestion" or not filters:
        return filters, None
    rewritten = dict(filters)
    if "paper_category" in rewritten:
        rewritten["paper__category__name"] = rewritten.pop("paper_category")
    if "paper_sequence" in rewritten:
        rewritten["paper__sequence"] = str(rewritten.pop("paper_sequence"))
    has_paper = any(str(key).startswith("paper") for key in rewritten)
    has_subject = any(
        str(key) == "subject" or str(key).startswith("subject_") or str(key).startswith("subject__")
        for key in rewritten
    )
    has_year = any(
        str(key) == "year" or str(key).startswith("year_") or str(key).startswith("year__")
        for key in rewritten
    )
    if has_subject and has_year and not has_paper:
        return None, (
            "错误: 认卷请用 paper_category 和 paper_sequence，"
            "或 paper__category__name 与 paper__sequence，或 paper 主键。"
            "科目加 year 不能代替一张卷。"
        )
    return rewritten, None


def paper_display(question) -> str:
    """看题时展示这一张卷。旧题还没挂卷时，才退回版本年。"""
    fields = question_paper_fields(question)
    category_name = fields["paper_category"]
    sequence = fields["paper_sequence"]
    if category_name and sequence:
        if is_real_exam_category(category_name) and str(sequence).isdigit():
            return f"{category_name} {sequence}年"
        return f"{category_name} {sequence}"
    year = getattr(question, "year", None) if question is not None else None
    if year:
        return f"{year}年"
    return ""


def assign_politics_papers(subject_model, question_model, category_model, paper_model):
    """
    把已有考研政治题目挂到试卷上。

    只写 paper 外键。主键和 year 保持原值。
    2010–2026 归入「政治真题」，卷次为年份。
    id 4567–4604 归入「2027肖秀荣8套模拟卷」第一套，year 仍为 2027。
    库里还没有这些题时直接返回，测试库不会因此失败。
    """
    politics = subject_model.objects.filter(name=POLITICS_SUBJECT_NAME).first()
    if politics is None:
        politics = subject_model.objects.filter(code=POLITICS_SUBJECT_CODE).first()
    if politics is None:
        return {"real_active": 0, "mock_active": 0}

    real_category, _created = category_model.objects.get_or_create(
        subject_id=politics.id,
        name=REAL_CATEGORY_NAME,
    )
    mock_category, _created = category_model.objects.get_or_create(
        subject_id=politics.id,
        name=MOCK_CATEGORY_NAME,
    )
    mock_paper, _created = paper_model.objects.get_or_create(
        category_id=mock_category.id,
        sequence=MOCK_SEQUENCES[0],
    )
    question_model.objects.filter(
        subject_id=politics.id,
        id__gte=MOCK_QUESTION_ID_START,
        id__lte=MOCK_QUESTION_ID_END,
    ).update(paper_id=mock_paper.id)

    real_questions = question_model.objects.filter(
        subject_id=politics.id,
        year__gte=REAL_YEAR_START,
        year__lte=REAL_YEAR_END,
    ).exclude(
        id__gte=MOCK_QUESTION_ID_START,
        id__lte=MOCK_QUESTION_ID_END,
    )
    for year in real_questions.values_list("year", flat=True).distinct():
        if year is None:
            continue
        paper, _created = paper_model.objects.get_or_create(
            category_id=real_category.id,
            sequence=str(int(year)),
        )
        real_questions.filter(year=year).update(paper_id=paper.id)

    return {
        "real_active": question_model.objects.filter(
            paper__category_id=real_category.id,
            is_active=True,
        ).count(),
        "mock_active": question_model.objects.filter(
            paper__category_id=mock_category.id,
            is_active=True,
        ).count(),
    }


def assign_real_papers_by_year(subject_model, question_model, category_model, paper_model):
    """
    给还没挂卷的在用真题补上该科目的真题类别，卷次是 year。

    只写 paper 外键。主键和 year 保持原值。
    已经挂卷的题不动，因此政治真题和肖8不会被重分。
    没有年份的题先留空，不编造卷次。停用题不归入。
    练习册名不会因此变成科目。
    """
    assigned_by_subject = {}
    for subject in subject_model.objects.all().order_by("id"):
        subject_name = getattr(subject, "name", "") or ""
        if is_workbook_subject_name(subject_name):
            continue
        pending = question_model.objects.filter(
            subject_id=subject.id,
            is_active=True,
            paper_id__isnull=True,
            year__isnull=False,
        )
        if not pending.exists():
            continue
        category_name = real_category_name(subject_name)
        category, _created = category_model.objects.get_or_create(
            subject_id=subject.id,
            name=category_name,
        )
        assigned = 0
        for year in pending.values_list("year", flat=True).distinct():
            paper, _created = paper_model.objects.get_or_create(
                category_id=category.id,
                sequence=str(int(year)),
            )
            assigned += pending.filter(year=year).update(paper_id=paper.id)
        assigned_by_subject[subject_name] = {
            "category": category_name,
            "assigned": assigned,
        }
    return assigned_by_subject
