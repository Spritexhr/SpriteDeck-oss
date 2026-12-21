# -*- coding: utf-8 -*-
"""回收站：物理删除可按原主键恢复，越权与写入型 ORM 求值都被拦住。"""
import asyncio
import base64
import json
import tempfile

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db.models.deletion import ProtectedError
from django.test import TransactionTestCase, override_settings

from apps.common.models import RecycleBatch
from apps.common.services.recycle_service import RecycleError, recycle_delete, restore_batch
from apps.curriculum.models import Chapter, KnowledgePoint, MindMap, Subject
from apps.mistakes.models import MistakeRecord, MistakeSource
from apps.questions.models import ExamQuestion
from mcp_server import create_mcp_server
from mcp_server.auth import auth_manager

User = get_user_model()

PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


class RecycleBinTests(TransactionTestCase):
    """MCP 工具在工作线程里访问数据库，不能包在 TestCase 的未提交事务里。"""
    def setUp(self):
        self.media_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.media_dir.cleanup)

        self.user_a = User.objects.create_user(username="recycle_a", password="Password123!")
        self.user_b = User.objects.create_user(username="recycle_b", password="Password123!")
        self.admin = User.objects.create_superuser(
            username="recycle_admin",
            password="AdminPassword123!",
            email="recycle@test.com",
        )
        delete_perm = Permission.objects.get(codename="delete_mistakerecord")
        self.user_a.user_permissions.add(delete_perm)
        self.user_b.user_permissions.add(delete_perm)

        _, _, self.token_a, _ = auth_manager.authenticate_credentials("recycle_a", "Password123!")
        _, _, self.token_b, _ = auth_manager.authenticate_credentials("recycle_b", "Password123!")
        _, _, self.token_admin, _ = auth_manager.authenticate_credentials("recycle_admin", "AdminPassword123!")

        self.subject = Subject.objects.create(name="回收站测试数学", code="recycle_math", order=1)
        self.chapter = Chapter.objects.create(subject=self.subject, name="第一章 极限", order=1)
        self.child_chapter = Chapter.objects.create(
            subject=self.subject,
            parent=self.chapter,
            name="第一节 数列",
            order=1,
        )
        self.kp = KnowledgePoint.objects.create(chapter=self.chapter, name="等价无穷小")
        self.source = MistakeSource.objects.create(
            user=self.user_a,
            name="李林880",
            subject=self.subject,
        )
        self.server = create_mcp_server()

    def _call(self, tool_name, **kwargs):
        tool = self.server._tool_manager.get_tool(tool_name)
        return asyncio.run(tool.fn(**kwargs))

    def _make_mistake(self, content, with_image=False):
        mistake = MistakeRecord.objects.create(
            user=self.user_a,
            subject=self.subject,
            source=self.source,
            custom_content=content,
            custom_answer="0",
        )
        mistake.knowledge_points.add(self.kp)
        if with_image:
            mistake.custom_image.save("recycle_note.png", ContentFile(PNG_BYTES), save=True)
        return mistake

    def test_restore_mistake_keeps_pk_content_and_image(self):
        """删一条错题后能在回收站看到，恢复后主键、题干、图片路径和考点都还在。"""
        with override_settings(MEDIA_ROOT=self.media_dir.name):
            content = r"计算 $\lim_{x \to 0} x$"
            mistake = self._make_mistake(content, with_image=True)
            image_name = mistake.custom_image.name
            original_pk = mistake.pk

            deleted = json.loads(self._call(
                "django_mutate",
                action="delete",
                model_name="MistakeRecord",
                id=original_pk,
                token=self.token_a,
            ))
            self.assertTrue(deleted["success"], deleted)
            self.assertFalse(MistakeRecord.objects.filter(pk=original_pk).exists())
            self.assertTrue(default_storage.exists(image_name))

            listed = json.loads(self._call("django_recycle_list", token=self.token_a))
            self.assertEqual(listed["total"], 1)
            row = listed["batches"][0]
            self.assertEqual(row["batch_id"], deleted["recycle_batch_id"])
            self.assertEqual(row["model"], "MistakeRecord")
            self.assertEqual(row["object_id"], original_pk)
            self.assertFalse(row["restored"])
            self.assertGreaterEqual(row["item_count"], 1)

            restored = json.loads(self._call(
                "django_recycle_restore",
                batch_id=deleted["recycle_batch_id"],
                token=self.token_a,
            ))
            self.assertTrue(restored["success"], restored)
            self.assertEqual(restored["warnings"], [])

            mistake = MistakeRecord.objects.get(pk=original_pk)
            self.assertEqual(mistake.custom_content, content)
            self.assertEqual(mistake.custom_image.name, image_name)
            self.assertEqual(list(mistake.knowledge_points.values_list("pk", flat=True)), [self.kp.pk])

    def test_restore_mistake_when_image_file_is_gone(self):
        """图片文件已经不在媒体库时，文本仍恢复，并在结果里说明文件缺失。"""
        with override_settings(MEDIA_ROOT=self.media_dir.name):
            content = "只有文字的错题"
            mistake = self._make_mistake(content, with_image=True)
            image_name = mistake.custom_image.name
            original_pk = mistake.pk
            batch = recycle_delete(mistake, self.user_a, "mcp_mutate")
            default_storage.delete(image_name)

            result = restore_batch(batch.pk, self.user_a)
            self.assertTrue(result["success"])
            self.assertTrue(any("媒体库" in text for text in result["warnings"]))

            mistake = MistakeRecord.objects.get(pk=original_pk)
            self.assertEqual(mistake.custom_content, content)
            self.assertFalse(mistake.custom_image)

    def test_chapter_cascade_restores_children_and_question_links(self):
        """删章节时，级联考点在同一批次里；恢复后父子关系、题目章节和考点关联都还在。"""
        question = ExamQuestion.objects.create(
            subject=self.subject,
            chapter=self.chapter,
            content="求数列极限",
            question_type="CALCULATION",
            question_number="1",
            year=2020,
        )
        question.knowledge_points.add(self.kp)
        chapter_pk = self.chapter.pk
        child_pk = self.child_chapter.pk
        kp_pk = self.kp.pk

        batch = recycle_delete(self.chapter, self.admin, "mcp_mutate")
        self.assertFalse(Chapter.objects.filter(pk__in=[chapter_pk, child_pk]).exists())
        self.assertFalse(KnowledgePoint.objects.filter(pk=kp_pk).exists())
        self.assertEqual(
            set(batch.items.filter(model_label="curriculum.Chapter").values_list("object_pk", flat=True)),
            {str(chapter_pk), str(child_pk)},
        )
        self.assertTrue(batch.items.filter(model_label="curriculum.KnowledgePoint", object_pk=str(kp_pk)).exists())

        question.refresh_from_db()
        self.assertIsNone(question.chapter_id)
        self.assertFalse(question.knowledge_points.exists())

        result = restore_batch(batch.pk, self.admin)
        self.assertTrue(result["success"], result)

        chapter = Chapter.objects.get(pk=chapter_pk)
        child = Chapter.objects.get(pk=child_pk)
        kp = KnowledgePoint.objects.get(pk=kp_pk)
        question.refresh_from_db()
        self.assertEqual(child.parent_id, chapter.pk)
        self.assertEqual(kp.chapter_id, chapter.pk)
        self.assertEqual(question.chapter_id, chapter.pk)
        self.assertTrue(question.knowledge_points.filter(pk=kp.pk).exists())

    def test_occupied_primary_key_blocks_restore(self):
        """原主键已被占用时整批不恢复，占用行保持原样。"""
        mistake = self._make_mistake("将被占用主键的错题")
        original_pk = mistake.pk
        batch = recycle_delete(mistake, self.user_a, "mcp_mutate")

        occupier = MistakeRecord(
            user=self.user_a,
            subject=self.subject,
            source=self.source,
            custom_content="占用中的新错题",
        )
        occupier.pk = original_pk
        occupier.save(force_insert=True)

        with self.assertRaises(RecycleError) as caught:
            restore_batch(batch.pk, self.user_a)
        self.assertIn("已被占用", str(caught.exception))

        occupier.refresh_from_db()
        self.assertEqual(occupier.custom_content, "占用中的新错题")
        self.assertEqual(MistakeRecord.objects.filter(pk=original_pk).count(), 1)
        batch.refresh_from_db()
        self.assertIsNone(batch.restored_at)

    def test_owner_does_not_see_batches_deleted_by_someone_else(self):
        """错题归属人不是操作者时，列表里看不到管理员删掉的批次。"""
        mistake = self._make_mistake("管理员删掉的个人错题")
        deleted = json.loads(self._call(
            "django_mutate",
            action="delete",
            model_name="MistakeRecord",
            id=mistake.pk,
            token=self.token_admin,
        ))
        self.assertTrue(deleted["success"], deleted)
        batch_id = deleted["recycle_batch_id"]

        owner_list = json.loads(self._call("django_recycle_list", token=self.token_a))
        self.assertFalse(any(row["batch_id"] == batch_id for row in owner_list["batches"]))

        admin_list = json.loads(self._call("django_recycle_list", token=self.token_admin))
        self.assertTrue(any(row["batch_id"] == batch_id for row in admin_list["batches"]))

        own = self._make_mistake("自己删掉的错题")
        own_deleted = json.loads(self._call(
            "django_mutate",
            action="delete",
            model_name="MistakeRecord",
            id=own.pk,
            token=self.token_a,
        ))
        self.assertTrue(own_deleted["success"], own_deleted)
        owner_list = json.loads(self._call("django_recycle_list", token=self.token_a))
        self.assertTrue(any(row["batch_id"] == own_deleted["recycle_batch_id"] for row in owner_list["batches"]))

    def test_restore_uses_the_same_visibility_as_list(self):
        """列表里看不见的批次，按 batch_id 恢复也必须失败，并且不把记录写回去。"""
        delete_perm = Permission.objects.get(codename="delete_mindmap")
        self.user_a.user_permissions.add(delete_perm)
        ok, _, self.token_a, _ = auth_manager.authenticate_credentials("recycle_a", "Password123!")
        self.assertTrue(ok)
        mind = MindMap.objects.create(
            user=self.user_a,
            subject=self.subject,
            title="导图17",
            structure_data={"data": {"text": "根"}},
        )
        deleted = json.loads(self._call(
            "django_mutate",
            action="delete",
            model_name="MindMap",
            id=mind.pk,
            token=self.token_admin,
        ))
        self.assertTrue(deleted["success"], deleted)
        batch_id = deleted["recycle_batch_id"]

        listed = json.loads(self._call("django_recycle_list", token=self.token_a))
        self.assertFalse(any(row["batch_id"] == batch_id for row in listed["batches"]))

        restored = json.loads(self._call(
            "django_recycle_restore",
            batch_id=batch_id,
            token=self.token_a,
        ))
        self.assertFalse(restored["success"])
        self.assertIn("只能恢复自己删除", restored["error"])
        self.assertFalse(MindMap.objects.filter(pk=mind.pk).exists())
        batch = RecycleBatch.objects.get(pk=batch_id)
        self.assertIsNone(batch.restored_at)

        own = MindMap.objects.create(
            user=self.user_a,
            subject=self.subject,
            title="自己删的导图",
            structure_data={"data": {"text": "自己的"}},
        )
        own_deleted = json.loads(self._call(
            "django_mutate",
            action="delete",
            model_name="MindMap",
            id=own.pk,
            token=self.token_a,
        ))
        self.assertTrue(own_deleted["success"], own_deleted)
        own_restored = json.loads(self._call(
            "django_recycle_restore",
            batch_id=own_deleted["recycle_batch_id"],
            token=self.token_a,
        ))
        self.assertTrue(own_restored["success"], own_restored)
        self.assertTrue(MindMap.objects.filter(pk=own.pk).exists())

    def test_other_user_cannot_list_or_restore(self):
        """学员看不到、也恢复不了别人的回收批次。"""
        mistake = self._make_mistake("只属于甲的错题")
        deleted = json.loads(self._call(
            "django_mutate",
            action="delete",
            model_name="MistakeRecord",
            id=mistake.pk,
            token=self.token_a,
        ))
        self.assertTrue(deleted["success"], deleted)
        batch_id = deleted["recycle_batch_id"]

        listed = json.loads(self._call("django_recycle_list", token=self.token_b))
        self.assertFalse(any(row["batch_id"] == batch_id for row in listed["batches"]))

        restored = json.loads(self._call(
            "django_recycle_restore",
            batch_id=batch_id,
            token=self.token_b,
        ))
        self.assertFalse(restored["success"])
        self.assertIn("无权", restored["error"])
        self.assertFalse(MistakeRecord.objects.filter(pk=mistake.pk).exists())

    def test_eval_orm_cannot_delete_even_when_read_only_is_false(self):
        """django_eval_orm 即使 read_only=False 也不能删除，记录留在原表。"""
        mistake = self._make_mistake("不能被 eval 删掉")
        result = self._call(
            "django_eval_orm",
            expression=f"MistakeRecord.objects.filter(pk={mistake.pk}).delete()",
            read_only=False,
            token=self.token_admin,
        )
        self.assertIn("禁止", result)
        self.assertTrue(MistakeRecord.objects.filter(pk=mistake.pk).exists())
        self.assertFalse(RecycleBatch.objects.filter(root_pk=str(mistake.pk)).exists())

        counted = self._call(
            "django_eval_orm",
            expression="MistakeRecord.objects.count()",
            read_only=False,
            token=self.token_admin,
        )
        self.assertNotIn("禁止", counted)
        self.assertIn("1", counted)

    def test_protected_source_delete_does_not_enter_recycle(self):
        """错题本下还有错题时删除失败，回收站不留下批次。"""
        source = MistakeSource.objects.create(user=self.user_a, name="不能删的题本", subject=self.subject)
        MistakeRecord.objects.create(
            user=self.user_a,
            subject=self.subject,
            source=source,
            custom_content="还在本里的错题",
        )
        with self.assertRaises(ProtectedError):
            recycle_delete(source, self.user_a, "web")
        self.assertEqual(RecycleBatch.objects.count(), 0)
        self.assertTrue(MistakeSource.objects.filter(pk=source.pk).exists())
