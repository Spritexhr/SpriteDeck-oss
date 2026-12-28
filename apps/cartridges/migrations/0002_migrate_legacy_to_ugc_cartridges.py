# -*- coding: utf-8 -*-
"""
存量数据轻量化无损迁移至 UGC 私有归属，并按 (Subject, ExamPaperCategory) 自动生成初始私密卡带草稿配方。

低配云主机友好设计（< 0.5 秒、< 10 MB 内存、零磁盘图片拷贝）：
- 仅执行纯 SQL 归属回填（Subject / ExamPaperCategory / ExamPaper / ExamQuestion -> owner；系统 MindMap -> user）；
- 仅为含在用题目的试卷类别创建初始 Cartridge(PRIVATE) 与 CartridgeRecipeItem 草稿配方，
  不在 migrate 阶段批量复制全站媒体或创建数千条快照记录；作者可在「卡带中心 → 卡带工坊」按需一键发版
  （发版引擎底层优先使用 os.link 硬链接零拷贝归档媒体，单卡秒级完成）。
"""
from django.conf import settings
from django.db import migrations


def migrate_legacy_to_ugc(apps, schema_editor):
    app_label, model_name = settings.AUTH_USER_MODEL.split(".")
    User = apps.get_model(app_label, model_name)
    default_name = (getattr(settings, "DEFAULT_OWNER_USERNAME", "") or "").strip()
    owner = User.objects.filter(username=default_name, is_active=True).first() if default_name else None
    if owner is None:
        owner = User.objects.filter(is_superuser=True, is_active=True).order_by("id").first()
    if owner is None:
        owner = (
            User.objects.filter(is_active=True).order_by("id").first()
            or User.objects.order_by("id").first()
        )
    if owner is None:
        # 空库（如测试初始化）安全跳过
        return

    Subject = apps.get_model("curriculum", "Subject")
    MindMap = apps.get_model("curriculum", "MindMap")
    ExamPaperCategory = apps.get_model("questions", "ExamPaperCategory")
    ExamPaper = apps.get_model("questions", "ExamPaper")
    ExamQuestion = apps.get_model("questions", "ExamQuestion")

    Cartridge = apps.get_model("cartridges", "Cartridge")
    CartridgeRecipeItem = apps.get_model("cartridges", "CartridgeRecipeItem")

    # 1. 纯 SQL 回填存量归属（原主键 ID 保持不变，零断链）
    Subject.objects.filter(owner__isnull=True).update(owner=owner)
    ExamPaperCategory.objects.filter(owner__isnull=True).update(owner=owner)
    ExamPaper.objects.filter(owner__isnull=True).update(owner=owner)
    ExamQuestion.objects.filter(owner__isnull=True).update(owner=owner)
    MindMap.objects.filter(user__isnull=True).update(user=owner)

    # 2. 按 (Subject, ExamPaperCategory) 为含在用题目的类别生成轻量初始 PRIVATE 卡带草稿配方
    categories = (
        ExamPaperCategory.objects.select_related("subject")
        .filter(owner=owner)
        .order_by("subject__order", "id")
    )
    for cat in categories:
        has_active_q = ExamQuestion.objects.filter(
            paper__category=cat,
            is_active=True,
            owner=owner,
        ).exists()
        if not has_active_q:
            continue

        subj = cat.subject
        subj_tag = (subj.code or "").strip().lower() or (subj.name or "").strip().lower()
        cart_title = f"{subj.name} · {cat.name}" if subj.name not in cat.name else cat.name
        if Cartridge.objects.filter(owner=owner, title=cart_title[:120]).exists():
            continue

        cart = Cartridge.objects.create(
            owner=owner,
            title=cart_title[:120],
            summary=f"由存量试卷类别「{cat.name}」自动生成的初始卡带草稿（请在卡带工坊按需一键发版、改口令或上架广场）",
            subject_tag=subj_tag[:50],
            subject_name=(subj.name or "")[:80],
            cover_icon="📚" if "真题" in cat.name else "🎴",
            cover_color="#2563eb",
            visibility="PRIVATE",
            allow_fork=True,
        )
        CartridgeRecipeItem.objects.get_or_create(
            cartridge=cart,
            item_type="PAPER_CATEGORY",
            object_id=cat.id,
            defaults={"sort_order": 0},
        )


class Migration(migrations.Migration):

    dependencies = [
        ("cartridges", "0001_initial"),
        ("curriculum", "0007_ugc_owner_uid_and_fork_fields"),
        ("questions", "0010_ugc_owner_uid_and_fork_fields"),
        ("sparks", "0004_uid_and_fork_fields"),
        ("mistakes", "0008_cartridge_question_and_snapshot"),
    ]

    operations = [
        migrations.RunPython(migrate_legacy_to_ugc, migrations.RunPython.noop),
    ]
