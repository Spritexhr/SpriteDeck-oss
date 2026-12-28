# -*- coding: utf-8 -*-
"""
卡带系统 (Cartridges) 初始表结构迁移。
仅依赖 settings.AUTH_USER_MODEL，避免与业务模型形成循环迁移依赖。
"""
import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="MediaBlob",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("sha256", models.CharField(db_index=True, max_length=64, unique=True, verbose_name="SHA-256 校验值")),
                ("file_path", models.CharField(help_text="相对于 MEDIA_ROOT 的路径，如 cartridges/blobs/ab/ab12...png", max_length=300, verbose_name="媒体库相对路径")),
                ("ext", models.CharField(help_text="含前导点，如 .png / .jpg", max_length=16, verbose_name="扩展名")),
                ("size_bytes", models.PositiveBigIntegerField(default=0, verbose_name="字节大小")),
                ("width", models.PositiveIntegerField(default=0, verbose_name="宽度(px)")),
                ("height", models.PositiveIntegerField(default=0, verbose_name="高度(px)")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="创建时间")),
            ],
            options={
                "verbose_name": "卡带媒体对象",
                "verbose_name_plural": "卡带媒体仓",
                "db_table": "cartridges_mediablob",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="Cartridge",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("uid", models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, unique=True, verbose_name="全局稳定标识")),
                ("title", models.CharField(max_length=120, verbose_name="卡带标题")),
                ("summary", models.TextField(blank=True, default="", verbose_name="卡带简介")),
                ("subject_tag", models.CharField(blank=True, db_index=True, default="", help_text="标准化学科代号，如 math2、chem803、politics、english1、cs408", max_length=50, verbose_name="学科聚合标签")),
                ("subject_name", models.CharField(blank=True, default="", max_length=80, verbose_name="学科展示名")),
                ("cover_icon", models.CharField(default="🎴", max_length=32, verbose_name="封面图标")),
                ("cover_color", models.CharField(default="#2563eb", max_length=30, verbose_name="封面主题色")),
                ("visibility", models.CharField(choices=[("PRIVATE", "仅自己可见（私有收纳）"), ("UNLISTED", "凭口令/短链访问（不公开检索）"), ("PUBLIC", "公开上架卡带广场")], db_index=True, default="PRIVATE", max_length=16, verbose_name="可见性")),
                ("allow_fork", models.BooleanField(default=True, help_text="是否允许插卡用户将笔记/导图/试卷复刻到个人库自由编辑", verbose_name="允许复刻")),
                ("install_count", models.PositiveIntegerField(default=0, verbose_name="安装人数")),
                ("is_archived", models.BooleanField(db_index=True, default=False, verbose_name="是否归档")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="创建时间")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="更新时间")),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="authored_cartridges", to=settings.AUTH_USER_MODEL, verbose_name="卡带作者")),
            ],
            options={
                "verbose_name": "卡带",
                "verbose_name_plural": "卡带列表",
                "db_table": "cartridges_cartridge",
                "ordering": ["-updated_at", "-id"],
            },
        ),
        migrations.CreateModel(
            name="CartridgeRelease",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("uid", models.UUIDField(db_index=True, default=uuid.uuid4, editable=False, unique=True, verbose_name="发版全局标识")),
                ("version", models.CharField(help_text="语义版本号，如 1.0.0", max_length=32, verbose_name="版本号")),
                ("changelog", models.TextField(blank=True, default="", verbose_name="更新日志")),
                ("schema_version", models.CharField(default="spritedeck-cartridge/v1", max_length=32, verbose_name="清单契约版本")),
                ("manifest_json", models.JSONField(blank=True, default=dict, verbose_name="卡带清单 (manifest.json)")),
                ("stats_json", models.JSONField(blank=True, default=dict, verbose_name="统计摘要")),
                ("checksum_sha256", models.CharField(blank=True, default="", max_length=64, verbose_name="快照内容校验和")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="发布时间")),
                ("cartridge", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="releases", to="cartridges.cartridge", verbose_name="所属卡带")),
            ],
            options={
                "verbose_name": "卡带版本快照",
                "verbose_name_plural": "卡带版本历史",
                "db_table": "cartridges_release",
                "ordering": ["-created_at", "-id"],
            },
        ),
        migrations.AddField(
            model_name="cartridge",
            name="latest_release",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="cartridges.cartridgerelease", verbose_name="最新发布版本"),
        ),
        migrations.CreateModel(
            name="CartridgeRecipeItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("item_type", models.CharField(choices=[("PAPER_CATEGORY", "整套试卷类别"), ("PAPER", "单张试卷"), ("NOTE", "学科笔记"), ("MINDMAP", "思维导图")], max_length=24, verbose_name="配方项类型")),
                ("object_id", models.PositiveBigIntegerField(verbose_name="源对象主键")),
                ("sort_order", models.PositiveIntegerField(default=0, verbose_name="排序")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="添加时间")),
                ("cartridge", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="recipe_items", to="cartridges.cartridge", verbose_name="所属卡带")),
            ],
            options={
                "verbose_name": "卡带配方项",
                "verbose_name_plural": "卡带配方项",
                "db_table": "cartridges_recipeitem",
                "ordering": ["sort_order", "id"],
            },
        ),
        migrations.CreateModel(
            name="CartridgeReleaseChapter",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("source_uid", models.UUIDField(db_index=True, verbose_name="源章节 UID")),
                ("name", models.CharField(max_length=100, verbose_name="章节名称")),
                ("order", models.PositiveIntegerField(default=0, verbose_name="排序")),
                ("parent", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="sub_chapters", to="cartridges.cartridgereleasechapter", verbose_name="父章节")),
                ("release", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="chapters", to="cartridges.cartridgerelease", verbose_name="所属版本")),
            ],
            options={
                "verbose_name": "快照章节",
                "verbose_name_plural": "快照章节",
                "db_table": "cartridges_release_chapter",
                "ordering": ["release", "order", "id"],
            },
        ),
        migrations.CreateModel(
            name="CartridgeReleaseKnowledgePoint",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("source_uid", models.UUIDField(db_index=True, verbose_name="源考点 UID")),
                ("name", models.CharField(max_length=120, verbose_name="考点名称")),
                ("importance", models.PositiveSmallIntegerField(default=3, verbose_name="重要程度")),
                ("frequency", models.PositiveIntegerField(default=0, verbose_name="卡带内考频")),
                ("examiner_style", models.TextField(blank=True, default="", verbose_name="命题风格与陷阱分析")),
                ("core_formulas", models.TextField(blank=True, default="", verbose_name="核心公式与结论")),
                ("summary_notes", models.TextField(blank=True, default="", verbose_name="知识点突破笔记")),
                ("chapter", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="knowledge_points", to="cartridges.cartridgereleasechapter", verbose_name="所属章节")),
                ("release", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="knowledge_points", to="cartridges.cartridgerelease", verbose_name="所属版本")),
            ],
            options={
                "verbose_name": "快照考点",
                "verbose_name_plural": "快照考点",
                "db_table": "cartridges_release_kp",
                "ordering": ["chapter", "-importance", "-frequency", "id"],
            },
        ),
        migrations.CreateModel(
            name="CartridgeReleaseMindMap",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("source_uid", models.UUIDField(db_index=True, verbose_name="源导图 UID")),
                ("title", models.CharField(max_length=120, verbose_name="导图标题")),
                ("description", models.TextField(blank=True, default="", verbose_name="导图说明")),
                ("structure_data", models.JSONField(blank=True, default=dict, verbose_name="脱敏导图结构数据")),
                ("release", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="mindmaps", to="cartridges.cartridgerelease", verbose_name="所属版本")),
            ],
            options={
                "verbose_name": "快照思维导图",
                "verbose_name_plural": "快照思维导图",
                "db_table": "cartridges_release_mindmap",
                "ordering": ["release", "id"],
            },
        ),
        migrations.CreateModel(
            name="CartridgeReleaseNote",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("source_uid", models.UUIDField(db_index=True, verbose_name="源笔记 UID")),
                ("title", models.CharField(max_length=150, verbose_name="笔记标题")),
                ("note_type", models.CharField(default="ARTICLE", max_length=20, verbose_name="笔记形式")),
                ("spark_type", models.CharField(default="INTUITION", max_length=20, verbose_name="灵感类型")),
                ("content", models.TextField(verbose_name="笔记内容")),
                ("chapter", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="notes", to="cartridges.cartridgereleasechapter", verbose_name="所属快照章节")),
                ("image_blob", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="cartridges.mediablob")),
                ("knowledge_points", models.ManyToManyField(blank=True, related_name="notes", to="cartridges.cartridgereleaseknowledgepoint", verbose_name="关联快照考点")),
                ("release", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="notes", to="cartridges.cartridgerelease", verbose_name="所属版本")),
            ],
            options={
                "verbose_name": "快照笔记",
                "verbose_name_plural": "快照笔记",
                "db_table": "cartridges_release_note",
                "ordering": ["release", "id"],
            },
        ),
        migrations.CreateModel(
            name="CartridgeReleasePaper",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("source_uid", models.UUIDField(db_index=True, verbose_name="源试卷 UID")),
                ("category_uid", models.UUIDField(db_index=True, verbose_name="源类别 UID")),
                ("category_name", models.CharField(max_length=100, verbose_name="试卷类别")),
                ("sequence", models.CharField(max_length=20, verbose_name="卷次")),
                ("order", models.PositiveIntegerField(default=0, verbose_name="排序")),
                ("release", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="papers", to="cartridges.cartridgerelease", verbose_name="所属版本")),
            ],
            options={
                "verbose_name": "快照试卷",
                "verbose_name_plural": "快照试卷",
                "db_table": "cartridges_release_paper",
                "ordering": ["release", "category_name", "order", "id"],
            },
        ),
        migrations.CreateModel(
            name="CartridgeReleaseQuestion",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("source_uid", models.UUIDField(db_index=True, verbose_name="源题目 UID")),
                ("year", models.PositiveIntegerField(blank=True, db_index=True, null=True, verbose_name="年份")),
                ("source", models.CharField(blank=True, default="", max_length=100, verbose_name="题目来源")),
                ("question_type", models.CharField(db_index=True, max_length=30, verbose_name="题型代码")),
                ("question_type_display", models.CharField(blank=True, default="", max_length=50, verbose_name="题型显示名")),
                ("question_number", models.CharField(blank=True, default="", max_length=30, verbose_name="题号")),
                ("page", models.PositiveIntegerField(blank=True, null=True, verbose_name="页码")),
                ("score", models.DecimalField(decimal_places=1, default=10.0, max_digits=5, verbose_name="分值")),
                ("difficulty", models.PositiveSmallIntegerField(db_index=True, default=3, verbose_name="难度")),
                ("truncation_type", models.CharField(default="NONE", max_length=10, verbose_name="截断标注")),
                ("content", models.TextField(verbose_name="题干")),
                ("options", models.JSONField(blank=True, default=dict, verbose_name="选项")),
                ("sub_questions", models.JSONField(blank=True, default=list, verbose_name="小问拆解")),
                ("answer", models.TextField(blank=True, default="", verbose_name="参考答案")),
                ("analysis", models.TextField(blank=True, default="", verbose_name="解析")),
                ("trap_analysis", models.TextField(blank=True, default="", verbose_name="易错陷阱")),
                ("answer_image_blob", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="cartridges.mediablob")),
                ("chapter", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="questions", to="cartridges.cartridgereleasechapter", verbose_name="所属快照章节")),
                ("image_blob", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="cartridges.mediablob")),
                ("knowledge_points", models.ManyToManyField(blank=True, related_name="questions", to="cartridges.cartridgereleaseknowledgepoint", verbose_name="关联快照考点")),
                ("paper", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="questions", to="cartridges.cartridgereleasepaper", verbose_name="所属快照试卷")),
                ("raw_image_blob", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to="cartridges.mediablob")),
                ("release", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="questions", to="cartridges.cartridgerelease", verbose_name="所属版本")),
            ],
            options={
                "verbose_name": "快照题目",
                "verbose_name_plural": "快照题目",
                "db_table": "cartridges_release_question",
                "ordering": ["release", "-year", "page", "id"],
            },
        ),
        migrations.CreateModel(
            name="CartridgeShareCode",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.CharField(db_index=True, max_length=32, unique=True, verbose_name="分享口令")),
                ("label", models.CharField(blank=True, default="", max_length=80, verbose_name="备注标签")),
                ("max_uses", models.PositiveIntegerField(blank=True, null=True, verbose_name="最大可用次数")),
                ("used_count", models.PositiveIntegerField(default=0, verbose_name="已使用次数")),
                ("expires_at", models.DateTimeField(blank=True, null=True, verbose_name="过期时间")),
                ("is_revoked", models.BooleanField(db_index=True, default=False, verbose_name="是否已撤销")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="创建时间")),
                ("cartridge", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="share_codes", to="cartridges.cartridge", verbose_name="所属卡带")),
                ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="created_share_codes", to=settings.AUTH_USER_MODEL, verbose_name="创建者")),
            ],
            options={
                "verbose_name": "卡带分享口令",
                "verbose_name_plural": "卡带分享口令",
                "db_table": "cartridges_sharecode",
                "ordering": ["-created_at", "-id"],
            },
        ),
        migrations.CreateModel(
            name="UserCartridgeInstall",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("is_mounted", models.BooleanField(db_index=True, default=True, verbose_name="是否插卡生效")),
                ("installed_at", models.DateTimeField(auto_now_add=True, verbose_name="安装时间")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="更新时间")),
                ("cartridge", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="installs", to="cartridges.cartridge", verbose_name="卡带")),
                ("installed_release", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="active_installs", to="cartridges.cartridgerelease", verbose_name="当前安装版本")),
                ("redeemed_via_code", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to="cartridges.cartridgesharecode", verbose_name="兑换口令")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="cartridge_installs", to=settings.AUTH_USER_MODEL, verbose_name="用户")),
            ],
            options={
                "verbose_name": "用户卡带槽位",
                "verbose_name_plural": "用户卡带槽位",
                "db_table": "cartridges_install",
                "ordering": ["-updated_at", "-id"],
            },
        ),
        migrations.AddConstraint(
            model_name="cartridgerelease",
            constraint=models.UniqueConstraint(fields=("cartridge", "version"), name="uniq_cartridge_release_version"),
        ),
        migrations.AddConstraint(
            model_name="cartridgerecipeitem",
            constraint=models.UniqueConstraint(fields=("cartridge", "item_type", "object_id"), name="uniq_cartridge_recipe_item"),
        ),
        migrations.AddConstraint(
            model_name="usercartridgeinstall",
            constraint=models.UniqueConstraint(fields=("user", "cartridge"), name="uniq_user_cartridge_install"),
        ),
    ]
