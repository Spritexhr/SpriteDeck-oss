# -*- coding: utf-8 -*-
"""
卡带按需复刻服务 (Fork Service)

支持已授权用户在 allow_fork=True 的前提下，将只读卡带快照中的
单篇笔记、单张思维导图或单张试卷完整克隆至个人私有库自由编辑。
"""
import copy
from pathlib import Path
from typing import Optional

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q

from apps.cartridges.models import (
    CartridgeRelease,
    CartridgeReleaseChapter,
    CartridgeReleaseKnowledgePoint,
    CartridgeReleaseMindMap,
    CartridgeReleaseNote,
    CartridgeReleasePaper,
    MediaBlob,
)
from apps.cartridges.services.scope_service import normalize_subject_tag
from apps.cartridges.services.slot_service import resolve_cartridge_access
from apps.curriculum.models import Chapter, KnowledgePoint, MindMap, Subject
from apps.questions.models import ExamPaper, ExamPaperCategory, ExamQuestion
from apps.sparks.models import SubjectSpark


def _assert_fork_allowed(user, release: CartridgeRelease) -> None:
    """严格校验用户对卡带的访问权限以及作者是否开启允许复刻"""
    cartridge = release.cartridge
    allowed, err, _ = resolve_cartridge_access(user, cartridge)
    if not allowed:
        raise PermissionError(err or "无权访问该卡带")
    if not cartridge.allow_fork:
        raise PermissionError("作者已关闭该卡带的复刻权限")


def ensure_user_subject(user, subject_tag: str, subject_name: str) -> Subject:
    """获取或创建当前用户私有的目标学科（避免同名冲突）"""
    tag = normalize_subject_tag(subject_tag)
    clean_name = (subject_name or "").strip() or tag or "未分类学科"

    if tag:
        by_code = Subject.objects.filter(owner=user, code__iexact=tag).first()
        if by_code is not None:
            return by_code

    by_name = Subject.objects.filter(owner=user, name=clean_name).first()
    if by_name is not None:
        return by_name

    # 若名称长度超限则安全截断
    return Subject.objects.create(
        owner=user,
        name=clean_name[:50],
        code=(tag[:30] or None),
    )


def ensure_user_chapter(
    user,
    subject: Subject,
    rel_chapter: Optional[CartridgeReleaseChapter],
    cache: dict[int, Chapter],
    in_progress: set[int],
) -> Optional[Chapter]:
    """按 forked_from_uid 或同名规则向上递归确保用户个人库章节存在（防环）"""
    if rel_chapter is None:
        return None
    if rel_chapter.id in cache:
        return cache[rel_chapter.id]
    if rel_chapter.id in in_progress:
        return None

    in_progress.add(rel_chapter.id)
    try:
        parent_ch = (
            ensure_user_chapter(user, subject, rel_chapter.parent, cache, in_progress)
            if rel_chapter.parent_id
            else None
        )

        existing = Chapter.objects.filter(
            subject=subject,
            forked_from_uid=rel_chapter.source_uid,
        ).first()
        if existing is None:
            existing = Chapter.objects.filter(
                subject=subject,
                parent=parent_ch,
                name=rel_chapter.name,
            ).first()
        if existing is None:
            existing = Chapter.objects.create(
                subject=subject,
                parent=parent_ch,
                name=rel_chapter.name[:100],
                order=rel_chapter.order,
                forked_from_uid=rel_chapter.source_uid,
            )

        cache[rel_chapter.id] = existing
        return existing
    finally:
        in_progress.discard(rel_chapter.id)


def ensure_user_chapter_and_kps(
    user,
    subject: Subject,
    rel_chapter: Optional[CartridgeReleaseChapter],
    kp_list: list[CartridgeReleaseKnowledgePoint],
    chapter_cache: Optional[dict[int, Chapter]] = None,
) -> tuple[Optional[Chapter], list[KnowledgePoint]]:
    """确保关联章节与考点在用户个人库中存在并返回映射实例"""
    cache = chapter_cache if chapter_cache is not None else {}
    in_progress: set[int] = set()

    user_chapter = ensure_user_chapter(user, subject, rel_chapter, cache, in_progress)
    ensured_kps: list[KnowledgePoint] = []
    seen_kp_ids: set[int] = set()

    for rel_kp in kp_list:
        kp_ch = ensure_user_chapter(user, subject, rel_kp.chapter, cache, in_progress) or user_chapter
        if kp_ch is None:
            continue

        existing_kp = KnowledgePoint.objects.filter(
            chapter__subject=subject,
            forked_from_uid=rel_kp.source_uid,
        ).first()
        if existing_kp is None:
            existing_kp = KnowledgePoint.objects.filter(
                chapter=kp_ch,
                name=rel_kp.name,
            ).first()
        if existing_kp is None:
            existing_kp = KnowledgePoint.objects.create(
                chapter=kp_ch,
                name=rel_kp.name[:120],
                importance=rel_kp.importance,
                examiner_style=rel_kp.examiner_style or "",
                core_formulas=rel_kp.core_formulas or "",
                summary_notes=rel_kp.summary_notes or "",
                forked_from_uid=rel_kp.source_uid,
            )

        if existing_kp.id not in seen_kp_ids:
            seen_kp_ids.add(existing_kp.id)
            ensured_kps.append(existing_kp)

    return user_chapter, ensured_kps


def copy_blob_to_field(blob: Optional[MediaBlob], field_file) -> bool:
    """将 MediaBlob 文件安全拷贝写入目标 ImageField（不修改原 blob 文件）"""
    if blob is None or not blob.file_path:
        return False

    media_root = Path(settings.MEDIA_ROOT).resolve()
    try:
        src_path = (media_root / blob.file_path).resolve(strict=False)
        src_path.relative_to(media_root)
    except (ValueError, OSError):
        return False

    if not src_path.is_file():
        return False

    data = src_path.read_bytes()
    ext = blob.ext or src_path.suffix.lower() or ".bin"
    filename = f"{blob.sha256[:16]}{ext}"
    field_file.save(filename, ContentFile(data), save=False)
    return True


def build_unique_paper_sequence(category: ExamPaperCategory, base_sequence: str) -> str:
    """为复刻试卷生成在类别下不冲突的卷次名称（严格满足 max_length=20）"""
    base = (base_sequence or "试卷").strip()
    if len(base) <= 20 and not ExamPaper.objects.filter(category=category, sequence=base).exists():
        return base

    suffix = " (复刻)"
    candidate = f"{base[:20 - len(suffix)]}{suffix}"
    if not ExamPaper.objects.filter(category=category, sequence=candidate).exists():
        return candidate

    idx = 2
    while idx < 1000:
        sfx = f"(复刻{idx})"
        candidate = f"{base[:20 - len(sfx)]}{sfx}"
        if not ExamPaper.objects.filter(category=category, sequence=candidate).exists():
            return candidate
        idx += 1

    return base[:20]


def remap_mindmap_kp_ids(obj, uid_to_kp_id: dict[str, int]):
    """在复刻后的导图结构中，若用户个人库已有对应考点则同步回填 db_id"""
    if isinstance(obj, list):
        for item in obj:
            remap_mindmap_kp_ids(item, uid_to_kp_id)
        return
    if not isinstance(obj, dict):
        return

    data = obj.get("data")
    if isinstance(data, dict) and data.get("node_type") == "knowledge_point":
        source_uid = str(data.get("source_kp_uid") or "").strip()
        if source_uid and source_uid in uid_to_kp_id:
            data["db_id"] = uid_to_kp_id[source_uid]

    for value in obj.values():
        if isinstance(value, (dict, list)):
            remap_mindmap_kp_ids(value, uid_to_kp_id)


# 向后兼容私有函数别名
_ensure_user_subject = ensure_user_subject
_ensure_user_chapter = ensure_user_chapter
_ensure_user_chapter_and_kps = ensure_user_chapter_and_kps
_copy_blob_to_field = copy_blob_to_field
_build_unique_paper_sequence = build_unique_paper_sequence
_remap_mindmap_kp_ids = remap_mindmap_kp_ids


def fork_release_note(user, release_note: CartridgeReleaseNote) -> SubjectSpark:
    """将卡带快照中的单篇笔记复刻至用户个人笔记库（可重复复刻）"""
    release = release_note.release
    _assert_fork_allowed(user, release)
    cartridge = release.cartridge

    with transaction.atomic():
        subject = ensure_user_subject(user, cartridge.subject_tag, cartridge.subject_name)
        rel_kps = list(release_note.knowledge_points.select_related("chapter", "chapter__parent"))
        chapter, kps = ensure_user_chapter_and_kps(
            user,
            subject,
            release_note.chapter,
            rel_kps,
        )

        new_note = SubjectSpark(
            user=user,
            subject=subject,
            chapter=chapter,
            title=release_note.title,
            note_type=release_note.note_type or "ARTICLE",
            spark_type=release_note.spark_type or "INTUITION",
            content=release_note.content or "",
            forked_from_release=release,
            forked_from_uid=release_note.source_uid,
        )
        copy_blob_to_field(release_note.image_blob, new_note.image)
        new_note.save()
        if kps:
            new_note.knowledge_points.set(kps)

        # 同步关联题目：优先匹配个人库同源题，否则回退关联快照题目（拔卡后仍保留引用）
        rel_qs = list(release_note.related_questions.all())
        if rel_qs:
            personal_qs_map = {}
            cartridge_qs_map = {}
            for rq in rel_qs:
                matched_q = (
                    ExamQuestion.objects.filter(
                        Q(uid=rq.source_uid) | Q(forked_from_uid=rq.source_uid),
                        owner=user,
                    )
                    .order_by("-is_active", "-id")
                    .first()
                )
                if matched_q is not None:
                    personal_qs_map[matched_q.id] = matched_q
                else:
                    cartridge_qs_map[rq.id] = rq
            if personal_qs_map:
                new_note.related_questions.set(list(personal_qs_map.values()))
            if cartridge_qs_map:
                new_note.related_cartridge_questions.set(list(cartridge_qs_map.values()))

        return new_note


def fork_release_mindmap(user, release_mindmap: CartridgeReleaseMindMap) -> MindMap:
    """将卡带快照中的单张思维导图复刻至用户个人导图库"""
    release = release_mindmap.release
    _assert_fork_allowed(user, release)
    cartridge = release.cartridge

    with transaction.atomic():
        subject = ensure_user_subject(user, cartridge.subject_tag, cartridge.subject_name)
        structure_copy = copy.deepcopy(release_mindmap.structure_data) if isinstance(release_mindmap.structure_data, dict) else {}

        # 若个人库已存在同源考点，自动回填个人考点 db_id
        uid_to_kp_id: dict[str, int] = {}
        for kp in KnowledgePoint.objects.filter(chapter__subject=subject):
            uid_to_kp_id[str(kp.uid)] = kp.id
            if kp.forked_from_uid:
                uid_to_kp_id[str(kp.forked_from_uid)] = kp.id
        if uid_to_kp_id:
            remap_mindmap_kp_ids(structure_copy, uid_to_kp_id)

        return MindMap.objects.create(
            user=user,
            subject=subject,
            title=release_mindmap.title,
            description=release_mindmap.description or "",
            is_default=False,
            structure_data=structure_copy,
            forked_from_release=release,
            forked_from_uid=release_mindmap.source_uid,
        )


def fork_release_paper(user, release_paper: CartridgeReleasePaper) -> tuple[ExamPaper, int]:
    """
    将卡带快照中的单张试卷及全部题目克隆至用户个人题库。

    返回:
      - (new_paper, question_count)
    """
    release = release_paper.release
    _assert_fork_allowed(user, release)
    cartridge = release.cartridge

    with transaction.atomic():
        subject = ensure_user_subject(user, cartridge.subject_tag, cartridge.subject_name)
        category, _ = ExamPaperCategory.objects.get_or_create(
            subject=subject,
            name=release_paper.category_name[:100],
            defaults={"owner": user},
        )
        if category.owner_id is None:
            category.owner = user
            category.save(update_fields=["owner"])

        seq = build_unique_paper_sequence(category, release_paper.sequence)
        new_paper = ExamPaper.objects.create(
            owner=user,
            category=category,
            sequence=seq,
            forked_from_release=release,
            forked_from_uid=release_paper.source_uid,
        )

        rel_questions = list(
            release_paper.questions.select_related(
                "chapter",
                "chapter__parent",
                "raw_image_blob",
                "image_blob",
                "answer_image_blob",
            )
            .prefetch_related("knowledge_points", "knowledge_points__chapter", "knowledge_points__chapter__parent")
            .order_by("page", "id")
        )

        chapter_cache: dict[int, Chapter] = {}
        for rq in rel_questions:
            rel_kps = list(rq.knowledge_points.all())
            user_chapter, user_kps = ensure_user_chapter_and_kps(
                user,
                subject,
                rq.chapter,
                rel_kps,
                chapter_cache=chapter_cache,
            )

            new_q = ExamQuestion(
                owner=user,
                created_by=user,
                subject=subject,
                paper=new_paper,
                year=rq.year,
                source=rq.source or "",
                question_type=rq.question_type,
                question_number=rq.question_number or "",
                page=rq.page,
                chapter=user_chapter,
                chapter_name=user_chapter.name if user_chapter else "",
                score=rq.score,
                difficulty=rq.difficulty,
                truncation_type=rq.truncation_type or "NONE",
                content=rq.content or "",
                options=copy.deepcopy(rq.options) if isinstance(rq.options, dict) else {},
                sub_questions=copy.deepcopy(rq.sub_questions) if isinstance(rq.sub_questions, list) else [],
                answer=rq.answer or "",
                analysis=rq.analysis or "",
                trap_analysis=rq.trap_analysis or "",
                forked_from_release=release,
                forked_from_uid=rq.source_uid,
                is_active=True,
            )
            copy_blob_to_field(rq.raw_image_blob, new_q.raw_image)
            copy_blob_to_field(rq.image_blob, new_q.image)
            copy_blob_to_field(rq.answer_image_blob, new_q.answer_image)
            new_q.save()
            if user_kps:
                new_q.knowledge_points.set(user_kps)

        return new_paper, len(rel_questions)
