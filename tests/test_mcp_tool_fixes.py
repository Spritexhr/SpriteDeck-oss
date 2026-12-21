# -*- coding: utf-8 -*-
"""MCP 测试报告里的 7 项修复。数据都带 [MCP测试-可删]，不碰 4567–4604。"""
import asyncio
import json
import shutil
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.test import TransactionTestCase

from apps.common.services.group_service import assign_user_to_group, setup_all_groups
from apps.curriculum.models import Chapter, KnowledgePoint, Subject
from apps.questions.models import ExamPaper, ExamPaperCategory, ExamQuestion
from apps.questions.paper_assignment import MOCK_CATEGORY_NAME, MOCK_SEQUENCES
from apps.mistakes.models import MistakeRecord
from mcp_server import create_mcp_server
from mcp_server.auth import auth_manager


MARK = "[MCP测试-可删]"


def _payload(result):
    text = result.content[0].text
    if text.strip().startswith("{"):
        return json.loads(text), text
    return None, text


class McpToolFixTests(TransactionTestCase):
    def setUp(self):
        setup_all_groups()
        self.server = create_mcp_server()
        self.admin = User.objects.create_superuser(username=f"{MARK}管理员", password="mcp-admin-pw")
        self.caller = User.objects.create_user(username=f"{MARK}调用者", password="mcp-caller-pw")
        self.student = User.objects.create_user(username="demo_student", password="mcp-student-pw")
        assign_user_to_group(self.caller.username, "备考学员组")
        assign_user_to_group("demo_student", "备考学员组")
        ok, _, self.token, _ = auth_manager.authenticate_credentials(self.admin.username, "mcp-admin-pw")
        self.assertTrue(ok)
        ok, _, self.caller_token, _ = auth_manager.authenticate_credentials(self.caller.username, "mcp-caller-pw")
        self.assertTrue(ok)
        ok, _, self.student_token, _ = auth_manager.authenticate_credentials("demo_student", "mcp-student-pw")
        self.assertTrue(ok)
        self.subject = Subject.objects.create(name=f"{MARK}政治", code="mcp-del-politics")

    def tearDown(self):
        auth_manager.logout(self.token)
        auth_manager.logout(self.caller_token)
        auth_manager.logout(self.student_token)

    def _call(self, name, arguments):
        arguments = dict(arguments)
        arguments.setdefault("token", self.token)
        return asyncio.run(self.server.call_tool(name, arguments))

    def test_query_works_for_subject_and_paper_filter(self):
        category = ExamPaperCategory.objects.create(subject=self.subject, name=f"{MARK}真题")
        paper = ExamPaper.objects.create(category=category, sequence="2024")
        ExamQuestion.objects.create(
            subject=self.subject,
            paper=paper,
            year=2024,
            question_type="SINGLE",
            question_number="1",
            content=f"{MARK} 查询题干",
        )
        subject_result = self._call("django_query", {"model_name": "Subject", "limit": 20})
        self.assertFalse(subject_result.is_error, subject_result.content[0].text)
        data, text = _payload(subject_result)
        self.assertNotIn("Error executing tool django_query", text)
        self.assertTrue(any(row["name"] == self.subject.name for row in data["records"]))

        paper_result = self._call(
            "django_query",
            {
                "model_name": "ExamQuestion",
                "filters": {
                    "subject__name": self.subject.name,
                    "paper_category": category.name,
                    "paper_sequence": "2024",
                },
                "limit": 5,
            },
        )
        self.assertFalse(paper_result.is_error, paper_result.content[0].text)
        rows, text = _payload(paper_result)
        self.assertNotIn("Error executing tool django_query", text)
        self.assertEqual(rows["returned"], 1)
        self.assertEqual(rows["records"][0]["year"], 2024)
        self.assertEqual(rows["records"][0]["paper"]["id"], paper.id)

        student_result = asyncio.run(
            self.server.call_tool(
                "django_query",
                {"model_name": "ExamPaperCategory", "limit": 5, "token": self.student_token},
            )
        )
        self.assertFalse(student_result.is_error, student_result.content[0].text)

    def test_intake_creates_mock_sets_two_through_eight(self):
        before_subjects = Subject.objects.count()
        missing = self._call(
            "django_intake_exam_paper",
            {
                "subject": f"{MARK}不存在的科目",
                "year": 2027,
                "paper_category": "政治真题",
                "paper_sequence": "2027",
                "questions": [{"question_number": "1", "question_type": "SINGLE", "content": "不会写入"}],
            },
        )
        self.assertTrue(missing.is_error)
        data, _text = _payload(missing)
        self.assertIn("不存在", data["error"])
        self.assertNotIn("政治真题的卷次是年份", data["error"])
        self.assertEqual(Subject.objects.count(), before_subjects)

        chapter_name = f"{MARK}马原"
        Chapter.objects.create(subject=self.subject, name=chapter_name)
        created_ids = []
        for index, sequence in enumerate(MOCK_SEQUENCES[1:], start=2):
            question_type = "SINGLE" if index % 2 == 0 else "MULTIPLE"
            result = self._call(
                "django_intake_exam_paper",
                {
                    "subject": self.subject.name,
                    "year": 2027,
                    "paper_category": MOCK_CATEGORY_NAME,
                    "paper_sequence": sequence,
                    "questions": [
                        {
                            "question_number": "1",
                            "question_type": question_type,
                            "content": f"{MARK} {sequence} 题干",
                            "chapter": chapter_name,
                            "year": 2027,
                        }
                    ],
                },
            )
            self.assertFalse(result.is_error, result.content[0].text)
            payload, _text = _payload(result)
            self.assertGreaterEqual(payload["created_count"], 1)
            created_ids.extend(payload["created_ids"])

        self.assertEqual(len(created_ids), 7)
        self.assertFalse(any(4567 <= pk <= 4604 for pk in created_ids))
        papers = ExamPaper.objects.filter(category__subject=self.subject, category__name=MOCK_CATEGORY_NAME)
        self.assertEqual(set(papers.values_list("sequence", flat=True)), set(MOCK_SEQUENCES[1:]))
        questions = ExamQuestion.objects.filter(id__in=created_ids)
        self.assertEqual(questions.count(), 7)
        self.assertTrue(all(item.chapter.name == chapter_name for item in questions))
        self.assertTrue(Chapter.objects.filter(subject=self.subject, name=chapter_name).exists())
        self.assertEqual(set(questions.values_list("question_type", flat=True)), {"SINGLE", "MULTIPLE"})

    def test_set_answer_accepts_paper_or_question_id(self):
        tool = self.server._tool_manager.get_tool("django_set_question_answer")
        props = tool.parameters["properties"]
        self.assertIn("paper_category", props)
        self.assertIn("paper_sequence", props)
        self.assertIn("paper_category", tool.description)
        self.assertTrue(props["paper_category"].get("description"))
        self.assertTrue(props["paper_sequence"].get("description"))

        category = ExamPaperCategory.objects.create(subject=self.subject, name=f"{MARK}真题")
        paper = ExamPaper.objects.create(category=category, sequence="2025")
        by_id = ExamQuestion.objects.create(
            subject=self.subject,
            paper=paper,
            year=2025,
            question_type="SINGLE",
            question_number="1",
            content=f"{MARK} 按编号",
        )
        by_paper = ExamQuestion.objects.create(
            subject=self.subject,
            paper=paper,
            year=2025,
            question_type="SINGLE",
            question_number="2",
            content=f"{MARK} 按试卷",
        )
        only_id = self._call(
            "django_set_question_answer",
            {"question_id": by_id.id, "answer": "编号答案"},
        )
        self.assertFalse(only_id.is_error, only_id.content[0].text)
        by_id.refresh_from_db()
        self.assertEqual(by_id.answer, "编号答案")

        year_only = self._call(
            "django_set_question_answer",
            {"subject": self.subject.name, "year": 2025, "question_number": "2", "answer": "不该写入"},
        )
        self.assertTrue(year_only.is_error)
        data, _text = _payload(year_only)
        self.assertIn("paper_category", data["error"])
        self.assertIn(category.name, data["error"])
        by_paper.refresh_from_db()
        self.assertFalse(by_paper.answer)

        located = self._call(
            "django_set_question_answer",
            {
                "subject": self.subject.name,
                "paper_category": category.name,
                "paper_sequence": "2025",
                "question_number": "2",
                "answer": "试卷答案",
            },
        )
        self.assertFalse(located.is_error, located.content[0].text)
        by_paper.refresh_from_db()
        self.assertEqual(by_paper.answer, "试卷答案")

    def test_intake_mistake_keeps_caller_content_and_rejects_empty(self):
        tool = self.server._tool_manager.get_tool("django_intake_mistake")
        self.assertIn("content", tool.description)
        self.assertIn("source", tool.description)
        before = MistakeRecord.objects.count()
        empty = asyncio.run(
            self.server.call_tool(
                "django_intake_mistake",
                {"payload": {}, "token": self.caller_token},
            )
        )
        self.assertTrue(empty.is_error)
        self.assertEqual(MistakeRecord.objects.count(), before)

        stem = f"{MARK} 这道错题的题干"
        saved = asyncio.run(
            self.server.call_tool(
                "django_intake_mistake",
                {
                    "payload": {
                        "content": stem,
                        "subject_name": self.subject.name,
                        "dual_write_exam": False,
                    },
                    "dual_write_exam": False,
                    "token": self.caller_token,
                },
            )
        )
        self.assertFalse(saved.is_error, saved.content[0].text)
        data, _text = _payload(saved)
        mistake = MistakeRecord.objects.get(id=data["mistake_id"])
        self.assertEqual(mistake.custom_content, stem)
        self.assertNotIn("【】", data["message"])
        self.assertEqual(mistake.user_id, self.caller.id)
        self.assertNotEqual(mistake.user_id, self.student.id)
        self.assertIsNone(mistake.source_id)
        self.assertEqual(mistake.source_category, "")

    def test_mindmap_update_keeps_text_for_system_id(self):
        listed = self._call("django_mindmap_get", {})
        self.assertFalse(listed.is_error, listed.content[0].text)
        listing, _text = _payload(listed)
        system_id = next(item["id"] for item in listing["system_maps"] if item["subject_id"] == self.subject.id)
        self.assertTrue(system_id.startswith("system-"))

        updated = self._call(
            "django_mindmap_manage",
            {
                "action": "update",
                "map_id": system_id,
                "structure_data": {
                    "text": f"{MARK} 根节点",
                    "children": [{"text": f"{MARK} 子节点", "children": []}],
                },
            },
        )
        self.assertFalse(updated.is_error, updated.content[0].text)
        saved, _text = _payload(updated)
        self.assertTrue(saved["success"])
        self.assertEqual(saved["id"], system_id)

        detail = self._call("django_mindmap_get", {"map_id": system_id, "compact": True})
        self.assertFalse(detail.is_error, detail.content[0].text)
        body, _text = _payload(detail)
        self.assertEqual(body["root"]["text"], f"{MARK} 根节点")
        self.assertEqual(body["root"]["children"][0]["text"], f"{MARK} 子节点")

        rejected = self._call(
            "django_mindmap_manage",
            {
                "action": "update",
                "map_id": system_id,
                "structure_data": {"text": "", "children": [{"text": "丢了", "children": []}]},
            },
        )
        self.assertTrue(rejected.is_error)
        again, _text = _payload(self._call("django_mindmap_get", {"map_id": system_id}))
        self.assertEqual(again["root"]["text"], f"{MARK} 根节点")

    def test_map_id_schema_accepts_system_string(self):
        for name in ("django_mindmap_manage", "django_mindmap_get"):
            tool = self.server._tool_manager.get_tool(name)
            schema = tool.parameters["properties"]["map_id"]
            blob = json.dumps(schema, ensure_ascii=False)
            self.assertIn('"type": "string"', blob)
            self.assertIn("system-4", schema.get("description", ""))
            self.assertNotEqual(schema.get("type"), "integer")

    def test_node_mistakes_match_system_map_counts(self):
        chapter = Chapter.objects.create(subject=self.subject, name=f"{MARK}章", order=1)
        section = Chapter.objects.create(
            subject=self.subject, parent=chapter, name=f"{MARK}节", order=1
        )
        point = KnowledgePoint.objects.create(chapter=section, name=f"{MARK}考点")
        for index in range(2):
            mistake = MistakeRecord.objects.create(
                user=self.caller,
                subject=self.subject,
                custom_content=f"{MARK} 考点错题 {index}",
            )
            mistake.knowledge_points.add(point)
        for index in range(2):
            question = ExamQuestion.objects.create(
                subject=self.subject,
                chapter=section,
                year=2024,
                question_type="SINGLE",
                question_number=str(index + 1),
                content=f"{MARK} 节上的题 {index}",
            )
            MistakeRecord.objects.create(
                user=self.caller,
                subject=self.subject,
                question=question,
                custom_content=f"{MARK} 章节错题 {index}",
            )
        outsider = MistakeRecord.objects.create(
            user=self.student,
            subject=self.subject,
            custom_content=f"{MARK} 别人的错题",
        )
        outsider.knowledge_points.add(point)

        system_id = f"system-{self.subject.id}"
        detail = self._call(
            "django_mindmap_get",
            {"map_id": system_id, "compact": True, "token": self.caller_token},
        )
        self.assertFalse(detail.is_error, detail.content[0].text)
        body, _text = _payload(detail)

        def find_uid(node, uid):
            if not isinstance(node, dict):
                return None
            if node.get("uid") == uid:
                return node
            for child in node.get("children") or []:
                found = find_uid(child, uid)
                if found:
                    return found
            return None

        section_node = find_uid(body["root"], f"sch-{section.id}")
        point_node = find_uid(body["root"], f"kp-{point.id}")
        self.assertEqual(section_node["mistakes"]["total"], 4)
        self.assertEqual(point_node["mistakes"]["total"], 2)

        listed = self._call(
            "django_mindmap_manage",
            {
                "action": "node_mistakes",
                "map_id": system_id,
                "node_id": f"sch-{section.id}",
                "token": self.caller_token,
            },
        )
        self.assertFalse(listed.is_error, listed.content[0].text)
        payload, text = _payload(listed)
        self.assertNotIn("Error executing tool", text)
        self.assertEqual(payload["total"], 4)
        self.assertEqual(len(payload["mistakes"]), 4)

        typed = self._call(
            "django_mindmap_manage",
            {
                "action": "node_mistakes",
                "map_id": system_id,
                "node_id": f"kp-{point.id}",
                "node_type": "knowledge_point",
                "token": self.caller_token,
            },
        )
        self.assertFalse(typed.is_error, typed.content[0].text)
        point_payload, text = _payload(typed)
        self.assertNotIn("Error executing tool", text)
        self.assertEqual(point_payload["total"], 2)

    def test_intake_keeps_choice_types_chapter_and_created_ids(self):
        existing = Chapter.objects.create(
            subject=self.subject, parent=None, name=f"{MARK}已有章", order=1
        )
        first_section = Chapter.objects.create(
            subject=self.subject, parent=existing, name=f"{MARK}第一个小节", order=1
        )
        target = Chapter.objects.create(
            subject=self.subject, parent=existing, name=f"{MARK}目标章节", order=2
        )
        category = ExamPaperCategory.objects.create(subject=self.subject, name=f"{MARK}章节卷")
        common = {
            "subject": self.subject.name,
            "year": 2027,
            "paper_category": category.name,
            "paper_sequence": "第一套",
        }
        named = self._call(
            "django_intake_exam_paper",
            {
                **common,
                "questions": [{
                    "question_number": "1",
                    "question_type": "SINGLE",
                    "content": f"{MARK} 单选",
                    "chapter_name": target.name,
                }],
            },
        )
        self.assertFalse(named.is_error, named.content[0].text)
        named_payload, _text = _payload(named)
        question = ExamQuestion.objects.get(pk=named_payload["created_ids"][0])
        self.assertEqual(question.question_type, "SINGLE")
        self.assertEqual(question.chapter_id, target.id)
        self.assertNotEqual(question.chapter_id, first_section.id)

        by_id = self._call(
            "django_intake_exam_paper",
            {
                **common,
                "paper_sequence": "第二套",
                "questions": [{
                    "question_number": "1",
                    "question_type": "MULTIPLE",
                    "content": f"{MARK} 多选",
                    "chapter": target.id,
                }],
            },
        )
        self.assertFalse(by_id.is_error, by_id.content[0].text)
        by_id_payload, _text = _payload(by_id)
        multiple = ExamQuestion.objects.get(pk=by_id_payload["created_ids"][0])
        self.assertEqual(multiple.question_type, "MULTIPLE")
        self.assertEqual(multiple.chapter_id, target.id)

        again = self._call(
            "django_intake_exam_paper",
            {
                **common,
                "paper_sequence": "第二套",
                "questions": [{
                    "question_number": "1",
                    "question_type": "MULTIPLE",
                    "content": f"{MARK} 多选已更新",
                    "chapter": target.id,
                }],
            },
        )
        self.assertFalse(again.is_error, again.content[0].text)
        again_payload, _text = _payload(again)
        self.assertEqual(again_payload["created_ids"], [])
        self.assertGreaterEqual(again_payload["updated_count"], 1)
        multiple.refresh_from_db()
        self.assertEqual(multiple.content, f"{MARK} 多选已更新")
        self.assertEqual(multiple.question_type, "MULTIPLE")

    def test_missing_chapter_does_not_create_or_write(self):
        existing = Chapter.objects.create(subject=self.subject, name=f"{MARK}已有章节")
        missing_name = f"{MARK}不存在的章节"
        before_questions = ExamQuestion.objects.count()
        before_chapters = Chapter.objects.filter(subject=self.subject).count()
        category = ExamPaperCategory.objects.create(subject=self.subject, name=f"{MARK}缺章卷")
        rejected = self._call(
            "django_intake_exam_paper",
            {
                "subject": self.subject.name,
                "year": 2027,
                "paper_category": category.name,
                "paper_sequence": "第一套",
                "questions": [
                    {
                        "question_number": "1",
                        "question_type": "SINGLE",
                        "content": f"{MARK} 不该写入的题",
                        "chapter_name": missing_name,
                    },
                    {
                        "question_number": "2",
                        "question_type": "SINGLE",
                        "content": f"{MARK} 同批也不该写入",
                        "chapter": existing.id,
                    },
                ],
            },
        )
        self.assertTrue(rejected.is_error)
        data, _text = _payload(rejected)
        self.assertIn(missing_name, data["error"])
        self.assertIn(f"{existing.id} {existing.name}", data["error"])
        self.assertIn("章节 id", data["error"])
        self.assertIn("create_missing_chapter", data["error"])
        self.assertIn("没有写入", data["error"])
        self.assertEqual(ExamQuestion.objects.count(), before_questions)
        self.assertEqual(Chapter.objects.filter(subject=self.subject).count(), before_chapters)
        self.assertFalse(Chapter.objects.filter(subject=self.subject, name=missing_name).exists())

        by_id = self._call(
            "django_intake_exam_paper",
            {
                "subject": self.subject.name,
                "year": 2027,
                "paper_category": category.name,
                "paper_sequence": "第一套",
                "questions": [{
                    "question_number": "1",
                    "question_type": "SINGLE",
                    "content": f"{MARK} 错误主键",
                    "chapter": 999999,
                }],
            },
        )
        self.assertTrue(by_id.is_error)
        id_data, _text = _payload(by_id)
        self.assertIn("999999", id_data["error"])
        self.assertEqual(ExamQuestion.objects.count(), before_questions)

        created = self._call(
            "django_intake_exam_paper",
            {
                "subject": self.subject.name,
                "year": 2027,
                "paper_category": category.name,
                "paper_sequence": "第一套",
                "create_missing_chapter": True,
                "questions": [{
                    "question_number": "1",
                    "question_type": "SINGLE",
                    "content": f"{MARK} 显式新建章节",
                    "chapter": missing_name,
                }],
            },
        )
        self.assertFalse(created.is_error, created.content[0].text)
        created_payload, _text = _payload(created)
        new_chapter = Chapter.objects.get(subject=self.subject, name=missing_name)
        self.assertEqual(created_payload["created_chapter_ids"], [new_chapter.id])
        self.assertIsNone(new_chapter.parent_id)
        question = ExamQuestion.objects.get(pk=created_payload["created_ids"][0])
        self.assertEqual(question.chapter_id, new_chapter.id)

    def test_intake_schema_documents_create_missing_chapter(self):
        tool = self.server._tool_manager.get_tool("django_intake_exam_paper")
        prop = tool.parameters["properties"]["create_missing_chapter"]
        self.assertEqual(prop.get("type"), "boolean")
        self.assertIs(prop.get("default"), False)
        self.assertIn("created_chapter_ids", prop.get("description") or "")
        self.assertIn("false", (prop.get("description") or "").lower())
        self.assertNotIn("create_missing_chapter", tool.parameters.get("required") or [])
        self.assertIn("create_missing_chapter", tool.description)
        self.assertIn("created_chapter_ids", tool.description)
        self.assertIn("默认 false", tool.description)

    def test_missing_chapter_returns_closest_candidates_only(self):
        parent = Chapter.objects.create(subject=self.subject, name=f"{MARK}马原")
        close = Chapter.objects.create(subject=self.subject, parent=parent, name=f"{MARK}导论相近")
        for index in range(11):
            Chapter.objects.create(subject=self.subject, name=f"无关甲{index:02d}zzz")
        distant = Chapter.objects.create(subject=self.subject, name="绝不该出现的远章")
        category = ExamPaperCategory.objects.create(subject=self.subject, name=f"{MARK}候选卷")
        before_questions = ExamQuestion.objects.count()
        before_chapters = Chapter.objects.filter(subject=self.subject).count()

        def candidates_of(error):
            body = error.split("相近候选：", 1)[1].split("。", 1)[0]
            return [part.strip() for part in body.split("；") if part.strip()]

        rejected = self._call(
            "django_intake_exam_paper",
            {
                "subject": self.subject.name,
                "year": 2027,
                "paper_category": category.name,
                "paper_sequence": "第一套",
                "questions": [{
                    "question_number": "1",
                    "question_type": "SINGLE",
                    "content": f"{MARK} 缺章不落库",
                    "chapter_name": f"{MARK}导论相近稿",
                }],
            },
        )
        self.assertTrue(rejected.is_error)
        data, _text = _payload(rejected)
        found = candidates_of(data["error"])
        self.assertGreaterEqual(len(found), 5)
        self.assertLessEqual(len(found), 10)
        self.assertIn(f"{close.id} {parent.name} / {close.name}", found)
        self.assertNotIn(distant.name, data["error"])
        self.assertIn("章节 id", data["error"])
        self.assertIn("create_missing_chapter=true", data["error"])
        self.assertEqual(ExamQuestion.objects.count(), before_questions)
        self.assertEqual(Chapter.objects.filter(subject=self.subject).count(), before_chapters)

        by_id = self._call(
            "django_intake_exam_paper",
            {
                "subject": self.subject.name,
                "year": 2027,
                "paper_category": category.name,
                "paper_sequence": "第一套",
                "questions": [{
                    "question_number": "1",
                    "question_type": "SINGLE",
                    "content": f"{MARK} 错误主键不落库",
                    "chapter": 999999,
                }],
            },
        )
        self.assertTrue(by_id.is_error)
        id_data, _text = _payload(by_id)
        id_found = candidates_of(id_data["error"])
        self.assertGreaterEqual(len(id_found), 5)
        self.assertLessEqual(len(id_found), 10)
        self.assertTrue(any(line.startswith(f"{distant.id} ") for line in id_found))
        self.assertFalse(any(line.startswith(f"{parent.id} ") for line in id_found))
        self.assertEqual(ExamQuestion.objects.count(), before_questions)

    def test_intake_mistake_saves_custom_answer_without_empty_brackets(self):
        saved = self._call(
            "django_intake_mistake",
            {
                "payload": {
                    "content": f"{MARK} 带答案的错题",
                    "subject_name": self.subject.name,
                    "custom_answer": f"{MARK} 标准答案",
                    "dual_write_exam": False,
                },
                "dual_write_exam": False,
                "token": self.caller_token,
            },
        )
        self.assertFalse(saved.is_error, saved.content[0].text)
        data, _text = _payload(saved)
        self.assertNotIn("【】", data["message"])
        mistake = MistakeRecord.objects.get(id=data["mistake_id"])
        self.assertEqual(mistake.custom_answer, f"{MARK} 标准答案")

    def test_student_can_view_papers_but_not_change_them(self):
        self.student.refresh_from_db()
        self.assertTrue(self.student.has_perm("questions.view_exampaper"))
        self.assertTrue(self.student.has_perm("questions.view_exampapercategory"))
        self.assertFalse(self.student.has_perm("questions.change_exampaper"))
        self.assertFalse(self.student.has_perm("questions.add_exampaper"))
        self.assertFalse(self.student.has_perm("questions.change_exampapercategory"))
        self.assertFalse(self.student.has_perm("questions.delete_exampapercategory"))
