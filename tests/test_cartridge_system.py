# -*- coding: utf-8 -*-
"""
卡带系统 (Cartridges) 与完全平等 UGC 隔离全链路自动化验收测试套件

覆盖 12 项核心验收场景：
1. 同名学科 UGC 隔离与单用户唯一约束
2. 跨用户严格零越权（五大视图 + 搜索 + 单条详情 404）
3. 发版不可变快照与 MediaBlob SHA-256 去重
4. 发版隐私脱敏（思维导图剥离私人错题 ID/角标，笔记剥离 related_mistakes）
5. 草稿改动/删除不影响已发布不可变快照
6. 三级可见性（PRIVATE / UNLISTED / PUBLIC）与口令次数/过期/撤销控制
7. 多卡热插拔、作者自插去重、`scope=personal` 聚焦与拔卡即隐身
8. 版本升级提醒与一键升版
9. Copy-on-Write 按需复刻（笔记/导图/试卷，重复建章保护）与 allow_fork=False 拦截
10. 拔卡并卸载后错题永久快照保底（is_snapshot_backed=True）
11. 普通用户 Web 私有 CRUD 闭环（建科/建章/建卷/收纳隐藏/录题与 LaTeX 校验）
12. MCP 卡带三工具闭环与严格按调用者 owner 隔离
"""
import asyncio
import datetime
import io
import json
import tempfile
import shutil

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import Client, TransactionTestCase, override_settings
from django.utils import timezone
from PIL import Image

from apps.cartridges.models import (
    Cartridge,
    CartridgeRecipeItem,
    CartridgeRelease,
    CartridgeReleaseMindMap,
    CartridgeReleaseNote,
    CartridgeReleasePaper,
    CartridgeReleaseQuestion,
    CartridgeShareCode,
    MediaBlob,
    UserCartridgeInstall,
)
from apps.curriculum.models import Chapter, KnowledgePoint, MindMap, Subject
from apps.mistakes.models import MistakeRecord
from apps.questions.models import ExamPaper, ExamPaperCategory, ExamQuestion
from apps.sparks.models import SubjectSpark
from mcp_server import create_mcp_server
from mcp_server.auth import auth_manager

User = get_user_model()


def _make_png_bytes(color=(37, 99, 235), size=(64, 48)) -> bytes:
    """生成真实有效的 PNG 字节流"""
    buf = io.BytesIO()
    img = Image.new("RGB", size, color=color)
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_uploaded_png(name="diagram.png", color=(37, 99, 235), size=(64, 48)) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, _make_png_bytes(color=color, size=size), content_type="image/png")


class CartridgeSystemFullFlowTests(TransactionTestCase):
    """卡带系统全链路 12 大验收场景回归测试"""

    def setUp(self):
        self._tmp_media = tempfile.mkdtemp(prefix="spritedeck_test_media_")
        self._media_override = override_settings(MEDIA_ROOT=self._tmp_media)
        self._media_override.enable()

        self.user_a = User.objects.create_user(username="author_a", password="pw_author_a_123")
        self.user_b = User.objects.create_user(username="learner_b", password="pw_learner_b_123")

        self.client_a = Client()
        self.client_a.force_login(self.user_a)

        self.client_b = Client()
        self.client_b.force_login(self.user_b)

    def tearDown(self):
        self._media_override.disable()
        shutil.rmtree(self._tmp_media, ignore_errors=True)

    # ------------------------------------------------------------------
    # 测试夹具构造器
    # ------------------------------------------------------------------
    def _seed_author_bundle(
        self,
        *,
        user=None,
        subject_name="考研数学2",
        subject_code="math2",
        png_bytes=None,
        marker="ALPHA_SECRET_MATH",
    ):
        """为指定作者造一套完整资产：学科、章节(父+子)、考点、类别、试卷、题目(含图)、错题、笔记、导图"""
        owner = user or self.user_a
        subj = Subject.objects.create(owner=owner, name=subject_name, code=subject_code, order=1)
        ch_root = Chapter.objects.create(subject=subj, name="第一章 函数与极限", order=1)
        ch_sub = Chapter.objects.create(subject=subj, parent=ch_root, name="第一节 等价无穷小", order=1)
        kp = KnowledgePoint.objects.create(
            chapter=ch_sub,
            name=f"等价无穷小替换_{marker}",
            importance=5,
            core_formulas=r"$\sin x \sim x$",
            summary_notes=f"考点突破_{marker}",
        )
        cat = ExamPaperCategory.objects.create(owner=owner, subject=subj, name="历年真题")
        paper = ExamPaper.objects.create(owner=owner, category=cat, sequence="2025")

        img_data = png_bytes if png_bytes is not None else _make_png_bytes()
        q = ExamQuestion.objects.create(
            owner=owner,
            created_by=owner,
            subject=subj,
            paper=paper,
            year=2025,
            source="2025真题",
            question_type="SINGLE",
            question_number="1",
            page=1,
            score=5,
            difficulty=3,
            content=rf"求极限 $\lim_{{x \to 0}} \frac{{\sin x}}{{x}}$（{marker}）",
            options={"A": "1", "B": "0", "C": "2", "D": "-1"},
            answer="A",
            analysis=f"重要极限，结果为 1（{marker}）",
            raw_image=SimpleUploadedFile("q_raw.png", img_data, content_type="image/png"),
        )
        q.knowledge_points.add(kp)

        mistake = MistakeRecord.objects.create(
            user=owner,
            subject=subj,
            question=q,
            source_category="私人错题本",
            my_mistake_detail=f"私人错题细节_{marker}",
            is_resolved=False,
        )
        mistake.knowledge_points.add(kp)

        note = SubjectSpark.objects.create(
            user=owner,
            subject=subj,
            chapter=ch_sub,
            title=f"极限核心技巧_{marker}",
            note_type="ARTICLE",
            spark_type="TRICK",
            content=f"遇到未定式先化简（{marker}）",
            image=SimpleUploadedFile("note_img.png", img_data, content_type="image/png"),
        )
        note.knowledge_points.add(kp)
        note.related_mistakes.add(mistake)

        mm = MindMap.objects.create(
            user=owner,
            subject=subj,
            title=f"极限知识脉络图_{marker}",
            description="用于脱敏与复刻测试",
            structure_data={
                "data": {
                    "text": "极限总览",
                    "node_type": "root",
                    "mistake_ids": [mistake.id],
                    "mistake_count": 2,
                    "unresolved_count": 2,
                    "tag": ["🔴 2 待攻克", "核心章节"],
                },
                "children": [
                    {
                        "data": {
                            "text": kp.name,
                            "node_type": "knowledge_point",
                            "db_id": kp.id,
                            "mistake_ids": [mistake.id],
                            "mistake_count": 2,
                            "unresolved_count": 2,
                            "tag": ["🔴 2 待攻克", "🟢 1 已攻克", "⭐ 5"],
                        },
                        "children": [],
                    }
                ],
            },
        )

        return {
            "subject": subj,
            "chapter_root": ch_root,
            "chapter_sub": ch_sub,
            "kp": kp,
            "category": cat,
            "paper": paper,
            "question": q,
            "mistake": mistake,
            "note": note,
            "mindmap": mm,
            "png_bytes": img_data,
        }

    def _create_and_publish_cartridge(
        self,
        client,
        bundle,
        *,
        title="数学二高频卡带",
        visibility="PUBLIC",
        allow_fork=True,
        subject_tag="math2",
        subject_name="考研数学2",
        version="1.0.0",
        publish_immediately=True,
    ):
        payload = {
            "title": title,
            "summary": "精选真题与笔记",
            "subject_tag": subject_tag,
            "subject_name": subject_name,
            "visibility": visibility,
            "allow_fork": allow_fork,
            "publish_immediately": publish_immediately,
            "version": version,
            "changelog": "初始发布",
            "recipe_items": [
                {"item_type": "PAPER_CATEGORY", "object_id": bundle["category"].id, "sort_order": 0},
                {"item_type": "NOTE", "object_id": bundle["note"].id, "sort_order": 1},
                {"item_type": "MINDMAP", "object_id": bundle["mindmap"].id, "sort_order": 2},
            ],
        }
        resp = client.post(
            "/api/v1/cartridges/create/",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201, resp.content.decode("utf-8"))
        return resp.json()

    # ------------------------------------------------------------------
    # 场景 1：同名学科 UGC 隔离
    # ------------------------------------------------------------------
    def test_01_same_name_subject_ugc_isolation(self):
        sub_a = Subject.objects.create(owner=self.user_a, name="考研数学2", code="math2")
        sub_b = Subject.objects.create(owner=self.user_b, name="考研数学2", code="math2")
        self.assertNotEqual(sub_a.id, sub_b.id)
        self.assertEqual(sub_a.name, sub_b.name)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Subject.objects.create(owner=self.user_a, name="考研数学2", code="math2_dup")

    # ------------------------------------------------------------------
    # 场景 2：跨用户严格零越权
    # ------------------------------------------------------------------
    def test_02_strict_cross_user_zero_leakage(self):
        bundle = self._seed_author_bundle(marker="SECRET_A_ONLY")

        # 列表 / 知识树 / 元数据 / 笔记 / 导图 / 全局搜索 全为空或不含 A 数据
        q_resp = self.client_b.get("/api/v1/questions/")
        self.assertEqual(q_resp.status_code, 200)
        self.assertEqual(q_resp.json()["total"], 0)
        self.assertEqual(q_resp.json()["results"], [])

        tree_resp = self.client_b.get("/api/v1/knowledge-tree/")
        self.assertEqual(tree_resp.status_code, 200)
        self.assertEqual(tree_resp.json()["tree"], [])

        meta_resp = self.client_b.get("/api/v1/meta/")
        self.assertEqual(meta_resp.status_code, 200)
        meta = meta_resp.json()
        self.assertEqual(meta["subjects"], [])
        self.assertEqual(meta["chapters"], [])
        self.assertEqual(meta["papers"], [])

        sparks_resp = self.client_b.get("/api/v1/sparks/")
        self.assertEqual(sparks_resp.status_code, 200)
        self.assertEqual(sparks_resp.json()["results"], [])

        mm_resp = self.client_b.get("/api/v1/mindmap/list/")
        self.assertEqual(mm_resp.status_code, 200)
        mm_data = mm_resp.json()
        self.assertEqual(mm_data["system_maps"], [])
        self.assertEqual(mm_data["user_maps"], [])
        self.assertEqual(mm_data["cartridge_maps"], [])

        search_resp = self.client_b.get("/api/v1/search/global/?q=SECRET_A_ONLY")
        self.assertEqual(search_resp.status_code, 200)
        sd = search_resp.json()
        self.assertEqual(sd["questions"], [])
        self.assertEqual(sd["knowledge_points"], [])
        self.assertEqual(sd["sparks"], [])
        self.assertEqual(sd["mistakes"], [])

        # 直接按主键访问 A 的题目和考点 -> 404
        self.assertEqual(self.client_b.get(f"/api/v1/questions/{bundle['question'].id}/").status_code, 404)
        self.assertEqual(self.client_b.get(f"/api/v1/knowledge-points/{bundle['kp'].id}/").status_code, 404)

    # ------------------------------------------------------------------
    # 场景 3：发版不可变快照与 MediaBlob SHA-256 去重
    # ------------------------------------------------------------------
    def test_03_immutable_release_and_mediablob_dedup(self):
        same_png = _make_png_bytes(color=(16, 185, 129), size=(80, 60))
        bundle = self._seed_author_bundle(png_bytes=same_png, marker="DEDUP_V1")

        created = self._create_and_publish_cartridge(
            self.client_a, bundle, title="去重测试卡带1", version="1.0.0"
        )
        cart_id = created["cartridge"]["id"]
        self.assertEqual(MediaBlob.objects.count(), 1)

        # 再发 v1.1.0
        pub_v2 = self.client_a.post(
            f"/api/v1/cartridges/{cart_id}/publish/",
            data=json.dumps({"version": "1.1.0", "changelog": "二次打包同图"}),
            content_type="application/json",
        )
        self.assertEqual(pub_v2.status_code, 200)
        self.assertEqual(MediaBlob.objects.count(), 1)

        # 另建卡带使用同图再打包
        self._create_and_publish_cartridge(
            self.client_a, bundle, title="去重测试卡带2", version="1.0.0"
        )
        self.assertEqual(MediaBlob.objects.count(), 1)

    # ------------------------------------------------------------------
    # 场景 4：发版隐私脱敏
    # ------------------------------------------------------------------
    def test_04_release_privacy_sanitization(self):
        bundle = self._seed_author_bundle(marker="SANITIZE")
        created = self._create_and_publish_cartridge(self.client_a, bundle, version="1.0.0")
        release_id = created["published_release"]["id"]

        rel_mm = CartridgeReleaseMindMap.objects.get(release_id=release_id)
        serialized_mm = json.dumps(rel_mm.structure_data, ensure_ascii=False)
        for forbidden in ("mistake_ids", "unresolved_count", "mistake_count", "🔴 2 待攻克", "🟢 1 已攻克"):
            self.assertNotIn(forbidden, serialized_mm)
        # 保留非错题标签并写入 source_kp_uid
        self.assertIn("核心章节", serialized_mm)
        self.assertIn(str(bundle["kp"].uid), serialized_mm)

        # 笔记快照模型无 related_mistakes 字段，API 返回也不泄露任何私人错题 ID
        rel_note = CartridgeReleaseNote.objects.get(release_id=release_id)
        self.assertFalse(hasattr(rel_note, "related_mistakes"))
        self.assertEqual(
            self.client_a.post(f"/api/v1/cartridges/{created['cartridge']['id']}/install/").status_code,
            200,
        )
        # B 安装后检查笔记序列化
        self.assertEqual(
            self.client_b.post(f"/api/v1/cartridges/{created['cartridge']['id']}/install/").status_code,
            200,
        )
        b_sparks = self.client_b.get("/api/v1/sparks/").json()["results"]
        self.assertEqual(len(b_sparks), 1)
        self.assertEqual(b_sparks[0]["related_mistakes"], [])
        self.assertEqual(b_sparks[0]["mistake_ids"], [])

    # ------------------------------------------------------------------
    # 场景 5：草稿改动/删除不影响已发布快照
    # ------------------------------------------------------------------
    def test_05_draft_edits_do_not_mutate_published_snapshot(self):
        bundle = self._seed_author_bundle(marker="IMMUTABLE_ORIG")
        created = self._create_and_publish_cartridge(self.client_a, bundle, version="1.0.0")
        release_id = created["published_release"]["id"]

        rel_q_before = CartridgeReleaseQuestion.objects.get(release_id=release_id)
        orig_content = rel_q_before.content
        orig_blob_id = rel_q_before.raw_image_blob_id
        self.assertIsNotNone(orig_blob_id)

        # 作者修改原题并删掉原图、原笔记
        q = bundle["question"]
        q.content = "已篡改的草稿题干 NEW_DRAFT"
        q.raw_image.delete(save=False)
        q.raw_image = None
        q.save()
        bundle["note"].delete()

        # 已发布的 v1.0.0 快照与 MediaBlob 仍保持发版原貌
        rel_q_after = CartridgeReleaseQuestion.objects.get(release_id=release_id)
        self.assertEqual(rel_q_after.content, orig_content)
        self.assertIn("IMMUTABLE_ORIG", rel_q_after.content)
        self.assertEqual(rel_q_after.raw_image_blob_id, orig_blob_id)
        self.assertTrue(MediaBlob.objects.filter(id=orig_blob_id).exists())
        self.assertTrue(CartridgeReleaseNote.objects.filter(release_id=release_id).exists())

    # ------------------------------------------------------------------
    # 场景 6：三级可见性与口令控制
    # ------------------------------------------------------------------
    def test_06_visibility_and_share_code_controls(self):
        bundle = self._seed_author_bundle(marker="VIS_TEST")

        # 1) PRIVATE: 他人无法在 catalog 看见、无法 install
        priv = self._create_and_publish_cartridge(
            self.client_a, bundle, title="私有卡带", visibility="PRIVATE"
        )
        priv_id = priv["cartridge"]["id"]
        self.assertEqual(self.client_b.get("/api/v1/cartridges/catalog/").json()["count"], 0)
        self.assertEqual(self.client_b.post(f"/api/v1/cartridges/{priv_id}/install/").status_code, 403)

        # 2) UNLISTED: 口令预览、max_uses=1、过期口令、撤销口令
        unlisted = self._create_and_publish_cartridge(
            self.client_a, bundle, title="口令卡带", visibility="UNLISTED"
        )
        unlisted_id = unlisted["cartridge"]["id"]
        self.assertEqual(self.client_b.get("/api/v1/cartridges/catalog/").json()["count"], 0)
        self.assertEqual(self.client_b.post(f"/api/v1/cartridges/{unlisted_id}/install/").status_code, 403)

        # 生成 max_uses=1 口令
        c1_resp = self.client_a.post(
            f"/api/v1/cartridges/{unlisted_id}/share-codes/",
            data=json.dumps({"label": "一次性", "max_uses": 1}),
            content_type="application/json",
        )
        self.assertEqual(c1_resp.status_code, 201)
        code_once = c1_resp.json()["share_code"]["code"]

        # 预览不消耗次数
        prev_resp = self.client_b.post(
            "/api/v1/cartridges/redeem/",
            data=json.dumps({"code": code_once, "preview_only": True}),
            content_type="application/json",
        )
        self.assertEqual(prev_resp.status_code, 200)
        self.assertTrue(prev_resp.json()["preview"])
        self.assertEqual(CartridgeShareCode.objects.get(code=code_once).used_count, 0)

        # 首次兑换成功
        red1 = self.client_b.post(
            "/api/v1/cartridges/redeem/",
            data=json.dumps({"code": code_once}),
            content_type="application/json",
        )
        self.assertEqual(red1.status_code, 200)
        self.assertTrue(red1.json()["created"])

        # 第二次兑换被拒（另一用户 user_c 尝试）
        user_c = User.objects.create_user(username="learner_c", password="pw_c_123")
        client_c = Client()
        client_c.force_login(user_c)
        red2 = client_c.post(
            "/api/v1/cartridges/redeem/",
            data=json.dumps({"code": code_once}),
            content_type="application/json",
        )
        self.assertEqual(red2.status_code, 400)
        self.assertIn("最大兑换次数", red2.json()["error"])

        # 过期口令被拒
        past_iso = (timezone.now() - datetime.timedelta(hours=1)).isoformat()
        c_exp_resp = self.client_a.post(
            f"/api/v1/cartridges/{unlisted_id}/share-codes/",
            data=json.dumps({"label": "已过期", "expires_at": past_iso}),
            content_type="application/json",
        )
        self.assertEqual(c_exp_resp.status_code, 201)
        code_exp = c_exp_resp.json()["share_code"]["code"]
        red_exp = client_c.post(
            "/api/v1/cartridges/redeem/",
            data=json.dumps({"code": code_exp}),
            content_type="application/json",
        )
        self.assertEqual(red_exp.status_code, 400)
        self.assertIn("已过期", red_exp.json()["error"])

        # 撤销口令被拒
        c_rev_resp = self.client_a.post(
            f"/api/v1/cartridges/{unlisted_id}/share-codes/",
            data=json.dumps({"label": "待撤销"}),
            content_type="application/json",
        )
        self.assertEqual(c_rev_resp.status_code, 201)
        code_rev_id = c_rev_resp.json()["share_code"]["id"]
        code_rev = c_rev_resp.json()["share_code"]["code"]
        rev_op = self.client_a.post(f"/api/v1/cartridges/share-codes/{code_rev_id}/revoke/")
        self.assertEqual(rev_op.status_code, 200)
        red_rev = client_c.post(
            "/api/v1/cartridges/redeem/",
            data=json.dumps({"code": code_rev}),
            content_type="application/json",
        )
        self.assertEqual(red_rev.status_code, 400)
        self.assertIn("撤销", red_rev.json()["error"])

        # 3) PUBLIC: catalog 检索与 subject_tag 过滤并直接安装（作者自己发布的卡带不出现在广场）
        pub = self._create_and_publish_cartridge(
            self.client_a, bundle, title="公开高等数学冲刺", visibility="PUBLIC", subject_tag="math2"
        )
        pub_id = pub["cartridge"]["id"]
        self.assertEqual(self.client_a.get("/api/v1/cartridges/catalog/").json()["count"], 0)
        cat_match = self.client_b.get("/api/v1/cartridges/catalog/?subject_tag=math2&search=冲刺").json()
        self.assertEqual(cat_match["count"], 1)
        self.assertEqual(cat_match["cartridges"][0]["id"], pub_id)
        self.assertEqual(
            self.client_b.get("/api/v1/cartridges/catalog/?subject_tag=chem803").json()["count"], 0
        )
        inst_pub = self.client_b.post(f"/api/v1/cartridges/{pub_id}/install/")
        self.assertEqual(inst_pub.status_code, 200)
        self.assertTrue(inst_pub.json()["created"])

    # ------------------------------------------------------------------
    # 场景 7：多卡热插拔、作者去重与 scope 聚焦
    # ------------------------------------------------------------------
    def test_07_hot_plug_author_dedup_and_scope(self):
        bundle = self._seed_author_bundle(marker="PLUG_MAGIC")
        created = self._create_and_publish_cartridge(self.client_a, bundle, visibility="PUBLIC")
        cart_id = created["cartridge"]["id"]

        # 作者自插后，个人题目/笔记/导图均不重复出现
        self.assertEqual(self.client_a.post(f"/api/v1/cartridges/{cart_id}/install/").status_code, 200)
        self.assertEqual(self.client_a.get("/api/v1/questions/").json()["total"], 1)
        self.assertEqual(len(self.client_a.get("/api/v1/sparks/").json()["results"]), 1)
        a_mm = self.client_a.get("/api/v1/mindmap/list/").json()
        self.assertEqual(len(a_mm["user_maps"]), 1)
        self.assertEqual(len(a_mm["cartridge_maps"]), 0)

        # B 插卡后五大视图 + Spotlight 搜索均命中且带前缀标识
        b_inst = self.client_b.post(f"/api/v1/cartridges/{cart_id}/install/")
        self.assertEqual(b_inst.status_code, 200)
        slot_id = b_inst.json()["slot"]["slot_id"]

        b_q = self.client_b.get("/api/v1/questions/").json()
        self.assertEqual(b_q["total"], 1)
        self.assertTrue(str(b_q["results"][0]["id"]).startswith("crq-"))

        b_tree = self.client_b.get("/api/v1/knowledge-tree/").json()["tree"]
        self.assertEqual(len(b_tree), 1)
        kp_id_str = b_tree[0]["chapters"][0]["sub_chapters"][0]["knowledge_points"][0]["id"]
        self.assertTrue(str(kp_id_str).startswith("crk-"))

        b_meta = self.client_b.get("/api/v1/meta/").json()
        self.assertTrue(any(str(s["id"]).startswith("crg-") for s in b_meta["subjects"]))

        b_sparks = self.client_b.get("/api/v1/sparks/").json()["results"]
        self.assertEqual(len(b_sparks), 1)
        self.assertTrue(str(b_sparks[0]["id"]).startswith("crn-"))

        b_mm = self.client_b.get("/api/v1/mindmap/list/").json()
        self.assertEqual(len(b_mm["cartridge_maps"]), 1)
        self.assertTrue(str(b_mm["cartridge_maps"][0]["id"]).startswith("crm-"))

        b_search = self.client_b.get("/api/v1/search/global/?q=PLUG_MAGIC").json()
        self.assertTrue(str(b_search["questions"][0]["id"]).startswith("crq-"))
        self.assertTrue(str(b_search["knowledge_points"][0]["id"]).startswith("crk-"))
        self.assertTrue(str(b_search["sparks"][0]["id"]).startswith("crn-"))

        # scope=personal 时全部卡带内容隐身
        self.assertEqual(self.client_b.get("/api/v1/questions/?scope=personal").json()["total"], 0)
        self.assertEqual(self.client_b.get("/api/v1/knowledge-tree/?scope=personal").json()["tree"], [])
        self.assertEqual(self.client_b.get("/api/v1/meta/?scope=personal").json()["subjects"], [])
        self.assertEqual(self.client_b.get("/api/v1/sparks/?scope=personal").json()["results"], [])
        self.assertEqual(
            self.client_b.get("/api/v1/mindmap/list/?scope=personal").json()["cartridge_maps"], []
        )

        # 拔卡 (is_mounted=False) 后，默认 all 视图和搜索也立刻隐身
        tog = self.client_b.post(
            f"/api/v1/cartridges/slots/{slot_id}/toggle/",
            data=json.dumps({"is_mounted": False}),
            content_type="application/json",
        )
        self.assertEqual(tog.status_code, 200)
        self.assertFalse(tog.json()["slot"]["is_mounted"])

        self.assertEqual(self.client_b.get("/api/v1/questions/").json()["total"], 0)
        self.assertEqual(self.client_b.get("/api/v1/knowledge-tree/").json()["tree"], [])
        self.assertEqual(self.client_b.get("/api/v1/meta/").json()["subjects"], [])
        self.assertEqual(self.client_b.get("/api/v1/sparks/").json()["results"], [])
        self.assertEqual(self.client_b.get("/api/v1/mindmap/list/").json()["cartridge_maps"], [])
        b_search_after = self.client_b.get("/api/v1/search/global/?q=PLUG_MAGIC").json()
        self.assertEqual(b_search_after["questions"], [])
        self.assertEqual(b_search_after["knowledge_points"], [])
        self.assertEqual(b_search_after["sparks"], [])

    # ------------------------------------------------------------------
    # 场景 8：版本升级提醒与一键升版
    # ------------------------------------------------------------------
    def test_08_version_upgrade_notification_and_upgrade(self):
        bundle = self._seed_author_bundle(marker="UPGRADE_V1")
        created = self._create_and_publish_cartridge(self.client_a, bundle, version="1.0.0")
        cart_id = created["cartridge"]["id"]

        b_inst = self.client_b.post(f"/api/v1/cartridges/{cart_id}/install/")
        slot_id = b_inst.json()["slot"]["slot_id"]
        self.assertEqual(self.client_b.get("/api/v1/questions/").json()["total"], 1)

        # A 新增题目并发布 v1.1.0
        ExamQuestion.objects.create(
            owner=self.user_a,
            created_by=self.user_a,
            subject=bundle["subject"],
            paper=bundle["paper"],
            year=2025,
            question_type="SINGLE",
            question_number="2",
            content="第二道新增题 NEW_Q_V11",
            answer="B",
        )
        pub = self.client_a.post(
            f"/api/v1/cartridges/{cart_id}/publish/",
            data=json.dumps({"version": "1.1.0", "changelog": "新增第2题"}),
            content_type="application/json",
        )
        self.assertEqual(pub.status_code, 200)

        # B 在 my-slots/ 看到升级提示，升版前仍只有 1 题
        slots_resp = self.client_b.get("/api/v1/cartridges/my-slots/").json()
        self.assertEqual(slots_resp["update_count"], 1)
        slot_info = slots_resp["slots"][0]
        self.assertTrue(slot_info["has_update"])
        self.assertEqual(slot_info["installed_version"], "1.0.0")
        self.assertEqual(slot_info["latest_version"], "1.1.0")
        self.assertEqual(self.client_b.get("/api/v1/questions/").json()["total"], 1)

        # 一键升版
        upg = self.client_b.post(f"/api/v1/cartridges/slots/{slot_id}/upgrade/")
        self.assertEqual(upg.status_code, 200)
        self.assertEqual(upg.json()["slot"]["installed_version"], "1.1.0")
        self.assertFalse(upg.json()["slot"]["has_update"])
        self.assertEqual(self.client_b.get("/api/v1/questions/").json()["total"], 2)

    # ------------------------------------------------------------------
    # 场景 9：Copy-on-Write 按需复刻与 allow_fork=False 拦截
    # ------------------------------------------------------------------
    def test_09_copy_on_write_fork_and_disallow(self):
        bundle = self._seed_author_bundle(marker="FORK_OK")
        created = self._create_and_publish_cartridge(
            self.client_a, bundle, title="可复刻卡带", allow_fork=True
        )
        rel_id = created["published_release"]["id"]
        cart_id = created["cartridge"]["id"]
        self.assertEqual(self.client_b.post(f"/api/v1/cartridges/{cart_id}/install/").status_code, 200)

        rel_note = CartridgeReleaseNote.objects.get(release_id=rel_id)
        rel_mm = CartridgeReleaseMindMap.objects.get(release_id=rel_id)
        rel_paper = CartridgeReleasePaper.objects.get(release_id=rel_id)

        # 复刻笔记
        fn = self.client_b.post(
            "/api/v1/cartridges/fork/",
            data=json.dumps({"item_type": "note", "item_id": rel_note.id}),
            content_type="application/json",
        )
        self.assertEqual(fn.status_code, 200)
        b_note = SubjectSpark.objects.get(id=fn.json()["new_id"], user=self.user_b)
        b_note.title = "B独立编辑后的笔记"
        b_note.save()
        self.assertEqual(SubjectSpark.objects.get(id=bundle["note"].id).title, bundle["note"].title)

        # 复刻导图
        fm = self.client_b.post(
            "/api/v1/cartridges/fork/",
            data=json.dumps({"item_type": "mindmap", "item_id": rel_mm.id}),
            content_type="application/json",
        )
        self.assertEqual(fm.status_code, 200)
        b_mm = MindMap.objects.get(id=fm.json()["new_id"], user=self.user_b)
        b_mm.title = "B独立编辑后的导图"
        b_mm.save()

        # 复刻试卷（同时验证重复建章保护：笔记与试卷复用同一章节点）
        chapters_before = Chapter.objects.filter(subject__owner=self.user_b).count()
        fp = self.client_b.post(
            "/api/v1/cartridges/fork/",
            data=json.dumps({"item_type": "paper", "item_id": rel_paper.id}),
            content_type="application/json",
        )
        self.assertEqual(fp.status_code, 200)
        self.assertEqual(fp.json()["question_count"], 1)
        b_paper = ExamPaper.objects.get(id=fp.json()["new_id"], owner=self.user_b)
        self.assertEqual(b_paper.questions.filter(owner=self.user_b).count(), 1)
        self.assertEqual(Chapter.objects.filter(subject__owner=self.user_b).count(), chapters_before)

        # allow_fork=False 拦截 -> 403
        no_fork = self._create_and_publish_cartridge(
            self.client_a, bundle, title="禁复刻卡带", allow_fork=False
        )
        nf_rel_id = no_fork["published_release"]["id"]
        nf_cart_id = no_fork["cartridge"]["id"]
        self.assertEqual(self.client_b.post(f"/api/v1/cartridges/{nf_cart_id}/install/").status_code, 200)
        nf_note = CartridgeReleaseNote.objects.get(release_id=nf_rel_id)
        blocked = self.client_b.post(
            "/api/v1/cartridges/fork/",
            data=json.dumps({"item_type": "note", "item_id": nf_note.id}),
            content_type="application/json",
        )
        self.assertEqual(blocked.status_code, 403)

    # ------------------------------------------------------------------
    # 场景 10：拔卡后错题永久快照保底
    # ------------------------------------------------------------------
    def test_10_mistake_snapshot_persistence_after_uninstall(self):
        bundle = self._seed_author_bundle(marker="SNAP_FOREVER")
        created = self._create_and_publish_cartridge(
            self.client_a, bundle, title="永久快照测试卡", version="1.0.0"
        )
        cart_id = created["cartridge"]["id"]
        rel_id = created["published_release"]["id"]

        b_inst = self.client_b.post(f"/api/v1/cartridges/{cart_id}/install/")
        slot_id = b_inst.json()["slot"]["slot_id"]
        crq = CartridgeReleaseQuestion.objects.get(release_id=rel_id)

        # B 一键将卡带题收入错题本
        m_resp = self.client_b.post(
            "/api/v1/mistakes/from-question/",
            data=json.dumps({
                "ref_id": f"crq-{crq.id}",
                "error_reason_type": "METHOD",
                "my_mistake_detail": "卡带题做错了",
            }),
            content_type="application/json",
        )
        self.assertEqual(m_resp.status_code, 201, m_resp.content.decode("utf-8"))
        mistake_id = m_resp.json()["mistake"]["id"]

        # B 拔卡并彻底卸载卡带
        self.assertEqual(
            self.client_b.post(
                f"/api/v1/cartridges/slots/{slot_id}/toggle/",
                data=json.dumps({"is_mounted": False}),
                content_type="application/json",
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client_b.delete(f"/api/v1/cartridges/slots/{slot_id}/delete/").status_code,
            200,
        )
        self.assertEqual(self.client_b.get("/api/v1/questions/").json()["total"], 0)

        # 错题列表和详情仍 100% 完整可读
        m_list = self.client_b.get("/api/v1/mistakes/").json()["results"]
        self.assertEqual(len(m_list), 1)
        m_detail = self.client_b.get(f"/api/v1/mistakes/{mistake_id}/").json()
        self.assertTrue(m_detail["is_snapshot_backed"])
        self.assertIn("SNAP_FOREVER", m_detail["question"]["content"])
        self.assertEqual(m_detail["question"]["answer"], "A")
        self.assertTrue(m_detail["question"]["raw_image"])
        self.assertEqual(m_detail["from_cartridge"]["cartridge_title"], "永久快照测试卡")
        self.assertEqual(m_detail["from_cartridge"]["version"], "1.0.0")

    # ------------------------------------------------------------------
    # 场景 11：普通用户 Web 私有 CRUD 闭环
    # ------------------------------------------------------------------
    def test_11_user_web_private_crud_lifecycle(self):
        # 建科
        s_resp = self.client_b.post(
            "/api/v1/subjects/",
            data=json.dumps({"name": "化工原理", "code": "chem803", "order": 1}),
            content_type="application/json",
        )
        self.assertEqual(s_resp.status_code, 201)
        sid = s_resp.json()["subject"]["id"]

        # 建章
        c_resp = self.client_b.post(
            "/api/v1/chapters/",
            data=json.dumps({"subject_id": sid, "name": "流体力学", "order": 1}),
            content_type="application/json",
        )
        self.assertEqual(c_resp.status_code, 201)
        cid = c_resp.json()["chapter"]["id"]

        # 建试卷类别
        cat_resp = self.client_b.post(
            "/api/v1/paper-categories/",
            data=json.dumps({"subject_id": sid, "name": "模拟冲刺卷"}),
            content_type="application/json",
        )
        self.assertEqual(cat_resp.status_code, 201)
        cat_id = cat_resp.json()["category"]["id"]

        # 建卷
        p_resp = self.client_b.post(
            "/api/v1/papers/",
            data=json.dumps({"category_id": cat_id, "sequence": "第一套"}),
            content_type="application/json",
        )
        self.assertEqual(p_resp.status_code, 201)
        pid = p_resp.json()["paper"]["id"]

        # 录题 - LaTeX 未闭合应被拦截 (400)
        bad_q = self.client_b.post(
            "/api/v1/questions/manage/",
            data=json.dumps({
                "subject_id": sid,
                "chapter_id": cid,
                "paper_id": pid,
                "question_type": "CALCULATION",
                "content": "求压力降 $\\Delta P = f(u)",
            }),
            content_type="application/json",
        )
        self.assertEqual(bad_q.status_code, 400)

        # 录题 - 正常创建 (201)
        good_q = self.client_b.post(
            "/api/v1/questions/manage/",
            data=json.dumps({
                "subject_id": sid,
                "chapter_id": cid,
                "paper_id": pid,
                "year": 2026,
                "question_type": "CALCULATION",
                "question_number": "1",
                "content": "求压力降 $\\Delta P = f(u)$",
                "answer": "见解析",
            }),
            content_type="application/json",
        )
        self.assertEqual(good_q.status_code, 201)
        self.assertEqual(self.client_b.get("/api/v1/questions/").json()["total"], 1)

        # 收纳隐藏试卷类别后，工作台题目列表默认不展示该类别题目
        hide_resp = self.client_b.patch(
            f"/api/v1/paper-categories/{cat_id}/",
            data=json.dumps({"is_hidden_in_workspace": True}),
            content_type="application/json",
        )
        self.assertEqual(hide_resp.status_code, 200)
        self.assertTrue(hide_resp.json()["category"]["is_hidden_in_workspace"])
        self.assertEqual(self.client_b.get("/api/v1/questions/").json()["total"], 0)

    # ------------------------------------------------------------------
    # 场景 12：MCP 卡带三工具闭环与 owner 隔离
    # ------------------------------------------------------------------
    def test_12_mcp_cartridge_three_tools_and_isolation(self):
        bundle = self._seed_author_bundle(marker="MCP_CART")
        ok_a, _, tok_a, _ = auth_manager.authenticate_credentials("author_a", "pw_author_a_123")
        ok_b, _, tok_b, _ = auth_manager.authenticate_credentials("learner_b", "pw_learner_b_123")
        self.assertTrue(ok_a and ok_b)

        server = create_mcp_server()
        tools = {t.name: t for t in asyncio.run(server.list_tools())}
        self.assertIn("django_cartridge_list", tools)
        self.assertIn("django_cartridge_manage", tools)
        self.assertIn("django_cartridge_slot", tools)

        self.assertTrue(tools["django_cartridge_list"].annotations.read_only_hint)
        self.assertTrue(tools["django_cartridge_manage"].annotations.destructive_hint)
        self.assertFalse(tools["django_cartridge_slot"].annotations.open_world_hint)

        def call(name, args):
            res = asyncio.run(server.call_tool(name, args))
            return res, json.loads(res.content[0].text)

        # B 尝试打包 A 的资产 -> 必须失败
        res_bad, data_bad = call("django_cartridge_manage", {
            "action": "create",
            "title": "越权盗包",
            "recipe_items": [{"item_type": "PAPER", "object_id": bundle["paper"].id}],
            "token": tok_b,
        })
        self.assertFalse(data_bad["success"])

        # A 创建 UNLISTED 卡带并发布 v1.0.0、生成口令
        _, created = call("django_cartridge_manage", {
            "action": "create",
            "title": "MCP口令卡带",
            "subject_tag": "math2",
            "subject_name": "考研数学2",
            "visibility": "UNLISTED",
            "allow_fork": True,
            "recipe_items": [
                {"item_type": "PAPER", "object_id": bundle["paper"].id},
                {"item_type": "NOTE", "object_id": bundle["note"].id},
            ],
            "token": tok_a,
        })
        self.assertTrue(created["success"])
        cart_id = created["id"]

        _, pub = call("django_cartridge_manage", {
            "action": "publish",
            "cartridge_id": cart_id,
            "version": "1.0.0",
            "token": tok_a,
        })
        self.assertTrue(pub["success"])
        rel_id = pub["release_id"]

        # B 越权管理 A 的卡带 -> 拦截
        res_perm, data_perm = call("django_cartridge_manage", {
            "action": "archive",
            "cartridge_id": cart_id,
            "token": tok_b,
        })
        self.assertTrue(res_perm.is_error or not data_perm.get("success"))

        # A 生成口令，B 兑换、插拔、复刻、卸载
        _, code_res = call("django_cartridge_manage", {
            "action": "create_code",
            "cartridge_id": cart_id,
            "code_label": "测试码",
            "max_uses": 2,
            "token": tok_a,
        })
        self.assertTrue(code_res["success"])
        share_code = code_res["code"]

        # B 凭口令兑换
        _, red = call("django_cartridge_slot", {
            "action": "redeem",
            "code": share_code,
            "token": tok_b,
        })
        self.assertTrue(red["success"])
        slot_id = red["slot_id"]

        # B 查看 slots
        _, b_slots = call("django_cartridge_list", {"view": "slots", "token": tok_b})
        self.assertTrue(b_slots["success"])
        self.assertEqual(b_slots["total"], 1)
        self.assertEqual(b_slots["items"][0]["cartridge_id"], cart_id)

        # B 查看 authored 绝不含 A 的卡带
        _, b_auth = call("django_cartridge_list", {"view": "authored", "token": tok_b})
        self.assertEqual(b_auth["total"], 0)

        # B 拔卡 -> 再插卡
        _, ej = call("django_cartridge_slot", {"action": "eject", "slot_id": slot_id, "token": tok_b})
        self.assertTrue(ej["success"])
        self.assertFalse(ej["is_mounted"])
        _, mt = call("django_cartridge_slot", {"action": "mount", "slot_id": slot_id, "token": tok_b})
        self.assertTrue(mt["success"])
        self.assertTrue(mt["is_mounted"])

        # B 复刻笔记
        rel_note = CartridgeReleaseNote.objects.get(release_id=rel_id)
        _, fk = call("django_cartridge_slot", {
            "action": "fork",
            "item_type": "NOTE",
            "item_id": rel_note.id,
            "token": tok_b,
        })
        self.assertTrue(fk["success"])
        self.assertTrue(SubjectSpark.objects.filter(id=fk["new_id"], user=self.user_b).exists())

        # B 卸载
        _, uninst = call("django_cartridge_slot", {"action": "uninstall", "slot_id": slot_id, "token": tok_b})
        self.assertTrue(uninst["success"])
        self.assertEqual(UserCartridgeInstall.objects.filter(user=self.user_b).count(), 0)
