# -*- coding: utf-8 -*-
"""
卡带发布与快照打包服务 (Publish Service)

将作者配方中的私有试卷类别/试卷/学科笔记/思维导图打包为不可变的 CartridgeRelease 快照，
自动收集最小章节/考点闭包、脱敏思维导图错题数据、去重归档媒体文件至 MediaBlob，
并生成原生对齐二期 .spritedeck 离线包规范的 manifest.json 与确定性 SHA-256 校验和。
"""
import copy
import hashlib
import json
import re
from collections import Counter
from typing import Optional

from django.db import transaction

from apps.cartridges.models import (
    Cartridge,
    CartridgeRelease,
    CartridgeReleaseChapter,
    CartridgeReleaseKnowledgePoint,
    CartridgeReleaseMindMap,
    CartridgeReleaseNote,
    CartridgeReleasePaper,
    CartridgeReleaseQuestion,
)
from apps.cartridges.services.blob_service import ensure_media_blob
from apps.curriculum.models import Chapter, KnowledgePoint, MindMap
from apps.questions.models import ExamPaper, ExamPaperCategory, ExamQuestion
from apps.sparks.models import SubjectSpark

# 思维导图脱敏时需剥离的私人错题字段
_SENSITIVE_MINDMAP_DATA_KEYS = (
    "mistake_ids",
    "mistake_count",
    "unresolved_count",
    "zero_star_count",
    "starred_count",
)

# 错题角标匹配关键词
_MISTAKE_TAG_KEYWORDS = ("待攻克", "已攻克", "错题")


def _is_mistake_tag(tag_item) -> bool:
    """判断导图标签项是否属于作者私人错题角标"""
    if isinstance(tag_item, dict):
        text = str(tag_item.get("text") or tag_item.get("label") or "")
    else:
        text = str(tag_item or "")
    stripped = text.strip()
    if stripped.startswith(("🔴", "🟢")):
        return True
    return any(kw in stripped for kw in _MISTAKE_TAG_KEYWORDS)


def _walk_sanitize_mindmap(obj, kp_uid_map: dict):
    """递归脱敏导图树中的所有节点 data 并补齐 source_kp_uid"""
    if isinstance(obj, list):
        for item in obj:
            _walk_sanitize_mindmap(item, kp_uid_map)
        return

    if not isinstance(obj, dict):
        return

    data = obj.get("data")
    if isinstance(data, dict):
        for key in _SENSITIVE_MINDMAP_DATA_KEYS:
            data.pop(key, None)

        tags = data.get("tag")
        if isinstance(tags, list):
            filtered_tags = [t for t in tags if not _is_mistake_tag(t)]
            if filtered_tags:
                data["tag"] = filtered_tags
            else:
                data.pop("tag", None)

        if kp_uid_map and data.get("node_type") == "knowledge_point" and "db_id" in data:
            raw_db_id = data.get("db_id")
            kp_uid = None
            if raw_db_id in kp_uid_map:
                kp_uid = kp_uid_map[raw_db_id]
            else:
                try:
                    kp_uid = kp_uid_map.get(int(raw_db_id))
                except (ValueError, TypeError):
                    kp_uid = None
            if kp_uid:
                data["source_kp_uid"] = str(kp_uid)

    for value in obj.values():
        if isinstance(value, (dict, list)):
            _walk_sanitize_mindmap(value, kp_uid_map)


def sanitize_mindmap_structure(
    structure_data: dict,
    kp_uid_map: Optional[dict] = None,
) -> dict:
    """深拷贝并递归清洗思维导图 JSON 结构，剥离作者私人错题数据并注入考点 UID"""
    cleaned = copy.deepcopy(structure_data) if isinstance(structure_data, dict) else {}
    _walk_sanitize_mindmap(cleaned, kp_uid_map or {})
    return cleaned


def suggest_next_version(cartridge: Cartridge) -> str:
    """根据历史发版建议下一个语义版本号（首次为 1.0.0，后续次版本号 +1）"""
    existing_versions = set(
        CartridgeRelease.objects.filter(cartridge=cartridge).values_list("version", flat=True)
    )
    if not existing_versions:
        return "1.0.0"

    latest = CartridgeRelease.objects.filter(cartridge=cartridge).order_by("-created_at", "-id").first()
    base = latest.version.strip() if latest and latest.version else "1.0.0"
    m = re.match(r"^(\d+)\.(\d+)(?:\.(\d+))?", base)
    if m:
        major = int(m.group(1))
        minor = int(m.group(2)) + 1
        candidate = f"{major}.{minor}.0"
        while candidate in existing_versions:
            minor += 1
            candidate = f"{major}.{minor}.0"
        return candidate

    idx = len(existing_versions) + 1
    candidate = f"1.{idx}.0"
    while candidate in existing_versions:
        idx += 1
        candidate = f"1.{idx}.0"
    return candidate


def _canonical_json(data) -> str:
    """序列化为确定性规范 JSON 字符串，供 SHA-256 校验和计算"""
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _collect_chapter_closure(seed_chapter_ids: set[int]) -> dict[int, Chapter]:
    """根据种子章节 ID 向上追溯至根节点的全部父章节，内置防环保护"""
    collected: dict[int, Chapter] = {}
    pending = set(cid for cid in seed_chapter_ids if cid)
    visited = set()

    while pending:
        batch_ids = pending - visited
        if not batch_ids:
            break
        visited.update(batch_ids)
        rows = list(Chapter.objects.filter(id__in=batch_ids).select_related("parent"))
        next_pending = set()
        for ch in rows:
            collected[ch.id] = ch
            if ch.parent_id and ch.parent_id not in visited:
                next_pending.add(ch.parent_id)
        pending = next_pending

    return collected


def _sort_chapters_parent_first(chapters_map: dict[int, Chapter]) -> list[Chapter]:
    """将章节字典按父 -> 子拓扑顺序排序（防环），同层按 order, id 排序"""
    ordered: list[Chapter] = []
    visited: set[int] = set()
    in_stack: set[int] = set()

    def _visit(ch: Chapter):
        if ch.id in visited or ch.id in in_stack:
            return
        in_stack.add(ch.id)
        if ch.parent_id and ch.parent_id in chapters_map:
            _visit(chapters_map[ch.parent_id])
        in_stack.discard(ch.id)
        visited.add(ch.id)
        ordered.append(ch)

    for ch in sorted(chapters_map.values(), key=lambda c: (c.order, c.id)):
        _visit(ch)

    return ordered


def publish_cartridge_release(
    cartridge: Cartridge,
    version: Optional[str] = None,
    changelog: str = "",
    actor=None,
) -> CartridgeRelease:
    """
    将卡带当前配方打包发布为一个不可变的 CartridgeRelease 快照版本。

    抛出:
      - ValueError: 配方为空、版本号重复、或配方下无属于作者的有效对象
    """
    recipe_items = list(cartridge.recipe_items.order_by("sort_order", "id"))
    if not recipe_items:
        raise ValueError("卡带配方为空，请至少添加一套试卷、一篇笔记或一张导图后再发布")

    version_str = (version or "").strip() or suggest_next_version(cartridge)
    if len(version_str) > 32:
        raise ValueError("版本号长度不能超过 32 个字符")
    if CartridgeRelease.objects.filter(cartridge=cartridge, version=version_str).exists():
        raise ValueError(f"版本号 v{version_str} 已存在，请更换新的版本号")

    owner = cartridge.owner

    with transaction.atomic():
        # 1. 展开配方项（严格校验仅收集属于 cartridge.owner 的对象）
        paper_ids: list[int] = []
        seen_paper_ids: set[int] = set()
        note_ids: list[int] = []
        seen_note_ids: set[int] = set()
        mindmap_ids: list[int] = []
        seen_mindmap_ids: set[int] = set()

        for item in recipe_items:
            if item.item_type == "PAPER_CATEGORY":
                cat = ExamPaperCategory.objects.filter(id=item.object_id, owner=owner).first()
                if cat:
                    for pid in cat.papers.filter(owner=owner).order_by("sequence", "id").values_list("id", flat=True):
                        if pid not in seen_paper_ids:
                            seen_paper_ids.add(pid)
                            paper_ids.append(pid)
            elif item.item_type == "PAPER":
                paper = ExamPaper.objects.filter(id=item.object_id, owner=owner).first()
                if paper and paper.id not in seen_paper_ids:
                    seen_paper_ids.add(paper.id)
                    paper_ids.append(paper.id)
            elif item.item_type == "NOTE":
                note = SubjectSpark.objects.filter(id=item.object_id, user=owner).first()
                if note and note.id not in seen_note_ids:
                    seen_note_ids.add(note.id)
                    note_ids.append(note.id)
            elif item.item_type == "MINDMAP":
                mm = MindMap.objects.filter(id=item.object_id, user=owner).first()
                if mm and mm.id not in seen_mindmap_ids:
                    seen_mindmap_ids.add(mm.id)
                    mindmap_ids.append(mm.id)

        if not paper_ids and not note_ids and not mindmap_ids:
            raise ValueError("配方中未找到属于您的有效试卷、笔记或导图，请检查配方后重试")

        papers_by_id = {
            p.id: p
            for p in ExamPaper.objects.filter(id__in=paper_ids, owner=owner).select_related("category")
        }
        papers = [papers_by_id[pid] for pid in paper_ids if pid in papers_by_id]

        questions = list(
            ExamQuestion.objects.filter(paper_id__in=list(papers_by_id.keys()), is_active=True)
            .select_related("paper", "paper__category", "chapter", "subject")
            .prefetch_related("knowledge_points", "subject__question_types")
            .order_by("paper_id", "page", "id")
        )

        notes_by_id = {
            n.id: n
            for n in SubjectSpark.objects.filter(id__in=note_ids, user=owner)
            .select_related("chapter")
            .prefetch_related("knowledge_points", "related_questions", "related_cartridge_questions")
        }
        notes = [notes_by_id[nid] for nid in note_ids if nid in notes_by_id]

        mindmaps_by_id = {
            m.id: m
            for m in MindMap.objects.filter(id__in=mindmap_ids, user=owner)
        }
        mindmaps = [mindmaps_by_id[mid] for mid in mindmap_ids if mid in mindmaps_by_id]

        # 2. 收集章节与考点的最小闭包
        seed_chapter_ids: set[int] = set()
        collected_kps: dict[int, KnowledgePoint] = {}

        for q in questions:
            if q.chapter_id:
                seed_chapter_ids.add(q.chapter_id)
            for kp in q.knowledge_points.all():
                collected_kps[kp.id] = kp
                if kp.chapter_id:
                    seed_chapter_ids.add(kp.chapter_id)

        for n in notes:
            if n.chapter_id:
                seed_chapter_ids.add(n.chapter_id)
            for kp in n.knowledge_points.all():
                collected_kps[kp.id] = kp
                if kp.chapter_id:
                    seed_chapter_ids.add(kp.chapter_id)

        chapters_map = _collect_chapter_closure(seed_chapter_ids)
        ordered_chapters = _sort_chapters_parent_first(chapters_map)

        # 3. 创建快照主记录
        release = CartridgeRelease.objects.create(
            cartridge=cartridge,
            version=version_str,
            changelog=(changelog or "").strip(),
            schema_version="spritedeck-cartridge/v1",
        )

        # 4. 写入章节快照（父 -> 子顺序）
        rel_chapter_map: dict[int, CartridgeReleaseChapter] = {}
        for ch in ordered_chapters:
            parent_rel = rel_chapter_map.get(ch.parent_id) if ch.parent_id else None
            rel_ch = CartridgeReleaseChapter.objects.create(
                release=release,
                source_uid=ch.uid,
                parent=parent_rel,
                name=ch.name,
                order=ch.order,
            )
            rel_chapter_map[ch.id] = rel_ch

        # 5. 写入考点快照并记录源 ID -> UID 映射供导图脱敏注入
        rel_kp_map: dict[int, CartridgeReleaseKnowledgePoint] = {}
        kp_uid_map: dict[int, str] = {}
        for kp in sorted(collected_kps.values(), key=lambda k: (k.chapter_id, -k.importance, k.id)):
            rel_ch = rel_chapter_map.get(kp.chapter_id)
            if rel_ch is None:
                continue
            rel_kp = CartridgeReleaseKnowledgePoint.objects.create(
                release=release,
                source_uid=kp.uid,
                chapter=rel_ch,
                name=kp.name,
                importance=kp.importance,
                frequency=0,
                examiner_style=kp.examiner_style or "",
                core_formulas=kp.core_formulas or "",
                summary_notes=kp.summary_notes or "",
            )
            rel_kp_map[kp.id] = rel_kp
            kp_uid_map[kp.id] = str(kp.uid)

        # 6. 写入试卷快照
        rel_paper_map: dict[int, CartridgeReleasePaper] = {}
        for idx, paper in enumerate(papers):
            rel_p = CartridgeReleasePaper.objects.create(
                release=release,
                source_uid=paper.uid,
                category_uid=paper.category.uid,
                category_name=paper.category.name,
                sequence=paper.sequence,
                order=idx,
            )
            rel_paper_map[paper.id] = rel_p

        # 7. 写入题目快照并统计考点考频、收集媒体仓引用
        kp_freq_counter: Counter[int] = Counter()
        used_blobs: dict[str, dict] = {}
        rel_q_by_source_id: dict[int, CartridgeReleaseQuestion] = {}
        rel_q_by_source_uid: dict[str, CartridgeReleaseQuestion] = {}

        def _track_blob(blob):
            if blob is not None and blob.sha256 not in used_blobs:
                used_blobs[blob.sha256] = {
                    "path": blob.file_path,
                    "sha256": blob.sha256,
                    "size_bytes": blob.size_bytes,
                    "ext": blob.ext,
                }

        item_digests: list[dict] = []

        for rel_ch in rel_chapter_map.values():
            item_digests.append({
                "kind": "chapter",
                "source_uid": str(rel_ch.source_uid),
                "hash": _sha256_text(f"{rel_ch.name}|{rel_ch.order}|{rel_ch.parent.source_uid if rel_ch.parent_id else ''}"),
            })

        for rel_kp in rel_kp_map.values():
            item_digests.append({
                "kind": "kp",
                "source_uid": str(rel_kp.source_uid),
                "hash": _sha256_text(
                    f"{rel_kp.name}|{rel_kp.importance}|{rel_kp.examiner_style}|{rel_kp.core_formulas}|{rel_kp.summary_notes}"
                ),
            })

        for rel_p in rel_paper_map.values():
            item_digests.append({
                "kind": "paper",
                "source_uid": str(rel_p.source_uid),
                "hash": _sha256_text(f"{rel_p.category_uid}|{rel_p.category_name}|{rel_p.sequence}|{rel_p.order}"),
            })

        for q in questions:
            raw_blob = ensure_media_blob(q.raw_image)
            img_blob = ensure_media_blob(q.image)
            ans_blob = ensure_media_blob(q.answer_image)
            _track_blob(raw_blob)
            _track_blob(img_blob)
            _track_blob(ans_blob)

            rel_q = CartridgeReleaseQuestion.objects.create(
                release=release,
                source_uid=q.uid,
                paper=rel_paper_map.get(q.paper_id) if q.paper_id else None,
                chapter=rel_chapter_map.get(q.chapter_id) if q.chapter_id else None,
                year=q.year,
                source=q.source or "",
                question_type=q.question_type,
                question_type_display=q.get_question_type_display(),
                question_number=q.question_number or "",
                page=q.page,
                score=q.score,
                difficulty=q.difficulty,
                truncation_type=q.truncation_type or "NONE",
                content=q.content or "",
                options=copy.deepcopy(q.options) if isinstance(q.options, dict) else {},
                sub_questions=copy.deepcopy(q.sub_questions) if isinstance(q.sub_questions, list) else [],
                answer=q.answer or "",
                analysis=q.analysis or "",
                trap_analysis=q.trap_analysis or "",
                raw_image_blob=raw_blob,
                image_blob=img_blob,
                answer_image_blob=ans_blob,
            )
            rel_q_by_source_id[q.id] = rel_q
            rel_q_by_source_uid[str(q.uid)] = rel_q

            linked_rel_kps = [
                rel_kp_map[kp.id]
                for kp in q.knowledge_points.all()
                if kp.id in rel_kp_map
            ]
            if linked_rel_kps:
                rel_q.knowledge_points.set(linked_rel_kps)
                for rkp in linked_rel_kps:
                    kp_freq_counter[rkp.id] += 1

            item_digests.append({
                "kind": "question",
                "source_uid": str(rel_q.source_uid),
                "hash": _sha256_text(_canonical_json({
                    "paper_uid": str(rel_q.paper.source_uid) if rel_q.paper_id else "",
                    "type": rel_q.question_type,
                    "num": rel_q.question_number,
                    "content": rel_q.content,
                    "options": rel_q.options,
                    "sub_questions": rel_q.sub_questions,
                    "answer": rel_q.answer,
                    "analysis": rel_q.analysis,
                    "trap_analysis": rel_q.trap_analysis,
                    "blobs": [
                        raw_blob.sha256 if raw_blob else "",
                        img_blob.sha256 if img_blob else "",
                        ans_blob.sha256 if ans_blob else "",
                    ],
                })),
            })

        # 8. 回填快照内考点考频
        kps_to_update = []
        for rkp in rel_kp_map.values():
            freq = kp_freq_counter.get(rkp.id, 0)
            if rkp.frequency != freq:
                rkp.frequency = freq
                kps_to_update.append(rkp)
        if kps_to_update:
            CartridgeReleaseKnowledgePoint.objects.bulk_update(kps_to_update, ["frequency"])

        # 9. 写入笔记快照（严格剥离作者私人 related_mistakes）
        for note in notes:
            note_blob = ensure_media_blob(note.image)
            _track_blob(note_blob)

            rel_note = CartridgeReleaseNote.objects.create(
                release=release,
                source_uid=note.uid,
                chapter=rel_chapter_map.get(note.chapter_id) if note.chapter_id else None,
                title=note.title,
                note_type=note.note_type or "ARTICLE",
                spark_type=note.spark_type or "INTUITION",
                content=note.content or "",
                image_blob=note_blob,
            )
            linked_rel_kps = [
                rel_kp_map[kp.id]
                for kp in note.knowledge_points.all()
                if kp.id in rel_kp_map
            ]
            if linked_rel_kps:
                rel_note.knowledge_points.set(linked_rel_kps)

            # 收集同包内关联的快照题目（严禁带出包外题目或作者私人错题）
            linked_rel_qs_map: dict[int, CartridgeReleaseQuestion] = {}
            for q in note.related_questions.all():
                matched_rq = rel_q_by_source_id.get(q.id)
                if matched_rq is not None:
                    linked_rel_qs_map[matched_rq.id] = matched_rq
            for crq in note.related_cartridge_questions.all():
                matched_rq = rel_q_by_source_uid.get(str(crq.source_uid))
                if matched_rq is not None:
                    linked_rel_qs_map[matched_rq.id] = matched_rq
            linked_rel_qs = list(linked_rel_qs_map.values())
            if linked_rel_qs:
                rel_note.related_questions.set(linked_rel_qs)
            related_question_uids = sorted(str(rq.source_uid) for rq in linked_rel_qs)

            item_digests.append({
                "kind": "note",
                "source_uid": str(rel_note.source_uid),
                "hash": _sha256_text(_canonical_json({
                    "title": rel_note.title,
                    "note_type": rel_note.note_type,
                    "spark_type": rel_note.spark_type,
                    "content": rel_note.content,
                    "blob": note_blob.sha256 if note_blob else "",
                    "related_question_uids": related_question_uids,
                })),
            })

        # 10. 写入脱敏思维导图快照
        for mm in mindmaps:
            sanitized = sanitize_mindmap_structure(mm.structure_data or {}, kp_uid_map=kp_uid_map)
            rel_mm = CartridgeReleaseMindMap.objects.create(
                release=release,
                source_uid=mm.uid,
                title=mm.title,
                description=mm.description or "",
                structure_data=sanitized,
            )
            item_digests.append({
                "kind": "mindmap",
                "source_uid": str(rel_mm.source_uid),
                "hash": _sha256_text(_canonical_json({
                    "title": rel_mm.title,
                    "description": rel_mm.description,
                    "structure_data": sanitized,
                })),
            })

        # 11. 生成符合二期 .spritedeck 规范的 manifest.json 与确定性校验和
        files_list = sorted(used_blobs.values(), key=lambda f: f["sha256"])
        stats_json = {
            "chapters_count": len(rel_chapter_map),
            "knowledge_points_count": len(rel_kp_map),
            "papers_count": len(rel_paper_map),
            "questions_count": len(questions),
            "notes_count": len(notes),
            "mindmaps_count": len(mindmaps),
            "media_count": len(files_list),
            "media_total_bytes": sum(f["size_bytes"] for f in files_list),
        }
        manifest_json = {
            "schema": "spritedeck-cartridge/v1",
            "cartridge_uid": str(cartridge.uid),
            "release_uid": str(release.uid),
            "version": version_str,
            "title": cartridge.title,
            "summary": cartridge.summary or "",
            "subject_tag": cartridge.subject_tag or "",
            "subject_name": cartridge.subject_name or "",
            "cover_icon": cartridge.cover_icon or "🎴",
            "cover_color": cartridge.cover_color or "#2563eb",
            "allow_fork": bool(cartridge.allow_fork),
            "author": owner.username if owner else "",
            "changelog": release.changelog,
            "created_at": release.created_at.isoformat(),
            "stats": stats_json,
            "files": files_list,
        }
        item_digests.sort(key=lambda d: (d["kind"], d["source_uid"]))
        checksum = _sha256_text(
            _canonical_json({"manifest": manifest_json, "items": item_digests})
        )

        release.manifest_json = manifest_json
        release.stats_json = stats_json
        release.checksum_sha256 = checksum
        release.save(update_fields=["manifest_json", "stats_json", "checksum_sha256"])

        cartridge.latest_release = release
        cartridge.save(update_fields=["latest_release", "updated_at"])

    return release
