# -*- coding: utf-8 -*-
"""
.spritedeck (spritedeck-cartridge/v1) 离线包二期全链路回归与安全对抗测试套件

覆盖 9 大核心与对抗场景：
1. 完整包 vs 轻享包导出对比、去重统计、流式压缩策略（JSON DEFLATED / 媒体 STORED）与响应头
2. 零信息泄露逐字节脱敏审计（匿名导出 & 自定义署名）
3. 导出权限矩阵（作者 / 已插卡可复刻 / 已插卡禁复刻 / 无权用户 / 超管）
4. 单次直传与 8MB 分片上传流程、异常校验与跨租户隔离
5. 安全对抗用例（篡改 JSON / 篡改媒体 / Zip-Slip / 伪装 PNG / 非法 schema / 非法成员 / 越权强导个人库）
6. 模式 A：同站导入无冲突、MediaBlob 零拷贝去重、幂等重导、同源升级、防盗发与二跳 origin_uid 保留
7. 模式 B：直接导入个人可编辑库、重复导入幂等跳过与导图节点 db_id 重映射
8. 同包「笔记 ↔ 题目」绑定全链路（发版、反查、导出、模式 A、模式 B、fork_release_note）
9. MCP 协同闭环（export_archive 下载票据验证 + upload_store 跨用户越权拦截 + inspect/import_archive）
"""
import asyncio
import hashlib
import io
import json
import secrets
import shutil
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote, unquote

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TransactionTestCase, override_settings
from PIL import Image
from starlette.applications import Starlette
from starlette.routing import Route

from apps.cartridges.models import (
    Cartridge,
    CartridgeRelease,
    CartridgeReleaseNote,
    CartridgeReleaseQuestion,
    CartridgeShareCode,
    MediaBlob,
    UserCartridgeInstall,
)
from apps.cartridges.services.archive_service import (
    ARCHIVE_MIME_TYPE,
    ARCHIVE_SCHEMA_VERSION,
    _compute_archive_checksum,
    _canonical_json_bytes,
)
from apps.cartridges.services.fork_service import fork_release_note, fork_release_paper
from apps.curriculum.models import Chapter, KnowledgePoint, MindMap, Subject
from apps.mistakes.models import MistakeRecord
from apps.questions.models import ExamPaper, ExamPaperCategory, ExamQuestion
from apps.sparks.models import SubjectSpark
from mcp_server import create_mcp_server
from mcp_server.auth import auth_manager
from mcp_server import lecture_export
from mcp_server.lecture_export import serve_lecture_export
from mcp_server.media_upload import upload_store

User = get_user_model()


def _make_png_bytes(color=(37, 99, 235), size=(48, 36)) -> bytes:
    """生成合法且视觉颜色可区分的 PNG 字节流"""
    buf = io.BytesIO()
    img = Image.new("RGB", size, color=color)
    img.save(buf, format="PNG")
    return buf.getvalue()


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_streaming_response_bytes(response) -> bytes:
    """读取 Django FileResponse / StreamingHttpResponse 字节内容并确保关闭文件句柄"""
    try:
        if hasattr(response, "streaming_content"):
            return b"".join(response.streaming_content)
        return response.content
    finally:
        response.close()


def _export_starlette_app() -> Starlette:
    return Starlette(
        routes=[
            Route("/exports/{export_id}/{filename}", endpoint=serve_lecture_export, methods=["GET"]),
        ]
    )


async def _call_asgi_get(app, path: str):
    """按客户端真实请求路径调用 ASGI 下载路由"""
    status = {}
    headers = []
    body = bytearray()
    sent = {"done": False}

    async def receive():
        if not sent["done"]:
            sent["done"] = True
            return {"type": "http.request", "body": b"", "more_body": False}
        await asyncio.Event().wait()
        return {"type": "http.disconnect"}

    async def send(message):
        if message["type"] == "http.response.start":
            status["code"] = message["status"]
            headers.extend(message.get("headers") or [])
        elif message["type"] == "http.response.body":
            body.extend(message.get("body") or b"")

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": unquote(path),
        "raw_path": path.encode("utf-8"),
        "query_string": b"",
        "headers": [],
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 48084),
        "root_path": "",
    }
    await app(scope, receive, send)
    header_map = {k.decode("latin1").lower(): v.decode("latin1") for k, v in headers}
    return status.get("code"), header_map, bytes(body)


def _rewrite_zip(src_bytes: bytes, *, mutate_fn) -> bytes:
    """读取 ZIP 成员字典，交由 mutate_fn 修改后重建字节流"""
    with zipfile.ZipFile(io.BytesIO(src_bytes), "r") as zin:
        entries = [(info.filename, zin.read(info.filename), info.compress_type) for info in zin.infolist()]
    new_entries = mutate_fn(entries)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zout:
        for name, data, ctype in new_entries:
            info = zipfile.ZipInfo(name)
            info.compress_type = ctype
            zout.writestr(info, data, compress_type=ctype)
    return out.getvalue()


def _recompute_manifest_checksum(manifest: dict) -> dict:
    updated = dict(manifest)
    updated["archive_checksum_sha256"] = _compute_archive_checksum(
        schema=updated["schema"],
        cartridge_uid=updated["cartridge_uid"],
        release_uid=updated["release_uid"],
        version=updated["version"],
        export_profile=updated["export_profile"],
        allow_fork=bool(updated["allow_fork"]),
        data_files=updated["data_files"],
        media_files=updated["media_files"],
    )
    return updated


def _parse_mcp_result(result) -> dict:
    """解析 FastMCP/MCPServer call_tool 返回的文本 JSON"""
    text_parts = []
    for block in getattr(result, "content", None) or []:
        t = getattr(block, "text", None)
        if t:
            text_parts.append(t)
    raw = "\n".join(text_parts).strip()
    return json.loads(raw) if raw else {}


class CartridgeArchiveTestSuite(TransactionTestCase):
    """SpriteDeck .spritedeck 离线包全链路回归与安全对抗测试"""

    def setUp(self):
        self._tmp_media = tempfile.mkdtemp(prefix="spritedeck_archive_test_")
        self._media_override = override_settings(MEDIA_ROOT=self._tmp_media)
        self._media_override.enable()

        upload_store.clear()
        lecture_export.store.clear()

        # 隔离 lecture_export 到临时目录，严禁触碰真实 media/lecture_exports/
        self._tmp_export_root = Path(self._tmp_media) / "lecture_exports"
        self._tmp_export_root.mkdir(parents=True, exist_ok=True)

        def _fake_export_root():
            return self._tmp_export_root

        def _fake_allocate_export_dir():
            export_id = secrets.token_urlsafe(24)
            abs_dir = self._tmp_export_root / export_id
            abs_dir.mkdir(parents=True, exist_ok=True)
            rel_dir = f"media/lecture_exports/{export_id}"
            return export_id, rel_dir, abs_dir

        self._export_root_patcher = patch(
            "mcp_server.lecture_export.export_root", side_effect=_fake_export_root
        )
        self._alloc_export_patcher = patch(
            "mcp_server.lecture_export.allocate_export_dir", side_effect=_fake_allocate_export_dir
        )
        self._export_root_patcher.start()
        self._alloc_export_patcher.start()

        self.author = User.objects.create_user(
            username="secret_author_xyz",
            email="secret_xyz@example.com",
            password="pw_author_archive_123",
        )
        self.user_b = User.objects.create_user(
            username="learner_b",
            email="learner_b@example.com",
            password="pw_learner_b_123",
        )
        self.user_c = User.objects.create_user(
            username="learner_c",
            email="learner_c@example.com",
            password="pw_learner_c_123",
        )
        self.user_d = User.objects.create_user(
            username="learner_d",
            email="learner_d@example.com",
            password="pw_learner_d_123",
        )
        self.admin = User.objects.create_superuser(
            username="archive_admin",
            email="archive_admin@example.com",
            password="pw_admin_archive_123",
        )

        self.client_a = Client()
        self.client_a.force_login(self.author)
        self.client_b = Client()
        self.client_b.force_login(self.user_b)
        self.client_c = Client()
        self.client_c.force_login(self.user_c)
        self.client_d = Client()
        self.client_d.force_login(self.user_d)
        self.client_admin = Client()
        self.client_admin.force_login(self.admin)

        self._auth_tokens = []

    def tearDown(self):
        for tok in self._auth_tokens:
            try:
                auth_manager.logout(tok)
            except Exception:
                pass
        self._alloc_export_patcher.stop()
        self._export_root_patcher.stop()
        upload_store.clear()
        lecture_export.store.clear()
        self._media_override.disable()
        shutil.rmtree(self._tmp_media, ignore_errors=True)

    def _issue_mcp_token(self, username: str, password: str) -> str:
        ok, _, tok, _ = auth_manager.authenticate_credentials(username, password)
        self.assertTrue(ok)
        self._auth_tokens.append(tok)
        return tok

    # ------------------------------------------------------------------
    # 测试数据构造器
    # ------------------------------------------------------------------
    def _seed_rich_bundle(
        self,
        *,
        owner=None,
        subject_name="考研数学2",
        subject_code="math2",
        with_distinct_media=True,
        share_raw_with_image=False,
        mistake_marker="MISTAKE_SECRET_999",
    ):
        user = owner or self.author
        subj = Subject.objects.create(owner=user, name=subject_name, code=subject_code, order=1)
        ch_root = Chapter.objects.create(subject=subj, name="第一章 函数与极限", order=1)
        ch_sub = Chapter.objects.create(subject=subj, parent=ch_root, name="第一节 等价无穷小", order=1)
        kp = KnowledgePoint.objects.create(
            chapter=ch_sub,
            name="泰勒展开与等价无穷小",
            importance=5,
            core_formulas=r"$\sin x = x - \frac{x^3}{6} + o(x^3)$",
            summary_notes="常考未定式化简核心",
        )
        cat = ExamPaperCategory.objects.create(owner=user, subject=subj, name="数学二真题")
        paper = ExamPaper.objects.create(owner=user, category=cat, sequence="2025")

        raw_png = _make_png_bytes(color=(220, 38, 38), size=(80, 60))
        stem_png = raw_png if share_raw_with_image else _make_png_bytes(color=(37, 99, 235), size=(64, 48))
        ans_png = _make_png_bytes(color=(16, 185, 129), size=(56, 40))
        note_png = _make_png_bytes(color=(245, 158, 11), size=(44, 32))

        q1 = ExamQuestion.objects.create(
            owner=user,
            created_by=user,
            subject=subj,
            paper=paper,
            year=2025,
            source="2025真题",
            question_type="SINGLE",
            question_number="1",
            page=1,
            score=5,
            difficulty=3,
            content=r"求 $\lim_{x \to 0} \frac{\sin x - x}{x^3}$",
            options={"A": r"$-\frac{1}{6}$", "B": r"$\frac{1}{6}$", "C": "0", "D": "1"},
            answer="A",
            analysis="三阶泰勒展开直接得解",
            raw_image=SimpleUploadedFile("q1_raw.png", raw_png, content_type="image/png") if with_distinct_media else None,
            image=SimpleUploadedFile("q1_stem.png", stem_png, content_type="image/png") if with_distinct_media else None,
            answer_image=SimpleUploadedFile("q1_ans.png", ans_png, content_type="image/png") if with_distinct_media else None,
        )
        q1.knowledge_points.add(kp)

        # 第二题复用 q1 的 stem_png 以验证去重统计
        q2 = ExamQuestion.objects.create(
            owner=user,
            created_by=user,
            subject=subj,
            paper=paper,
            year=2025,
            source="2025真题",
            question_type="BLANK",
            question_number="2",
            page=1,
            score=5,
            difficulty=2,
            content=r"填空题：计算 $\lim_{x \to 0} \frac{e^x - 1}{x}$",
            answer="1",
            analysis="等价无穷小替换",
            image=SimpleUploadedFile("q2_stem.png", stem_png, content_type="image/png") if with_distinct_media else None,
        )
        q2.knowledge_points.add(kp)

        mistake = MistakeRecord.objects.create(
            user=user,
            subject=subj,
            question=q1,
            source_category="私人错题本",
            my_mistake_detail=mistake_marker,
            is_resolved=False,
        )
        mistake.knowledge_points.add(kp)

        note = SubjectSpark.objects.create(
            user=user,
            subject=subj,
            chapter=ch_sub,
            title="泰勒展开三阶记忆法",
            note_type="ARTICLE",
            spark_type="TRICK",
            content="遇到减法优先展开到首个非零项",
            image=SimpleUploadedFile("note_img.png", note_png, content_type="image/png") if with_distinct_media else None,
        )
        note.knowledge_points.add(kp)
        note.related_mistakes.add(mistake)
        note.related_questions.add(q1)

        mm = MindMap.objects.create(
            user=user,
            subject=subj,
            title="极限与导数全景图",
            description="脱敏与重映射测试导图",
            structure_data={
                "data": {
                    "text": "极限总览",
                    "node_type": "root",
                    "db_id": subj.id,
                    "mistake_ids": [mistake.id],
                    "mistake_count": 2,
                    "unresolved_count": 2,
                    "tag": ["🔴 2 待攻克", "高频"],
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
                            "tag": ["🔴 2 待攻克", "核心考点"],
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
            "question": q1,
            "question2": q2,
            "mistake": mistake,
            "note": note,
            "mindmap": mm,
            "media_bytes": {
                "raw": raw_png,
                "stem": stem_png,
                "ans": ans_png,
                "note": note_png,
            },
        }

    def _create_cartridge(
        self,
        client,
        bundle,
        *,
        title="数学二精讲卡带",
        visibility="PUBLIC",
        allow_fork=True,
        version="1.0.0",
        subject_tag="math2",
        subject_name="考研数学2",
        publish_immediately=True,
    ) -> dict:
        payload = {
            "title": title,
            "summary": "离线包二期测试卡带",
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

    def _download_archive(self, client, cartridge_id: int, **query):
        resp = client.get(f"/api/v1/cartridges/{cartridge_id}/export/", data=query)
        raw = _read_streaming_response_bytes(resp) if resp.status_code == 200 else resp.content
        return resp, raw

    def _inspect_upload(self, client, archive_bytes: bytes, filename="test.spritedeck"):
        f = SimpleUploadedFile(filename, archive_bytes, content_type=ARCHIVE_MIME_TYPE)
        return client.post("/api/v1/cartridges/import/inspect/", {"file": f})

    def _commit_import(self, client, staging_token: str, *, mode="mount_cartridge", auto_mount=True):
        return client.post(
            "/api/v1/cartridges/import/commit/",
            data=json.dumps({"staging_token": staging_token, "mode": mode, "auto_mount": auto_mount}),
            content_type="application/json",
        )

    # ------------------------------------------------------------------
    # 场景 1：完整包 vs 轻享包导出对比、去重统计、压缩策略与响应头
    # ------------------------------------------------------------------
    def test_01_export_estimate_and_full_vs_light_zip_policy(self):
        bundle = self._seed_rich_bundle(with_distinct_media=True, share_raw_with_image=False)
        created = self._create_cartridge(self.client_a, bundle, title="高等数学强化包")
        cart_id = created["cartridge"]["id"]

        est_resp = self.client_a.get(f"/api/v1/cartridges/{cart_id}/export-estimate/")
        self.assertEqual(est_resp.status_code, 200, est_resp.content.decode("utf-8"))
        est_body = est_resp.json()
        self.assertIn("releases", est_body)
        est = est_body["estimate"]

        raw_sha = _sha256(bundle["media_bytes"]["raw"])
        stem_sha = _sha256(bundle["media_bytes"]["stem"])
        ans_sha = _sha256(bundle["media_bytes"]["ans"])
        note_sha = _sha256(bundle["media_bytes"]["note"])

        # q1 与 q2 共享 stem_png -> 全包 4 个去重媒体，轻享包 3 个去重媒体，raw_images 1 个
        self.assertEqual(est["full"]["media_count"], 4)
        self.assertEqual(est["light"]["media_count"], 3)
        self.assertEqual(est["raw_images"]["count"], 1)
        expected_full_bytes = sum(len(b) for b in bundle["media_bytes"].values())
        expected_light_bytes = expected_full_bytes - len(bundle["media_bytes"]["raw"])
        self.assertEqual(est["full"]["media_bytes"], expected_full_bytes)
        self.assertEqual(est["light"]["media_bytes"], expected_light_bytes)
        self.assertEqual(est["raw_images"]["bytes"], len(bundle["media_bytes"]["raw"]))

        # 导出 full 包并校验响应头与压缩方法
        full_resp, full_bytes = self._download_archive(self.client_a, cart_id, profile="full")
        self.assertEqual(full_resp.status_code, 200)
        self.assertEqual(full_resp["Content-Type"], ARCHIVE_MIME_TYPE)
        self.assertEqual(full_resp["X-Archive-Profile"], "full")
        self.assertRegex(full_resp["X-Archive-Checksum"], r"^[0-9a-f]{64}$")
        cd = full_resp["Content-Disposition"]
        self.assertIn("attachment;", cd)
        self.assertIn("filename*=UTF-8''", cd)
        self.assertIn(quote("高等数学强化包", safe=""), cd)

        with zipfile.ZipFile(io.BytesIO(full_bytes), "r") as zf:
            names = zf.namelist()
            media_entries = [n for n in names if n.startswith("media/")]
            self.assertEqual(len(media_entries), 4)
            for info in zf.infolist():
                if info.filename == "manifest.json" or info.filename.startswith("data/"):
                    self.assertEqual(info.compress_type, zipfile.ZIP_DEFLATED, info.filename)
                elif info.filename.startswith("media/"):
                    self.assertEqual(info.compress_type, zipfile.ZIP_STORED, info.filename)
            self.assertTrue(any(raw_sha in n for n in media_entries))
            full_qs = json.loads(zf.read("data/questions.json").decode("utf-8"))
            q1_full = next(q for q in full_qs if q["question_number"] == "1")
            self.assertEqual(q1_full["raw_image_sha256"], raw_sha)
            self.assertEqual(q1_full["image_sha256"], stem_sha)
            self.assertEqual(q1_full["answer_image_sha256"], ans_sha)

        # 导出 light 包：跳过仅被 raw_image 引用的图片，保留 image / answer_image / 笔记图
        light_resp, light_bytes = self._download_archive(self.client_a, cart_id, profile="light")
        self.assertEqual(light_resp.status_code, 200)
        self.assertEqual(light_resp["X-Archive-Profile"], "light")
        with zipfile.ZipFile(io.BytesIO(light_bytes), "r") as zf:
            media_entries = [n for n in zf.namelist() if n.startswith("media/")]
            self.assertEqual(len(media_entries), 3)
            self.assertFalse(any(raw_sha in n for n in media_entries))
            self.assertTrue(any(stem_sha in n for n in media_entries))
            self.assertTrue(any(ans_sha in n for n in media_entries))
            self.assertTrue(any(note_sha in n for n in media_entries))
            light_qs = json.loads(zf.read("data/questions.json").decode("utf-8"))
            q1_light = next(q for q in light_qs if q["question_number"] == "1")
            self.assertIsNone(q1_light["raw_image_sha256"])
            self.assertEqual(q1_light["image_sha256"], stem_sha)
            self.assertEqual(q1_light["answer_image_sha256"], ans_sha)
            light_notes = json.loads(zf.read("data/notes.json").decode("utf-8"))
            self.assertEqual(light_notes[0]["image_sha256"], note_sha)

        # 共享场景：若 raw_image 与 image 同图，light 包仍必须保留该媒体文件
        shared_bundle = self._seed_rich_bundle(
            subject_name="共享图测试科",
            subject_code="shared_img",
            with_distinct_media=True,
            share_raw_with_image=True,
        )
        shared_cart = self._create_cartridge(
            self.client_a, shared_bundle, title="共享图卡带", subject_name="共享图测试科"
        )["cartridge"]
        shared_raw_sha = _sha256(shared_bundle["media_bytes"]["raw"])
        sh_resp, sh_bytes = self._download_archive(self.client_a, shared_cart["id"], profile="light")
        self.assertEqual(sh_resp.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(sh_bytes), "r") as zf:
            media_entries = [n for n in zf.namelist() if n.startswith("media/")]
            self.assertTrue(any(shared_raw_sha in n for n in media_entries))
            qs = json.loads(zf.read("data/questions.json").decode("utf-8"))
            q1 = next(q for q in qs if q["question_number"] == "1")
            self.assertIsNone(q1["raw_image_sha256"])
            self.assertEqual(q1["image_sha256"], shared_raw_sha)

    # ------------------------------------------------------------------
    # 场景 2：零信息泄露逐字节脱敏审计
    # ------------------------------------------------------------------
    def test_02_zero_info_leakage_byte_level_audit(self):
        bundle = self._seed_rich_bundle(mistake_marker="MISTAKE_SECRET_999")
        created = self._create_cartridge(self.client_a, bundle, title="隐私脱敏审计卡带")
        cart_id = created["cartridge"]["id"]

        code_resp = self.client_a.post(
            f"/api/v1/cartridges/{cart_id}/share-codes/",
            data=json.dumps({"label": "内部测试口令", "max_uses": 3}),
            content_type="application/json",
        )
        self.assertEqual(code_resp.status_code, 201)
        secret_code = code_resp.json()["share_code"]["code"]

        forbidden_tokens = [
            "secret_author_xyz",
            "secret_xyz@example.com",
            "MISTAKE_SECRET_999",
            "mistake_ids",
            "mistake_count",
            "unresolved_count",
            "🔴 2 待攻克",
            secret_code,
            '"db_id"',
        ]

        # 匿名导出：manifest.author == "" 且所有文本/JSON 零敏感信息
        anon_resp, anon_bytes = self._download_archive(self.client_a, cart_id, profile="full")
        self.assertEqual(anon_resp.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(anon_bytes), "r") as zf:
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            self.assertEqual(manifest["author"], "")
            for info in zf.infolist():
                if info.filename.endswith(".json"):
                    text = zf.read(info.filename).decode("utf-8")
                    for tok in forbidden_tokens:
                        self.assertNotIn(tok, text, f"敏感串 {tok!r} 泄露于 {info.filename}")

        # 自定义署名导出：manifest.author 为指定署名，仍不包含真实账号与敏感数据
        labeled_resp, labeled_bytes = self._download_archive(
            self.client_a, cart_id, profile="full", author_label="示例教研署名"
        )
        self.assertEqual(labeled_resp.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(labeled_bytes), "r") as zf:
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            self.assertEqual(manifest["author"], "示例教研署名")
            for info in zf.infolist():
                if info.filename.endswith(".json"):
                    text = zf.read(info.filename).decode("utf-8")
                    for tok in forbidden_tokens:
                        self.assertNotIn(tok, text, f"敏感串 {tok!r} 泄露于 {info.filename}")

    # ------------------------------------------------------------------
    # 场景 3：导出权限矩阵
    # ------------------------------------------------------------------
    def test_03_export_permission_matrix(self):
        bundle = self._seed_rich_bundle()

        # 作者私有 + 禁复刻卡带
        c_priv_nofork = self._create_cartridge(
            self.client_a, bundle, title="私有禁复刻", visibility="PRIVATE", allow_fork=False
        )["cartridge"]
        # 公开 + 禁复刻卡带
        c_pub_nofork = self._create_cartridge(
            self.client_a, bundle, title="公开禁复刻", visibility="PUBLIC", allow_fork=False
        )["cartridge"]
        # 公开 + 可复刻卡带
        c_pub_fork = self._create_cartridge(
            self.client_a, bundle, title="公开可复刻", visibility="PUBLIC", allow_fork=True
        )["cartridge"]
        # UNLISTED + 可复刻卡带
        c_unlisted = self._create_cartridge(
            self.client_a, bundle, title="口令可见卡带", visibility="UNLISTED", allow_fork=True
        )["cartridge"]
        # 未发版草稿
        c_draft = self._create_cartridge(
            self.client_a, bundle, title="未发版草稿", visibility="PRIVATE", publish_immediately=False
        )["cartridge"]

        # 1. 作者导出自己禁复刻卡带 -> 200
        resp, _ = self._download_archive(self.client_a, c_priv_nofork["id"])
        self.assertEqual(resp.status_code, 200)

        # 未发版草稿导出 -> 400
        resp, _ = self._download_archive(self.client_a, c_draft["id"])
        self.assertEqual(resp.status_code, 400)

        # 2. 用户 B 安装公开卡带后：allow_fork=True -> 200，allow_fork=False -> 403
        self.assertEqual(self.client_b.post(f"/api/v1/cartridges/{c_pub_fork['id']}/install/").status_code, 200)
        self.assertEqual(self.client_b.post(f"/api/v1/cartridges/{c_pub_nofork['id']}/install/").status_code, 200)

        resp, _ = self._download_archive(self.client_b, c_pub_fork["id"])
        self.assertEqual(resp.status_code, 200)
        resp, _ = self._download_archive(self.client_b, c_pub_nofork["id"])
        self.assertEqual(resp.status_code, 403)

        # 3. 无权用户导出 PRIVATE / UNLISTED -> 403 或 404
        resp_priv, _ = self._download_archive(self.client_b, c_priv_nofork["id"])
        self.assertIn(resp_priv.status_code, (403, 404))
        resp_unlisted, _ = self._download_archive(self.client_b, c_unlisted["id"])
        self.assertIn(resp_unlisted.status_code, (403, 404))

        # 3b. 凭有效分享口令预览未安装的 UNLISTED (allow_fork=True) 卡带 -> can_export=False；安装后变为 True
        code_resp = self.client_a.post(
            f"/api/v1/cartridges/{c_unlisted['id']}/share-codes/",
            data=json.dumps({"label": "预览回归口令", "max_uses": 5}),
            content_type="application/json",
        )
        self.assertEqual(code_resp.status_code, 201)
        unlisted_code = code_resp.json()["share_code"]["code"]

        preview_resp = self.client_b.get(f"/api/v1/cartridges/{c_unlisted['id']}/?code={unlisted_code}")
        self.assertEqual(preview_resp.status_code, 200)
        self.assertFalse(preview_resp.json()["cartridge"]["can_export"])

        redeem_resp = self.client_b.post(
            "/api/v1/cartridges/redeem/",
            data=json.dumps({"code": unlisted_code}),
            content_type="application/json",
        )
        self.assertEqual(redeem_resp.status_code, 200)
        installed_detail = self.client_b.get(f"/api/v1/cartridges/{c_unlisted['id']}/")
        self.assertEqual(installed_detail.status_code, 200)
        self.assertTrue(installed_detail.json()["cartridge"]["can_export"])

        # 4. 超管导出任意已发版卡带（包括 PRIVATE + allow_fork=False）-> 200
        for cid in (c_priv_nofork["id"], c_pub_nofork["id"], c_pub_fork["id"], c_unlisted["id"]):
            r_adm, _ = self._download_archive(self.client_admin, cid)
            self.assertEqual(r_adm.status_code, 200, f"超管导出卡带 {cid} 失败")

    # ------------------------------------------------------------------
    # 场景 4：单次直传与分片上传流程 + 租户隔离
    # ------------------------------------------------------------------
    def test_04_single_and_chunked_upload_with_tenant_isolation(self):
        bundle = self._seed_rich_bundle()
        cart_id = self._create_cartridge(self.client_a, bundle, title="分片测试卡带")["cartridge"]["id"]
        resp, archive_bytes = self._download_archive(self.client_a, cart_id)
        self.assertEqual(resp.status_code, 200)
        archive_sha = _sha256(archive_bytes)

        # 单次直传 preview（含 inspection 顶层扁平字段与 manifest 一致性校验）
        ins_resp = self._inspect_upload(self.client_b, archive_bytes, filename="single.spritedeck")
        self.assertEqual(ins_resp.status_code, 200, ins_resp.content.decode("utf-8"))
        single_token = ins_resp.json()["staging_token"]
        single_ins = ins_resp.json()["inspection"]
        self.assertTrue(single_ins["valid"])
        flat_keys = (
            "title",
            "version",
            "export_profile",
            "author",
            "archive_checksum_sha256",
            "subject_name",
            "allow_fork",
        )
        for key in flat_keys:
            self.assertIn(key, single_ins, f"import/inspect 缺少顶层字段 {key}")
            self.assertEqual(single_ins[key], single_ins["manifest"][key])
        del_resp = self.client_b.delete(f"/api/v1/cartridges/import/upload/{single_token}/")
        self.assertEqual(del_resp.status_code, 200)
        self.assertTrue(del_resp.json()["deleted"])

        # 切成 3 片乱序上传（index 2, 0, 1）
        total = len(archive_bytes)
        p1 = total // 3
        p2 = (total * 2) // 3
        parts = [archive_bytes[:p1], archive_bytes[p1:p2], archive_bytes[p2:]]

        init_resp = self.client_a.post(
            "/api/v1/cartridges/import/upload/init/",
            data=json.dumps({
                "filename": "chunked.spritedeck",
                "total_size": total,
                "total_chunks": 3,
                "sha256": archive_sha,
            }),
            content_type="application/json",
        )
        self.assertEqual(init_resp.status_code, 201, init_resp.content.decode("utf-8"))
        token_a = init_resp.json()["staging_token"]

        # 越界 chunk_index -> 400
        oob_resp = self.client_a.post(
            f"/api/v1/cartridges/import/upload/{token_a}/chunk/",
            {"chunk_index": "3", "chunk": SimpleUploadedFile("bad.part", parts[0])},
        )
        self.assertEqual(oob_resp.status_code, 400)
        neg_resp = self.client_a.post(
            f"/api/v1/cartridges/import/upload/{token_a}/chunk/",
            {"chunk_index": "-1", "chunk": SimpleUploadedFile("bad.part", parts[0])},
        )
        self.assertEqual(neg_resp.status_code, 400)

        # 上传前 2 片（故意缺失第 1 片）-> complete 报错 400
        for idx in (2, 0):
            r = self.client_a.post(
                f"/api/v1/cartridges/import/upload/{token_a}/chunk/",
                {"chunk_index": str(idx), "chunk": SimpleUploadedFile(f"p{idx}.part", parts[idx])},
            )
            self.assertEqual(r.status_code, 200, r.content.decode("utf-8"))
        missing_resp = self.client_a.post(f"/api/v1/cartridges/import/upload/{token_a}/complete/")
        self.assertEqual(missing_resp.status_code, 400)

        # 用户 B 偷用用户 A 的 staging_token 调 chunk / complete / commit / DELETE -> 全部 403
        self.assertEqual(
            self.client_b.post(
                f"/api/v1/cartridges/import/upload/{token_a}/chunk/",
                {"chunk_index": "1", "chunk": SimpleUploadedFile("p1.part", parts[1])},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client_b.post(f"/api/v1/cartridges/import/upload/{token_a}/complete/").status_code,
            403,
        )
        self.assertEqual(
            self._commit_import(self.client_b, token_a, mode="mount_cartridge").status_code,
            403,
        )
        self.assertEqual(
            self.client_b.delete(f"/api/v1/cartridges/import/upload/{token_a}/").status_code,
            403,
        )

        # 补传第 1 片 -> complete 成功预览（校验顶层扁平字段与 manifest 一致）
        r1 = self.client_a.post(
            f"/api/v1/cartridges/import/upload/{token_a}/chunk/",
            {"chunk_index": "1", "chunk": SimpleUploadedFile("p1.part", parts[1])},
        )
        self.assertEqual(r1.status_code, 200)
        comp_resp = self.client_a.post(f"/api/v1/cartridges/import/upload/{token_a}/complete/")
        self.assertEqual(comp_resp.status_code, 200, comp_resp.content.decode("utf-8"))
        comp_ins = comp_resp.json()["inspection"]
        self.assertTrue(comp_ins["valid"])
        for key in flat_keys:
            self.assertIn(key, comp_ins, f"upload/complete 缺少顶层字段 {key}")
            self.assertEqual(comp_ins[key], comp_ins["manifest"][key])

        # 篡改 sha256 -> complete 报错 400
        bad_init = self.client_a.post(
            "/api/v1/cartridges/import/upload/init/",
            data=json.dumps({
                "filename": "bad_sha.spritedeck",
                "total_size": total,
                "total_chunks": 1,
                "sha256": "0" * 64,
            }),
            content_type="application/json",
        )
        self.assertEqual(bad_init.status_code, 201)
        bad_token = bad_init.json()["staging_token"]
        self.client_a.post(
            f"/api/v1/cartridges/import/upload/{bad_token}/chunk/",
            {"chunk_index": "0", "chunk": SimpleUploadedFile("all.part", archive_bytes)},
        )
        self.assertEqual(
            self.client_a.post(f"/api/v1/cartridges/import/upload/{bad_token}/complete/").status_code,
            400,
        )

        # 用户 A 清理自己的会话
        self.assertEqual(
            self.client_a.delete(f"/api/v1/cartridges/import/upload/{token_a}/").status_code,
            200,
        )
        self.assertEqual(
            self.client_a.post(f"/api/v1/cartridges/import/upload/{token_a}/complete/").status_code,
            404,
        )

    # ------------------------------------------------------------------
    # 场景 5：安全对抗用例
    # ------------------------------------------------------------------
    def test_05_security_adversarial_cases(self):
        bundle = self._seed_rich_bundle()
        cart_fork = self._create_cartridge(
            self.client_a, bundle, title="安全测试卡带", allow_fork=True
        )["cartridge"]
        _, valid_bytes = self._download_archive(self.client_a, cart_fork["id"])

        # 1. 篡改 data/questions.json -> 400
        tampered_q = _rewrite_zip(
            valid_bytes,
            mutate_fn=lambda entries: [
                (n, b'[{"tampered":true}]' if n == "data/questions.json" else d, c)
                for n, d, c in entries
            ],
        )
        self.assertEqual(self._inspect_upload(self.client_b, tampered_q).status_code, 400)

        # 2. 篡改 media/* 字节 -> 400
        tampered_m = _rewrite_zip(
            valid_bytes,
            mutate_fn=lambda entries: [
                (n, (d + b"\x00") if n.startswith("media/") else d, c)
                for n, d, c in entries
            ],
        )
        self.assertEqual(self._inspect_upload(self.client_b, tampered_m).status_code, 400)

        # 3. Zip-Slip (../evil.txt) -> 400
        zip_slip = _rewrite_zip(
            valid_bytes,
            mutate_fn=lambda entries: entries + [("../evil.txt", b"pwned", zipfile.ZIP_DEFLATED)],
        )
        self.assertEqual(self._inspect_upload(self.client_b, zip_slip).status_code, 400)

        # 4. HTML/文本伪装为 .png（即使重算 SHA-256 与 manifest 校验和，仍须被 Pillow 验真拦截）
        fake_png = b"<html><script>alert(1)</script></html>"
        fake_sha = _sha256(fake_png)

        def _inject_fake_png(entries):
            new_entries = []
            for n, d, c in entries:
                if n == "manifest.json":
                    manifest = json.loads(d.decode("utf-8"))
                    manifest["media_files"] = [
                        {
                            "path": f"media/{fake_sha[:2]}/{fake_sha}.png",
                            "sha256": fake_sha,
                            "ext": ".png",
                            "size_bytes": len(fake_png),
                            "width": 10,
                            "height": 10,
                        }
                    ]
                    manifest = _recompute_manifest_checksum(manifest)
                    new_entries.append((n, _canonical_json_bytes(manifest), c))
                elif n.startswith("media/"):
                    continue
                elif n == "data/questions.json":
                    # 清空旧媒体引用以直达 Pillow 验真环节
                    rows = json.loads(d.decode("utf-8"))
                    for r in rows:
                        r["raw_image_sha256"] = None
                        r["image_sha256"] = None
                        r["answer_image_sha256"] = None
                    new_entries.append((n, _canonical_json_bytes(rows), c))
                elif n == "data/notes.json":
                    rows = json.loads(d.decode("utf-8"))
                    for r in rows:
                        r["image_sha256"] = None
                    new_entries.append((n, _canonical_json_bytes(rows), c))
                else:
                    new_entries.append((n, d, c))
            # 同步更新 manifest 中 questions/notes 的 sha256 与总 checksum
            by_name = {n: d for n, d, _ in new_entries}
            manifest = json.loads(by_name["manifest.json"].decode("utf-8"))
            for key in ("questions", "notes"):
                raw_json = by_name[f"data/{key}.json"]
                manifest["data_files"][key]["sha256"] = _sha256(raw_json)
                manifest["data_files"][key]["count"] = len(json.loads(raw_json.decode("utf-8")))
            manifest = _recompute_manifest_checksum(manifest)
            final_entries = [
                (n, _canonical_json_bytes(manifest) if n == "manifest.json" else d, c)
                for n, d, c in new_entries
            ]
            final_entries.append((f"media/{fake_sha[:2]}/{fake_sha}.png", fake_png, zipfile.ZIP_STORED))
            return final_entries

        disguised = _rewrite_zip(valid_bytes, mutate_fn=_inject_fake_png)
        disguised_resp = self._inspect_upload(self.client_b, disguised)
        self.assertEqual(disguised_resp.status_code, 400)

        # 5. 错误 schema -> 400
        def _bad_schema(entries):
            out = []
            for n, d, c in entries:
                if n == "manifest.json":
                    m = json.loads(d.decode("utf-8"))
                    m["schema"] = "evil-schema/v999"
                    out.append((n, _canonical_json_bytes(m), c))
                else:
                    out.append((n, d, c))
            return out

        self.assertEqual(
            self._inspect_upload(self.client_b, _rewrite_zip(valid_bytes, mutate_fn=_bad_schema)).status_code,
            400,
        )

        # 6. 多余非法成员路径 -> 400
        extra_entry = _rewrite_zip(
            valid_bytes,
            mutate_fn=lambda entries: entries + [("extras/readme.txt", b"hello", zipfile.ZIP_DEFLATED)],
        )
        self.assertEqual(self._inspect_upload(self.client_b, extra_entry).status_code, 400)

        # 6b. 畸形整数字段/非数组引用字段（同步重算 data_files 与总 checksum）-> 稳定返回 400 而非 500
        def _tamper_data_json(key: str, mutate_rows_fn):
            def _mutate(entries):
                by_name = {n: (d, c) for n, d, c in entries}
                target_path = f"data/{key}.json"
                rows = json.loads(by_name[target_path][0].decode("utf-8"))
                mutate_rows_fn(rows)
                raw_rows = _canonical_json_bytes(rows)
                by_name[target_path] = (raw_rows, by_name[target_path][1])

                manifest = json.loads(by_name["manifest.json"][0].decode("utf-8"))
                manifest["data_files"][key]["sha256"] = _sha256(raw_rows)
                manifest["data_files"][key]["count"] = len(rows)
                manifest = _recompute_manifest_checksum(manifest)
                by_name["manifest.json"] = (_canonical_json_bytes(manifest), by_name["manifest.json"][1])
                return [(n, d, c) for n, (d, c) in by_name.items()]

            return _rewrite_zip(valid_bytes, mutate_fn=_mutate)

        malformed_cases = [
            _tamper_data_json("chapters", lambda rows: rows[0].__setitem__("order", "bad")),
            _tamper_data_json("chapters", lambda rows: rows[0].__setitem__("order", -1)),
            _tamper_data_json("questions", lambda rows: rows[0].__setitem__("knowledge_point_uids", 123)),
        ]
        for idx, bad_zip in enumerate(malformed_cases):
            bad_resp = self._inspect_upload(self.client_b, bad_zip, filename=f"malformed_{idx}.spritedeck")
            self.assertEqual(
                bad_resp.status_code,
                400,
                f"畸形字段用例 #{idx} 期望 400，实际 {bad_resp.status_code}: {bad_resp.content.decode('utf-8')}",
            )

        # 7. allow_fork=False 但强行 mode="import_personal" -> 403
        cart_nofork = self._create_cartridge(
            self.client_a, bundle, title="禁复刻强导测试", allow_fork=False
        )["cartridge"]
        _, nofork_bytes = self._download_archive(self.client_a, cart_nofork["id"])
        ins_nf = self._inspect_upload(self.client_b, nofork_bytes)
        self.assertEqual(ins_nf.status_code, 200)
        self.assertFalse(ins_nf.json()["inspection"]["can_import_personal"])
        nf_token = ins_nf.json()["staging_token"]
        self.assertEqual(
            self._commit_import(self.client_b, nf_token, mode="import_personal").status_code,
            403,
        )
        # 权限被拒后暂存包应保留，改选 mount_cartridge 仍可成功
        self.assertEqual(
            self._commit_import(self.client_b, nf_token, mode="mount_cartridge").status_code,
            200,
        )

    # ------------------------------------------------------------------
    # 场景 6：模式 A 同站导入无冲突、幂等、同源升级、防盗发与二跳流转
    # ------------------------------------------------------------------
    def test_06_mode_a_same_site_import_idempotent_upgrade_and_anti_republish(self):
        bundle = self._seed_rich_bundle()
        created = self._create_cartridge(
            self.client_a, bundle, title="同源升级卡带", version="1.0.0", allow_fork=True
        )
        cart_a_id = created["cartridge"]["id"]
        cart_a_uid = created["cartridge"]["uid"]

        _, v1_bytes = self._download_archive(self.client_a, cart_a_id)
        blobs_before = MediaBlob.objects.count()

        # 用户 B 导入 v1.0.0（同站 DB 无 UID 冲突）
        ins1 = self._inspect_upload(self.client_b, v1_bytes)
        self.assertEqual(ins1.status_code, 200)
        self.assertEqual(ins1.json()["inspection"]["existing_status"], "new")
        commit1 = self._commit_import(self.client_b, ins1.json()["staging_token"], mode="mount_cartridge")
        self.assertEqual(commit1.status_code, 200, commit1.content.decode("utf-8"))
        c1_data = commit1.json()
        self.assertEqual(c1_data["action"], "installed")
        self.assertFalse(c1_data["idempotent"])

        imported_c_id = c1_data["cartridge"]["id"]
        imported_c = Cartridge.objects.get(id=imported_c_id)
        self.assertEqual(imported_c.origin_type, "IMPORTED")
        self.assertEqual(imported_c.visibility, "PRIVATE")
        self.assertEqual(str(imported_c.origin_uid), cart_a_uid)
        self.assertNotEqual(str(imported_c.uid), cart_a_uid)
        # MediaBlob 零拷贝去重，表行数不翻倍
        self.assertEqual(MediaBlob.objects.count(), blobs_before)

        # 二次导入同版本 -> 幂等返回 already_exists
        ins_dup = self._inspect_upload(self.client_b, v1_bytes)
        self.assertEqual(ins_dup.json()["inspection"]["existing_status"], "duplicate_version")
        commit_dup = self._commit_import(self.client_b, ins_dup.json()["staging_token"], mode="mount_cartridge")
        self.assertEqual(commit_dup.status_code, 200)
        self.assertTrue(commit_dup.json()["idempotent"])
        self.assertEqual(commit_dup.json()["action"], "already_exists")

        # 作者新增题目并发布 v1.1.0 再导出
        q3 = ExamQuestion.objects.create(
            owner=self.author,
            created_by=self.author,
            subject=bundle["subject"],
            paper=bundle["paper"],
            year=2025,
            source="2025真题",
            question_type="CALC",
            question_number="3",
            page=2,
            score=10,
            difficulty=4,
            content="新增解答题：证明微分中值定理应用",
            answer="证明略",
        )
        q3.knowledge_points.add(bundle["kp"])
        pub_v2 = self.client_a.post(
            f"/api/v1/cartridges/{cart_a_id}/publish/",
            data=json.dumps({"version": "1.1.0", "changelog": "新增第3题"}),
            content_type="application/json",
        )
        self.assertEqual(pub_v2.status_code, 200)
        _, v2_bytes = self._download_archive(self.client_a, cart_a_id)

        ins_up = self._inspect_upload(self.client_b, v2_bytes)
        self.assertEqual(ins_up.status_code, 200)
        self.assertEqual(ins_up.json()["inspection"]["existing_status"], "upgrade")
        commit_up = self._commit_import(self.client_b, ins_up.json()["staging_token"], mode="mount_cartridge")
        self.assertEqual(commit_up.status_code, 200)
        self.assertEqual(commit_up.json()["action"], "upgraded")
        self.assertEqual(commit_up.json()["release"]["version"], "1.1.0")
        slot_b = UserCartridgeInstall.objects.get(user=self.user_b, cartridge=imported_c)
        self.assertEqual(slot_b.installed_release.version, "1.1.0")
        self.assertEqual(slot_b.installed_release.questions.count(), 3)

        # 防盗发：不出现在 authored 列表，update / publish / share-codes 全部 403
        authored_resp = self.client_b.get("/api/v1/cartridges/authored/")
        self.assertEqual(authored_resp.status_code, 200)
        self.assertEqual(authored_resp.json()["cartridges"], [])
        self.assertEqual(
            self.client_b.post(
                f"/api/v1/cartridges/{imported_c_id}/update/",
                data=json.dumps({"title": "企图篡改"}),
                content_type="application/json",
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client_b.post(
                f"/api/v1/cartridges/{imported_c_id}/publish/",
                data=json.dumps({"version": "2.0.0"}),
                content_type="application/json",
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client_b.post(
                f"/api/v1/cartridges/{imported_c_id}/share-codes/",
                data=json.dumps({"label": "盗发口令"}),
                content_type="application/json",
            ).status_code,
            403,
        )

        # 二跳流转：用户 B 再次导出 allow_fork=True 的导入卡带，cartridge_uid 仍沿用 origin_uid
        hop2_resp, hop2_bytes = self._download_archive(self.client_b, imported_c_id)
        self.assertEqual(hop2_resp.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(hop2_bytes), "r") as zf:
            hop2_manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            self.assertEqual(hop2_manifest["cartridge_uid"], cart_a_uid)

    # ------------------------------------------------------------------
    # 场景 7：模式 B 直接导入个人可编辑库与幂等去重
    # ------------------------------------------------------------------
    def test_07_mode_b_import_personal_and_idempotency(self):
        bundle = self._seed_rich_bundle()
        author_kp_id = bundle["kp"].id
        cart_id = self._create_cartridge(
            self.client_a, bundle, title="个人库克隆卡带", allow_fork=True
        )["cartridge"]["id"]
        _, archive_bytes = self._download_archive(self.client_a, cart_id)

        ins1 = self._inspect_upload(self.client_b, archive_bytes)
        self.assertEqual(ins1.status_code, 200)
        res1 = self._commit_import(self.client_b, ins1.json()["staging_token"], mode="import_personal")
        self.assertEqual(res1.status_code, 200, res1.content.decode("utf-8"))
        d1 = res1.json()
        self.assertEqual(d1["created"]["papers"], 1)
        self.assertEqual(d1["created"]["questions"], 2)
        self.assertEqual(d1["created"]["notes"], 1)
        self.assertEqual(d1["created"]["mindmaps"], 1)

        # 验证所有资产均归属用户 B 且独立可编辑
        self.assertEqual(Subject.objects.filter(owner=self.user_b).count(), 1)
        self.assertEqual(Chapter.objects.filter(subject__owner=self.user_b).count(), 2)
        b_kp = KnowledgePoint.objects.get(chapter__subject__owner=self.user_b)
        self.assertNotEqual(b_kp.id, author_kp_id)
        self.assertEqual(ExamPaperCategory.objects.filter(owner=self.user_b).count(), 1)
        self.assertEqual(ExamPaper.objects.filter(owner=self.user_b).count(), 1)
        self.assertEqual(ExamQuestion.objects.filter(owner=self.user_b).count(), 2)
        self.assertEqual(SubjectSpark.objects.filter(user=self.user_b).count(), 1)
        b_mm = MindMap.objects.get(user=self.user_b)

        # 验证导图节点 db_id 已重映射到用户 B 自己的考点 ID
        child_node_data = b_mm.structure_data["children"][0]["data"]
        self.assertEqual(child_node_data.get("db_id"), b_kp.id)
        self.assertNotEqual(child_node_data.get("db_id"), author_kp_id)

        # 再次以 mode="import_personal" 重复导入同一包 -> 幂等跳过
        ins2 = self._inspect_upload(self.client_b, archive_bytes)
        res2 = self._commit_import(self.client_b, ins2.json()["staging_token"], mode="import_personal")
        self.assertEqual(res2.status_code, 200)
        d2 = res2.json()
        self.assertEqual(d2["created"]["papers"], 0)
        self.assertEqual(d2["created"]["questions"], 0)
        self.assertEqual(d2["created"]["notes"], 0)
        self.assertEqual(d2["created"]["mindmaps"], 0)
        self.assertGreater(d2["skipped_duplicates"]["questions"], 0)
        self.assertEqual(d2["skipped_duplicates"]["papers"], 1)
        self.assertEqual(d2["skipped_duplicates"]["notes"], 1)
        self.assertEqual(d2["skipped_duplicates"]["mindmaps"], 1)
        self.assertEqual(ExamQuestion.objects.filter(owner=self.user_b).count(), 2)

    # ------------------------------------------------------------------
    # 场景 8：同包「笔记 ↔ 题目」绑定全链路
    # ------------------------------------------------------------------
    def test_08_note_question_binding_full_chain(self):
        bundle = self._seed_rich_bundle()
        created = self._create_cartridge(self.client_a, bundle, title="笔记题绑定卡带", allow_fork=True)
        cart_id = created["cartridge"]["id"]
        rel_id = created["published_release"]["id"]
        q1_uid = str(bundle["question"].uid)

        # 1. 作者发版后用户 B 安装：GET /api/v1/sparks/ 含 related_questions (crq-) 且支持反查
        self.assertEqual(self.client_b.post(f"/api/v1/cartridges/{cart_id}/install/").status_code, 200)
        sparks_resp = self.client_b.get("/api/v1/sparks/")
        self.assertEqual(sparks_resp.status_code, 200)
        notes = sparks_resp.json()["results"]
        self.assertEqual(len(notes), 1)
        self.assertTrue(notes[0]["id"].startswith("crn-"))
        self.assertEqual(len(notes[0]["related_questions"]), 1)
        crq_ref = notes[0]["related_questions"][0]["id"]
        self.assertTrue(crq_ref.startswith("crq-"))
        self.assertEqual(notes[0]["question_ids"], [crq_ref])

        rev_resp = self.client_b.get(f"/api/v1/sparks/?question_id={crq_ref}")
        self.assertEqual(rev_resp.status_code, 200)
        rev_notes = rev_resp.json()["results"]
        self.assertEqual(len(rev_notes), 1)
        self.assertEqual(rev_notes[0]["id"], notes[0]["id"])

        # 2. 导出 .spritedeck 校验 data/notes.json 含 related_question_uids
        _, archive_bytes = self._download_archive(self.client_a, cart_id)
        with zipfile.ZipFile(io.BytesIO(archive_bytes), "r") as zf:
            exported_notes = json.loads(zf.read("data/notes.json").decode("utf-8"))
            self.assertEqual(exported_notes[0]["related_question_uids"], [q1_uid])

        # 3. 模式 A 导入（用户 C）：新实例快照反向查询仍可查到该笔记
        ins_c = self._inspect_upload(self.client_c, archive_bytes)
        com_c = self._commit_import(self.client_c, ins_c.json()["staging_token"], mode="mount_cartridge")
        self.assertEqual(com_c.status_code, 200)
        c_rel_id = com_c.json()["release"]["id"]
        c_crq = CartridgeReleaseQuestion.objects.get(release_id=c_rel_id, source_uid=q1_uid)
        c_rev = self.client_c.get(f"/api/v1/sparks/?question_id=crq-{c_crq.id}")
        self.assertEqual(c_rev.status_code, 200)
        self.assertEqual(len(c_rev.json()["results"]), 1)
        self.assertTrue(c_rev.json()["results"][0]["id"].startswith("crn-"))

        # 4. 模式 B 导入（用户 D）：个人库笔记 related_questions 自动重连个人库题目
        ins_d = self._inspect_upload(self.client_d, archive_bytes)
        com_d = self._commit_import(self.client_d, ins_d.json()["staging_token"], mode="import_personal")
        self.assertEqual(com_d.status_code, 200)
        d_note = SubjectSpark.objects.get(user=self.user_d)
        d_q = ExamQuestion.objects.get(owner=self.user_d, forked_from_uid=q1_uid)
        self.assertEqual(list(d_note.related_questions.values_list("id", flat=True)), [d_q.id])

        # 5. fork_release_note：未复刻题时回退关联快照题；已复刻题时关联个人库题
        rel_note = CartridgeReleaseNote.objects.get(release_id=rel_id)
        rel_paper = rel_note.release.papers.first()
        # 用户 B 未复刻题目 -> 绑定 related_cartridge_questions
        forked_note_b = fork_release_note(self.user_b, rel_note)
        self.assertEqual(forked_note_b.related_questions.count(), 0)
        self.assertEqual(forked_note_b.related_cartridge_questions.count(), 1)
        # 用户 B 先复刻试卷（产生个人同源题）再复刻笔记 -> 绑定 personal related_questions
        fork_release_paper(self.user_b, rel_paper)
        forked_note_b2 = fork_release_note(self.user_b, rel_note)
        self.assertEqual(forked_note_b2.related_questions.count(), 1)
        self.assertEqual(str(forked_note_b2.related_questions.first().forked_from_uid), q1_uid)
        self.assertEqual(forked_note_b2.related_cartridge_questions.count(), 0)

    # ------------------------------------------------------------------
    # 场景 9：MCP 协同闭环（export_archive + upload_store + inspect/import_archive）
    # ------------------------------------------------------------------
    def test_09_mcp_roundtrip_export_and_import(self):
        bundle = self._seed_rich_bundle()
        c_fork = self._create_cartridge(
            self.client_a, bundle, title="MCP导出卡带", allow_fork=True
        )["cartridge"]
        c_nofork = self._create_cartridge(
            self.client_a, bundle, title="MCP禁导出卡带", allow_fork=False
        )["cartridge"]
        self.assertEqual(self.client_b.post(f"/api/v1/cartridges/{c_fork['id']}/install/").status_code, 200)
        self.assertEqual(self.client_b.post(f"/api/v1/cartridges/{c_nofork['id']}/install/").status_code, 200)

        tok_a = self._issue_mcp_token("secret_author_xyz", "pw_author_archive_123")
        tok_b = self._issue_mcp_token("learner_b", "pw_learner_b_123")
        tok_c = self._issue_mcp_token("learner_c", "pw_learner_c_123")
        server = create_mcp_server()

        # 1. 作者导出 -> 下载票据 -> Starlette serve_lecture_export 校验
        exp_a = _parse_mcp_result(asyncio.run(server.call_tool(
            "django_cartridge_manage",
            {
                "action": "export_archive",
                "cartridge_id": c_fork["id"],
                "profile": "full",
                "author_label": "MCP教研组",
                "token": tok_a,
            },
        )))
        self.assertTrue(exp_a["success"], exp_a)
        dl_path = exp_a["download_path"]
        self.assertTrue(dl_path.startswith("/exports/"))

        status, hdrs, archive_bytes = asyncio.run(_call_asgi_get(_export_starlette_app(), dl_path))
        self.assertEqual(status, 200)
        self.assertEqual(hdrs["content-type"], ARCHIVE_MIME_TYPE)
        self.assertIn("attachment;", hdrs["content-disposition"])
        self.assertIn("filename*=UTF-8''", hdrs["content-disposition"])
        with zipfile.ZipFile(io.BytesIO(archive_bytes), "r") as zf:
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            self.assertEqual(manifest["schema"], ARCHIVE_SCHEMA_VERSION)
            self.assertEqual(manifest["author"], "MCP教研组")

        # 2. 已插卡用户 B 导出 allow_fork=True -> 成功；allow_fork=False -> 权限拒绝
        exp_b_ok = _parse_mcp_result(asyncio.run(server.call_tool(
            "django_cartridge_manage",
            {
                "action": "export_archive",
                "cartridge_id": c_fork["id"],
                "profile": "light",
                "token": tok_b,
            },
        )))
        self.assertTrue(exp_b_ok["success"], exp_b_ok)
        self.assertEqual(exp_b_ok["export_profile"], "light")

        exp_b_deny = _parse_mcp_result(asyncio.run(server.call_tool(
            "django_cartridge_manage",
            {
                "action": "export_archive",
                "cartridge_id": c_nofork["id"],
                "profile": "full",
                "token": tok_b,
            },
        )))
        self.assertFalse(exp_b_deny["success"])

        # 3. 通过 upload_store.add_archive_file 上传 .spritedeck 获取 upload://<ticket>/<file_id>
        session_c = upload_store.create_session(
            user_id=self.user_c.id,
            username=self.user_c.username,
            purpose="cartridge_import",
        )
        entry_c = upload_store.add_archive_file(session_c.ticket_id, archive_bytes, "mcp_test.spritedeck")
        archive_ref = entry_c["media_ref"]
        self.assertTrue(archive_ref.startswith("upload://"))

        # 跨用户票据越权拦截：用户 B 盗用用户 C 的 archive_ref
        hijack_ins = _parse_mcp_result(asyncio.run(server.call_tool(
            "django_cartridge_slot",
            {"action": "inspect_archive", "archive_ref": archive_ref, "token": tok_b},
        )))
        self.assertFalse(hijack_ins["success"])
        hijack_imp = _parse_mcp_result(asyncio.run(server.call_tool(
            "django_cartridge_slot",
            {"action": "import_archive", "archive_ref": archive_ref, "mode": "mount_cartridge", "token": tok_b},
        )))
        self.assertFalse(hijack_imp["success"])

        # 用户 C 正常 inspect_archive -> mount_cartridge -> import_personal
        ins_c = _parse_mcp_result(asyncio.run(server.call_tool(
            "django_cartridge_slot",
            {"action": "inspect_archive", "archive_ref": archive_ref, "token": tok_c},
        )))
        self.assertTrue(ins_c["success"], ins_c)
        self.assertTrue(ins_c["valid"])
        self.assertEqual(ins_c["existing_status"], "new")

        imp_mount = _parse_mcp_result(asyncio.run(server.call_tool(
            "django_cartridge_slot",
            {"action": "import_archive", "archive_ref": archive_ref, "mode": "mount_cartridge", "token": tok_c},
        )))
        self.assertTrue(imp_mount["success"], imp_mount)
        self.assertEqual(imp_mount["mode"], "mount_cartridge")
        self.assertEqual(imp_mount["action"], "installed")
        self.assertIsNotNone(imp_mount["slot_id"])

        imp_personal = _parse_mcp_result(asyncio.run(server.call_tool(
            "django_cartridge_slot",
            {"action": "import_archive", "archive_ref": archive_ref, "mode": "import_personal", "token": tok_c},
        )))
        self.assertTrue(imp_personal["success"], imp_personal)
        self.assertEqual(imp_personal["mode"], "import_personal")
        self.assertEqual(imp_personal["created"]["questions"], 2)
        self.assertEqual(imp_personal["created"]["notes"], 1)
        self.assertEqual(imp_personal["created"]["mindmaps"], 1)

    # ------------------------------------------------------------------
    # 场景 10：静态 SVG 矢量图导出/导入兼容与防 XSS/XXE 对抗校验
    # ------------------------------------------------------------------
    def test_10_static_svg_support_and_security_guards(self):
        static_svg = (
            b'<?xml version="1.0" standalone="no"?>\n'
            b'<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 20010904//EN"\n'
            b' "http://www.w3.org/TR/2001/REC-SVG-20010904/DTD/svg10.dtd">\n'
            b'<svg version="1.0" xmlns="http://www.w3.org/2000/svg" '
            b'width="800.5pt" height="400.2pt" viewBox="0 0 800 400">'
            b'<g fill="#000000"><path d="M0 0 L100 100 Z"/></g></svg>'
        )
        subj = Subject.objects.create(owner=self.author, name="考研英语一_SVG", code="english1", order=1)
        cat = ExamPaperCategory.objects.create(owner=self.author, subject=subj, name="英语一真题")
        paper = ExamPaper.objects.create(owner=self.author, category=cat, sequence="2003")
        ExamQuestion.objects.create(
            owner=self.author,
            created_by=self.author,
            subject=subj,
            paper=paper,
            year=2003,
            question_type="WRITING_B",
            question_number="61",
            content="Write an essay based on the picture.",
            image=SimpleUploadedFile("2003-picture.svg", static_svg, content_type="image/svg+xml"),
        )
        cart = self.client_a.post(
            "/api/v1/cartridges/create/",
            data=json.dumps({
                "title": "英语SVG卡带",
                "subject_tag": "english1",
                "subject_name": "考研英语一_SVG",
                "visibility": "PUBLIC",
                "allow_fork": True,
                "publish_immediately": True,
                "version": "1.0.0",
                "recipe_items": [{"item_type": "PAPER_CATEGORY", "object_id": cat.id, "sort_order": 0}],
            }),
            content_type="application/json",
        )
        self.assertEqual(cart.status_code, 201, cart.content.decode("utf-8"))
        cart_id = cart.json()["cartridge"]["id"]

        exp_resp, archive_bytes = self._download_archive(self.client_a, cart_id, profile="full")
        self.assertEqual(exp_resp.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(archive_bytes), "r") as zf:
            media_entries = [n for n in zf.namelist() if n.startswith("media/")]
            self.assertTrue(any(n.endswith(".svg") for n in media_entries), media_entries)

        # 模式 A：同包导出再导入校验预览与挂载
        ins_resp = self._inspect_upload(self.client_b, archive_bytes, filename="english_svg.spritedeck")
        self.assertEqual(ins_resp.status_code, 200, ins_resp.content.decode("utf-8"))
        token_a = ins_resp.json()["staging_token"]
        mount_resp = self._commit_import(self.client_b, token_a, mode="mount_cartridge", auto_mount=True)
        self.assertEqual(mount_resp.status_code, 200, mount_resp.content.decode("utf-8"))

        # 模式 B：直接导入个人可编辑库
        ins_resp_b = self._inspect_upload(self.client_b, archive_bytes, filename="english_svg.spritedeck")
        self.assertEqual(ins_resp_b.status_code, 200)
        token_b = ins_resp_b.json()["staging_token"]
        pers_resp = self._commit_import(self.client_b, token_b, mode="import_personal")
        self.assertEqual(pers_resp.status_code, 200, pers_resp.content.decode("utf-8"))
        self.assertEqual(pers_resp.json()["created"]["questions"], 1)

        # 辅助：替换包内 .svg 媒体（并同步重算 data_files / media_files 与总 checksum）
        def _replace_media(new_bytes: bytes, new_ext: str) -> bytes:
            def _mutate(entries):
                by_name = {n: (d, c) for n, d, c in entries}
                manifest = json.loads(by_name["manifest.json"][0].decode("utf-8"))
                old_svg = next(m for m in manifest["media_files"] if m["ext"] == ".svg")
                old_sha = old_svg["sha256"]
                new_sha = _sha256(new_bytes)
                new_path = f"media/{new_sha[:2]}/{new_sha}{new_ext}"
                by_name.pop(old_svg["path"], None)
                by_name[new_path] = (new_bytes, zipfile.ZIP_STORED)
                old_svg["path"] = new_path
                old_svg["sha256"] = new_sha
                old_svg["ext"] = new_ext
                old_svg["size_bytes"] = len(new_bytes)

                qs = json.loads(by_name["data/questions.json"][0].decode("utf-8"))
                for q in qs:
                    for k in ("raw_image_sha256", "image_sha256", "answer_image_sha256"):
                        if q.get(k) == old_sha:
                            q[k] = new_sha
                raw_qs = _canonical_json_bytes(qs)
                by_name["data/questions.json"] = (raw_qs, by_name["data/questions.json"][1])
                manifest["data_files"]["questions"]["sha256"] = _sha256(raw_qs)
                manifest = _recompute_manifest_checksum(manifest)
                by_name["manifest.json"] = (_canonical_json_bytes(manifest), by_name["manifest.json"][1])
                return [(n, d, c) for n, (d, c) in by_name.items()]

            return _rewrite_zip(archive_bytes, mutate_fn=_mutate)

        malicious_svgs = [
            b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
            b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"><path d="M0 0"/></svg>',
            b'<!DOCTYPE svg [<!ENTITY xxe "boom">]><svg xmlns="http://www.w3.org/2000/svg">&xxe;</svg>',
            b'<svg xmlns="http://www.w3.org/2000/svg"><foreignObject width="10" height="10"><body/></foreignObject></svg>',
            b'<svg xmlns="http://www.w3.org/2000/svg"><image href="https://evil.example/x.png"/></svg>',
        ]
        for idx, payload in enumerate(malicious_svgs):
            bad_bytes = _replace_media(payload, ".svg")
            bad_resp = self._inspect_upload(self.client_b, bad_bytes, filename=f"bad_{idx}.spritedeck")
            self.assertEqual(bad_resp.status_code, 400, f"malicious svg #{idx} should be rejected")

        # 将合法 SVG 伪装为 .png 仍应被 Pillow 验真拦截
        disguised_bytes = _replace_media(static_svg, ".png")
        disguised_resp = self._inspect_upload(self.client_b, disguised_bytes, filename="disguised.spritedeck")
        self.assertEqual(disguised_resp.status_code, 400)
