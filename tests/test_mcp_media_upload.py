# -*- coding: utf-8 -*-
"""
MCP 全链路图片上传测试：
1. 统一图片校验解析基座（格式嗅探、安全拦截、MEDIA_ROOT 沙箱、旋转裁剪、事务回滚清理）
2. 短期上传票据、网页拖拽页、多图与 ZIP 安全解压、Bearer 直传端点、重启恢复与跨租户隔离
3. 全部 MCP 图片写入入口（django_intake_mistake、django_intake_exam_paper、django_set_question_answer、django_mutate）
"""

import asyncio
import base64
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import time
import zipfile

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from PIL import Image

from apps.common.services.group_service import assign_user_to_group, setup_all_groups
from apps.common.services.media_service import MediaValidationError, resolve_media_source
from apps.curriculum.models import Chapter, Subject
from apps.mistakes.models import MistakeRecord
from apps.questions.models import ExamPaper, ExamPaperCategory, ExamQuestion
from apps.sparks.models import SubjectSpark
from mcp_server import create_mcp_server
from mcp_server.auth import auth_manager
from mcp_server.media_upload import (
    UPLOAD_MAX_AGE_SECONDS,
    cleanup_old_uploads,
    upload_store,
)
from mcp_server.transport.app import create_hybrid_mcp_app

MARK = "[MCP图片测试-可删]"


def _make_image_bytes(fmt: str = "PNG", size=(12, 8), color="steelblue") -> bytes:
    buf = io.BytesIO()
    mode = "RGBA" if fmt == "PNG" else "RGB"
    Image.new(mode, size, color).save(buf, format=fmt)
    return buf.getvalue()


def _make_data_uri(fmt: str = "PNG", size=(12, 8), color="steelblue") -> str:
    mime = {
        "PNG": "image/png",
        "JPEG": "image/jpeg",
        "WEBP": "image/webp",
    }[fmt]
    raw = _make_image_bytes(fmt=fmt, size=size, color=color)
    return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"


def _make_zip_bytes(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


def _build_multipart(files: list[tuple[str, str, bytes, str]], boundary: str = "----McpTestBoundary7MA4YWxkTrZu0gW"):
    parts = []
    for field_name, filename, content, content_type in files:
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n".encode("utf-8")
            + content
            + b"\r\n"
        )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)
    header = f"multipart/form-data; boundary={boundary}"
    return body, header


async def _call_asgi(app, method: str, path: str, *, body: bytes = b"", headers=None, query_string: str = ""):
    status = {}
    resp_headers = []
    resp_body = bytearray()
    sent = {"done": False}

    async def receive():
        if not sent["done"]:
            sent["done"] = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        if message["type"] == "http.response.start":
            status["code"] = message["status"]
            resp_headers.extend(message.get("headers") or [])
        elif message["type"] == "http.response.body":
            resp_body.extend(message.get("body") or b"")

    raw_headers = [(k.lower().encode("latin1"), v.encode("latin1")) for k, v in (headers or {}).items()]
    if body and not any(k == b"content-length" for k, _ in raw_headers):
        raw_headers.append((b"content-length", str(len(body)).encode("ascii")))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("utf-8"),
        "query_string": query_string.encode("utf-8"),
        "headers": raw_headers,
        "client": ("127.0.0.1", 54321),
        "server": ("127.0.0.1", 48084),
        "root_path": "",
    }
    await app(scope, receive, send)
    hdr_map = {k.decode("latin1").lower(): v.decode("latin1") for k, v in resp_headers}
    return status.get("code"), hdr_map, bytes(resp_body)


def _tool_payload(result):
    text = result.content[0].text
    return json.loads(text), text


class MediaServiceTests(SimpleTestCase):
    def setUp(self):
        self.tmp_media = tempfile.mkdtemp()
        self.tmp_outside = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.tmp_media)
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.tmp_media, ignore_errors=True)
        shutil.rmtree(self.tmp_outside, ignore_errors=True)

    def test_base64_format_sniffing_and_rotation(self):
        jpg_uri = _make_data_uri("JPEG", size=(16, 10))
        resolved = resolve_media_source(jpg_uri, allow_local_fs=False)
        self.assertEqual(resolved.mode, "new_bytes")
        self.assertEqual(resolved.format, "JPEG")
        self.assertTrue(resolved.filename.endswith(".jpg"))
        self.assertEqual((resolved.width, resolved.height), (16, 10))

        # 纯 Base64（无 data: 前缀）也应被识别
        raw_png = _make_image_bytes("PNG", size=(20, 10))
        pure_b64 = base64.b64encode(raw_png).decode("ascii")
        rotated = resolve_media_source(pure_b64, allow_local_fs=False, rotation=90)
        self.assertEqual(rotated.format, "PNG")
        self.assertEqual((rotated.width, rotated.height), (10, 20))

    def test_rejects_svg_fake_image_urls_and_outside_paths(self):
        # 1. SVG 拦截
        svg_b64 = base64.b64encode(b"<svg xmlns='http://www.w3.org/2000/svg'></svg>").decode("ascii")
        with self.assertRaises(MediaValidationError):
            resolve_media_source(f"data:image/svg+xml;base64,{svg_b64}", allow_local_fs=False)

        # 2. 伪图片字节拦截
        fake_b64 = base64.b64encode(b"not-a-real-image-content").decode("ascii")
        with self.assertRaises(MediaValidationError):
            resolve_media_source(f"data:image/png;base64,{fake_b64}", allow_local_fs=False)

        # 3. 外部 URL 拦截（防 SSRF）
        with self.assertRaises(MediaValidationError):
            resolve_media_source("https://example.com/a.png", allow_local_fs=False)

        # 4. MEDIA_ROOT 之外的文件：MCP 拒绝，本地 CLI (allow_local_fs=True) 放行
        outside_file = Path(self.tmp_outside) / "local_photo.png"
        outside_file.write_bytes(_make_image_bytes("PNG"))
        with self.assertRaises(MediaValidationError):
            resolve_media_source(str(outside_file), allow_local_fs=False)
        cli_ok = resolve_media_source(str(outside_file), allow_local_fs=True)
        self.assertEqual(cli_ok.mode, "new_bytes")
        self.assertEqual(cli_ok.format, "PNG")

        # 5. MEDIA_ROOT 内相对路径和 /media/ 前缀允许复用
        inside_dir = Path(self.tmp_media) / "questions" / "raw_scans"
        inside_dir.mkdir(parents=True)
        inside_file = inside_dir / "q1.png"
        inside_file.write_bytes(_make_image_bytes("PNG"))
        rel_res = resolve_media_source("questions/raw_scans/q1.png", allow_local_fs=False)
        self.assertEqual(rel_res.mode, "existing_rel")
        self.assertEqual(rel_res.relative_path, "questions/raw_scans/q1.png")
        url_res = resolve_media_source("/media/questions/raw_scans/q1.png", allow_local_fs=False)
        self.assertEqual(url_res.mode, "existing_rel")
        self.assertEqual(url_res.relative_path, "questions/raw_scans/q1.png")

    def test_cleanup_old_uploads_removes_only_stale_ticket_dirs(self):
        now = 1_800_000_000.0
        root = Path(self.tmp_media) / "mcp_uploads"
        root.mkdir(parents=True)
        stale = root / ("a" * 24)
        fresh = root / ("b" * 24)
        other = root / "keep_manual"
        for d in (stale, fresh, other):
            d.mkdir()
            (d / "f.png").write_bytes(b"x")
        os.utime(stale, (now - UPLOAD_MAX_AGE_SECONDS - 10, now - UPLOAD_MAX_AGE_SECONDS - 10))
        os.utime(fresh, (now - 60, now - 60))
        os.utime(other, (now - UPLOAD_MAX_AGE_SECONDS - 10, now - UPLOAD_MAX_AGE_SECONDS - 10))

        removed = cleanup_old_uploads(root, now=now)
        self.assertEqual(removed, 1)
        self.assertFalse(stale.exists())
        self.assertTrue(fresh.is_dir())
        self.assertTrue(other.is_dir())


class McpMediaUploadEndToEndTests(TransactionTestCase):
    def setUp(self):
        self.tmp_media = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.tmp_media)
        self.override.enable()
        upload_store.clear()
        setup_all_groups()

        self.server = create_mcp_server()
        self.asgi_app = create_hybrid_mcp_app(self.server)

        self.admin = User.objects.create_superuser(username=f"{MARK}admin", password="pw-admin-1")
        self.student = User.objects.create_user(username=f"{MARK}student", password="pw-student-1")
        self.other_student = User.objects.create_user(username=f"{MARK}other", password="pw-other-1")
        self.readonly = User.objects.create_user(username=f"{MARK}readonly", password="pw-ro-1")
        assign_user_to_group(self.student.username, "备考学员组")
        assign_user_to_group(self.other_student.username, "备考学员组")

        _, _, self.admin_token, _ = auth_manager.authenticate_credentials(self.admin.username, "pw-admin-1")
        _, _, self.student_token, _ = auth_manager.authenticate_credentials(self.student.username, "pw-student-1")
        _, _, self.other_token, _ = auth_manager.authenticate_credentials(self.other_student.username, "pw-other-1")
        _, _, self.readonly_token, _ = auth_manager.authenticate_credentials(self.readonly.username, "pw-ro-1")

        self.subject = Subject.objects.create(name=f"{MARK}化工原理", code="mcp-img-chem")
        self.chapter = Chapter.objects.create(subject=self.subject, name=f"{MARK}第一章 流体流动")
        self.category = ExamPaperCategory.objects.create(subject=self.subject, name=f"{MARK}真题")
        self.paper = ExamPaper.objects.create(category=self.category, sequence="2026")

    def tearDown(self):
        upload_store.clear()
        for tok in (self.admin_token, self.student_token, self.other_token, self.readonly_token):
            auth_manager.logout(tok)
        self.override.disable()
        shutil.rmtree(self.tmp_media, ignore_errors=True)

    def _call(self, name: str, args: dict, *, token=None):
        payload = dict(args)
        payload["token"] = token or self.admin_token
        return asyncio.run(self.server.call_tool(name, payload))

    def test_upload_session_page_zip_direct_upload_and_tenant_isolation(self):
        # 1. 未认证请求与已禁用用户不能创建上传会话（普通用户零 Group 开箱可用）
        unauth = asyncio.run(self.server.call_tool("django_create_upload_session", {"purpose": "mistake"}))
        self.assertTrue(unauth.is_error)
        self.assertEqual(_tool_payload(unauth)[0]["error_type"], "AUTHENTICATION_REQUIRED")

        self.readonly.is_active = False
        self.readonly.save(update_fields=["is_active"])
        auth_manager._sessions[self.readonly_token].invalidate_cache()
        denied = self._call("django_create_upload_session", {"purpose": "mistake"}, token=self.readonly_token)
        self.assertTrue(denied.is_error)

        # 2. 管理员创建上传会话，GET 上传页返回 200 + CSP nonce
        created = self._call(
            "django_create_upload_session",
            {"purpose": "exam_images", "note": "2026 化工原理切图包"},
            token=self.admin_token,
        )
        self.assertFalse(created.is_error, created.content[0].text)
        cdata, _ = _tool_payload(created)
        ticket_id = cdata["ticket_id"]
        upload_path = cdata["upload_path"]
        self.assertEqual(upload_path, f"/uploads/{ticket_id}")

        status, hdrs, body = asyncio.run(_call_asgi(self.asgi_app, "GET", upload_path))
        self.assertEqual(status, 200)
        self.assertIn("content-security-policy", hdrs)
        self.assertIn("2026 化工原理切图包", body.decode("utf-8"))

        # 未知票据返回 404
        bad_status, _, _ = asyncio.run(_call_asgi(self.asgi_app, "GET", f"/uploads/{'x' * 24}"))
        self.assertEqual(bad_status, 404)

        # 3. POST /uploads/{ticket_id} 上传混合 ZIP（含正常图、macOS 垃圾、非图、Zip Slip）
        zip_bytes = _make_zip_bytes(
            {
                "Q01_raw.png": _make_image_bytes("PNG", size=(24, 16)),
                "diagrams/Q01_diag.jpg": _make_image_bytes("JPEG", size=(20, 12)),
                "__MACOSX/._Q01_raw.png": b"apple-double",
                ".DS_Store": b"junk",
                "README.txt": b"readme",
                "../escape.png": _make_image_bytes("PNG"),
            }
        )
        mp_body, mp_ct = _build_multipart([("files", "2026_math_pack.zip", zip_bytes, "application/zip")])
        up_status, _, up_raw = asyncio.run(
            _call_asgi(self.asgi_app, "POST", upload_path, body=mp_body, headers={"Content-Type": mp_ct})
        )
        self.assertEqual(up_status, 200, up_raw.decode("utf-8", errors="ignore"))
        up_json = json.loads(up_raw.decode("utf-8"))
        self.assertTrue(up_json["success"])
        self.assertEqual(up_json["uploaded_count"], 2)
        self.assertEqual(len(up_json["skipped"]), 2)  # README.txt + ../escape.png

        # 4. 清空内存模拟容器重启，仍可从 meta.json 恢复并 inspect
        upload_store.clear()
        inspected = self._call("django_inspect_upload_session", {"ticket_id": ticket_id}, token=self.admin_token)
        self.assertFalse(inspected.is_error, inspected.content[0].text)
        idata, _ = _tool_payload(inspected)
        self.assertEqual(idata["total_files"], 2)
        names = [item["filename"] for item in idata["files"]]
        self.assertIn("Q01_raw.png", names)
        self.assertIn("diagrams/Q01_diag.jpg", names)

        # 5. 跨租户隔离：学员不能查看也不能消费管理员的上传票据
        cross_inspect = self._call("django_inspect_upload_session", {"ticket_id": ticket_id}, token=self.student_token)
        self.assertTrue(cross_inspect.is_error)
        self.assertEqual(_tool_payload(cross_inspect)[0]["error_type"], "PERMISSION_DENIED")

        stolen_ref = idata["files"][0]["media_ref"]
        cross_intake = self._call(
            "django_intake_mistake",
            {
                "payload": {"subject_name": self.subject.name, "content": f"{MARK} 偷图测试"},
                "image_path": stolen_ref,
                "dual_write_exam": False,
            },
            token=self.student_token,
        )
        self.assertTrue(cross_intake.is_error)
        self.assertIn("越权", _tool_payload(cross_intake)[0]["error"])

        # 6. POST /uploads Bearer 直传端点：无凭证 401，带 Bearer 一步上传成功
        img_mp, img_ct = _build_multipart([("files", "direct.png", _make_image_bytes("PNG"), "image/png")])
        unauth_status, unauth_hdrs, _ = asyncio.run(
            _call_asgi(self.asgi_app, "POST", "/uploads", body=img_mp, headers={"Content-Type": img_ct})
        )
        self.assertEqual(unauth_status, 401)
        self.assertIn("www-authenticate", unauth_hdrs)

        direct_status, _, direct_raw = asyncio.run(
            _call_asgi(
                self.asgi_app,
                "POST",
                "/uploads",
                body=img_mp,
                headers={
                    "Content-Type": img_ct,
                    "Authorization": f"Bearer {self.student_token}",
                },
            )
        )
        self.assertEqual(direct_status, 200, direct_raw.decode("utf-8", errors="ignore"))
        direct_json = json.loads(direct_raw.decode("utf-8"))
        self.assertTrue(direct_json["success"])
        student_ref = direct_json["uploaded"][0]["media_ref"]
        self.assertTrue(student_ref.startswith("upload://"))

        # 学员用自己的直传引用录入错题成功
        mistake_res = self._call(
            "django_intake_mistake",
            {
                "payload": {"subject_name": self.subject.name, "content": f"{MARK} 直传错题"},
                "image_path": student_ref,
                "dual_write_exam": False,
            },
            token=self.student_token,
        )
        self.assertFalse(mistake_res.is_error, mistake_res.content[0].text)
        mdata, _ = _tool_payload(mistake_res)
        self.assertTrue(mdata["image_attached"])
        m_obj = MistakeRecord.objects.get(pk=mdata["mistake_id"])
        self.assertTrue(Path(m_obj.custom_image.path).is_file())

    def test_intake_exam_paper_supports_base64_upload_ref_and_rollback_cleanup(self):
        # 准备一个上传票据放示意图
        mp_body, mp_ct = _build_multipart([("files", "q1_diag.jpg", _make_image_bytes("JPEG"), "image/jpeg")])
        st, _, raw = asyncio.run(
            _call_asgi(
                self.asgi_app,
                "POST",
                "/uploads",
                body=mp_body,
                headers={"Content-Type": mp_ct, "Authorization": f"Bearer {self.admin_token}"},
            )
        )
        self.assertEqual(st, 200)
        diag_ref = json.loads(raw.decode("utf-8"))["uploaded"][0]["media_ref"]

        # 1. 同时写入 raw_image (Base64 PNG)、image (upload:// JPEG)、answer_image (Base64 WEBP)
        res = self._call(
            "django_intake_exam_paper",
            {
                "subject": self.subject.name,
                "year": 2026,
                "paper_category": self.category.name,
                "paper_sequence": "2026",
                "questions": [
                    {
                        "question_number": "1",
                        "question_type": "CALCULATION",
                        "content": f"{MARK} 离心泵管路计算题",
                        "chapter": self.chapter.id,
                        "raw_image": _make_data_uri("PNG"),
                        "image": diag_ref,
                        "answer_image": _make_data_uri("WEBP"),
                    }
                ],
            },
        )
        self.assertFalse(res.is_error, res.content[0].text)
        data, _ = _tool_payload(res)
        self.assertEqual(data["created_count"], 1)
        self.assertEqual(data["images_saved_count"], 3)

        q = ExamQuestion.objects.get(pk=data["created_ids"][0])
        self.assertTrue(q.raw_image.name.endswith(".png"))
        self.assertTrue(q.image.name.endswith(".jpg"))
        self.assertTrue(q.answer_image.name.endswith(".webp"))
        self.assertTrue(Path(q.raw_image.path).is_file())
        self.assertTrue(Path(q.image.path).is_file())
        self.assertTrue(Path(q.answer_image.path).is_file())
        # 示意图 Markdown 只追加一次且指向实际落盘路径
        self.assertEqual(q.content.count("![示意图]("), 1)
        self.assertIn(q.image.name, q.content)

        # 2. 批量回滚测试：第 1 题有效 Base64，第 2 题损坏 Base64 -> 整批回滚且第 1 题新图被清理
        raw_scans_dir = Path(self.tmp_media) / "questions" / "raw_scans"
        before_files = set(raw_scans_dir.rglob("*")) if raw_scans_dir.exists() else set()
        before_count = ExamQuestion.objects.count()

        failed = self._call(
            "django_intake_exam_paper",
            {
                "subject": self.subject.name,
                "year": 2026,
                "paper_category": self.category.name,
                "paper_sequence": "2026",
                "questions": [
                    {
                        "question_number": "2",
                        "question_type": "CALCULATION",
                        "content": f"{MARK} 会被回滚的第2题",
                        "chapter": self.chapter.id,
                        "raw_image": _make_data_uri("PNG"),
                    },
                    {
                        "question_number": "3",
                        "question_type": "CALCULATION",
                        "content": f"{MARK} 坏图第3题",
                        "chapter": self.chapter.id,
                        "raw_image": "data:image/png;base64,!!!NOT_VALID_BASE64!!!",
                    },
                ],
            },
        )
        self.assertTrue(failed.is_error)
        self.assertEqual(ExamQuestion.objects.count(), before_count)
        after_files = set(raw_scans_dir.rglob("*")) if raw_scans_dir.exists() else set()
        self.assertEqual(before_files, after_files)

    def test_set_question_answer_supports_answer_image_single_and_batch(self):
        q1 = ExamQuestion.objects.create(
            subject=self.subject,
            paper=self.paper,
            year=2026,
            question_type="CALCULATION",
            question_number="10",
            content=f"{MARK} 答案配图单题",
        )
        q2 = ExamQuestion.objects.create(
            subject=self.subject,
            paper=self.paper,
            year=2026,
            question_type="CALCULATION",
            question_number="11",
            content=f"{MARK} 答案配图批量",
        )

        # 单题 Base64 写入 answer_image
        single = self._call(
            "django_set_question_answer",
            {
                "question_id": q1.id,
                "answer": "解：见演算图",
                "answer_image": _make_data_uri("JPEG"),
            },
        )
        self.assertFalse(single.is_error, single.content[0].text)
        sdata, _ = _tool_payload(single)
        self.assertIn("answer_image", sdata["updated_fields"])
        self.assertTrue(sdata["answer_image"].endswith(".jpg"))
        q1.refresh_from_db()
        self.assertTrue(Path(q1.answer_image.path).is_file())

        # 单题传 "" 清空配图
        cleared = self._call(
            "django_set_question_answer",
            {"question_id": q1.id, "answer_image": ""},
        )
        self.assertFalse(cleared.is_error, cleared.content[0].text)
        q1.refresh_from_db()
        self.assertFalse(bool(q1.answer_image.name))

        # 批量模式使用 upload:// 写入 answer_image
        mp_body, mp_ct = _build_multipart([("files", "ans11.png", _make_image_bytes("PNG"), "image/png")])
        _, _, raw = asyncio.run(
            _call_asgi(
                self.asgi_app,
                "POST",
                "/uploads",
                body=mp_body,
                headers={"Content-Type": mp_ct, "Authorization": f"Bearer {self.admin_token}"},
            )
        )
        ans_ref = json.loads(raw.decode("utf-8"))["uploaded"][0]["media_ref"]

        batch = self._call(
            "django_set_question_answer",
            {
                "subject": self.subject.name,
                "paper_category": self.category.name,
                "paper_sequence": "2026",
                "answers": [
                    {
                        "question_number": "11",
                        "answer": "批量答案",
                        "answer_image": ans_ref,
                    }
                ],
            },
        )
        self.assertFalse(batch.is_error, batch.content[0].text)
        q2.refresh_from_db()
        self.assertTrue(q2.answer_image.name.endswith(".png"))
        self.assertTrue(Path(q2.answer_image.path).is_file())

    def test_django_mutate_handles_images_across_all_models(self):
        # 1. ExamQuestion update：Base64 正确落盘，不再存成脏字符串
        q = ExamQuestion.objects.create(
            subject=self.subject,
            paper=self.paper,
            year=2026,
            question_type="SHORT_ANSWER",
            question_number="20",
            content=f"{MARK} mutate 补图真题",
        )
        upd_q = self._call(
            "django_mutate",
            {
                "action": "update",
                "model_name": "ExamQuestion",
                "id": q.id,
                "data": {
                    "raw_image": _make_data_uri("PNG"),
                    "diagram_image_path": _make_data_uri("JPEG"),
                    "answer_image": _make_data_uri("WEBP"),
                },
            },
        )
        self.assertFalse(upd_q.is_error, upd_q.content[0].text)
        uq_data, _ = _tool_payload(upd_q)
        self.assertIn("media_fields", uq_data)
        q.refresh_from_db()
        self.assertFalse(q.raw_image.name.startswith("data:image"))
        self.assertTrue(Path(q.raw_image.path).is_file())
        self.assertTrue(Path(q.image.path).is_file())
        self.assertTrue(Path(q.answer_image.path).is_file())

        # 传空字符串清空 raw_image
        clear_q = self._call(
            "django_mutate",
            {
                "action": "update",
                "model_name": "ExamQuestion",
                "id": q.id,
                "data": {"raw_image": ""},
            },
        )
        self.assertFalse(clear_q.is_error, clear_q.content[0].text)
        q.refresh_from_db()
        self.assertFalse(bool(q.raw_image.name))

        # 传非法路径报错回滚，不写入脏字符串
        bad_q = self._call(
            "django_mutate",
            {
                "action": "update",
                "model_name": "ExamQuestion",
                "id": q.id,
                "data": {"content": "不该被保存", "raw_image": "/nonexistent/local/not_exist.png"},
            },
        )
        self.assertTrue(bad_q.is_error)
        q.refresh_from_db()
        self.assertNotEqual(q.content, "不该被保存")
        self.assertFalse(bool(q.raw_image.name))

        # 2. SubjectSpark create & update（学员带图创建和更新学科笔记）
        spark_create = self._call(
            "django_mutate",
            {
                "action": "create",
                "model_name": "SubjectSpark",
                "data": {
                    "subject": self.subject.id,
                    "title": f"{MARK} 带草图笔记",
                    "content": "手绘热阻类比图",
                    "image": _make_data_uri("PNG"),
                },
            },
            token=self.student_token,
        )
        self.assertFalse(spark_create.is_error, spark_create.content[0].text)
        sp_data, _ = _tool_payload(spark_create)
        spark = SubjectSpark.objects.get(pk=sp_data["id"])
        self.assertTrue(spark.image.name.endswith(".png"))
        self.assertTrue(Path(spark.image.path).is_file())

        # 3. MistakeRecord update（学员用 Base64 给已有错题补图）
        m = MistakeRecord.objects.create(
            user=self.student,
            subject=self.subject,
            custom_content=f"{MARK} 无图错题待补图",
        )
        upd_m = self._call(
            "django_mutate",
            {
                "action": "update",
                "model_name": "MistakeRecord",
                "id": m.id,
                "data": {"custom_image": _make_data_uri("JPEG")},
            },
            token=self.student_token,
        )
        self.assertFalse(upd_m.is_error, upd_m.content[0].text)
        m.refresh_from_db()
        self.assertTrue(m.custom_image.name.endswith(".jpg"))
        self.assertTrue(Path(m.custom_image.path).is_file())
