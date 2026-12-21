# -*- coding: utf-8 -*-
"""思维导图裸公式质检与 MCP django_check_quality(MindMap) 回归测试"""
import asyncio
import json

from django.contrib.auth.models import User
from django.test import TransactionTestCase

from apps.common.services.group_service import assign_user_to_group, setup_all_groups
from apps.curriculum.models import MindMap, Subject
from mcp_server import create_mcp_server
from mcp_server.auth import auth_manager
from mcp_server.utils.validators import (
    detect_bare_formula_issues,
    inspect_mindmap_latex_quality,
)


class MindMapLatexQualityTestCase(TransactionTestCase):
    """验证思维导图裸写公式检测器与 MCP 质量检查闭环"""

    def setUp(self):
        setup_all_groups()
        self.server = create_mcp_server()
        self.student = User.objects.create_user(username="mm_quality_student", password="TestPassword123!")
        self.other = User.objects.create_user(username="mm_quality_other", password="TestPassword123!")
        assign_user_to_group(self.student.username, "备考学员组")
        assign_user_to_group(self.other.username, "备考学员组")

        ok, _, self.student_token, _ = auth_manager.authenticate_credentials(
            self.student.username, "TestPassword123!"
        )
        self.assertTrue(ok)
        ok, _, self.other_token, _ = auth_manager.authenticate_credentials(
            self.other.username, "TestPassword123!"
        )
        self.assertTrue(ok)

        self.subject = Subject.objects.create(name="化工原理质检", code="chem-quality")

    def tearDown(self):
        auth_manager.logout(self.student_token)
        auth_manager.logout(self.other_token)

    def _call(self, name, arguments, token=None):
        payload = dict(arguments)
        payload["token"] = token or self.student_token
        result = asyncio.run(self.server.call_tool(name, payload))
        return json.loads(result.content[0].text)

    def test_detect_bare_formula_issues_accuracy_and_no_false_positives(self):
        """能精准抓出裸上下标/裸方程，同时不误报标准 LaTeX 与普通文本"""
        bare_cases = [
            "多层平壁热通量公式：q = Δt_总 / Σ(b_i / λ_i) = Δt_i / (b_i / λ_i)",
            "圆筒壁线热通量公式：q_L = 2π (t_1 - t_2) / Σ[ (1/λ_i) ln(r_{i+1}/r_i) ]",
            "机理本质：圆筒壁导热热阻 R_L ∝ (1/λ) ln(r_外/r_内)",
            "判据公式：临界外径 d_cr = 2λ / α_o",
            "斜率绝对值 |dt/dx| = q/λ",
        ]
        for text in bare_cases:
            issues = detect_bare_formula_issues(text)
            self.assertTrue(len(issues) > 0, f"应检出裸公式: {text}")

        clean_cases = [
            "金属 > 非金属固体 > 液体 > 气体",
            "字段 custom_block 与 mistake_ids",
            "参考网址 https://example.com/a_b/c",
            "多层平壁热通量公式：\n$$q = \\frac{\\Delta t_{\\text{总}}}{\\sum (b_i / \\lambda_i)}$$",
            "判据公式：临界外径\n$$d_{\\mathrm{cr}} = \\frac{2\\lambda}{\\alpha_o}$$\n（其中 $\\lambda$ 为导热系数）",
        ]
        for text in clean_cases:
            issues = detect_bare_formula_issues(text)
            self.assertEqual(issues, [], f"不应误报: {text} -> {issues}")

    def test_mcp_check_quality_for_mindmap_warn_pass_and_isolation(self):
        """MCP django_check_quality 应支持 MindMap 全树质检并严格遵守多用户隔离"""
        bare_map = MindMap.objects.create(
            user=self.student,
            subject=self.subject,
            title="传热过程裸公式导图",
            structure_data={
                "data": {"text": "传热过程总览", "uid": "root"},
                "children": [
                    {
                        "data": {
                            "uid": "n-flat",
                            "text": "多层平壁热通量公式：q = Δt_总 / Σ(b_i / λ_i)",
                        },
                        "children": [],
                    },
                    {
                        "data": {
                            "uid": "n-unclosed",
                            "text": "未闭合公式 $q = \\frac{Q}{A}",
                        },
                        "children": [],
                    },
                ],
            },
        )
        clean_map = MindMap.objects.create(
            user=self.student,
            subject=self.subject,
            title="传热过程规范 LaTeX 导图",
            structure_data={
                "data": {"text": "传热过程总览", "uid": "root"},
                "children": [
                    {
                        "data": {
                            "uid": "n-ok",
                            "text": "判据公式：临界外径\n$$d_{\\mathrm{cr}} = \\frac{2\\lambda}{\\alpha_o}$$",
                        },
                        "children": [],
                    }
                ],
            },
        )

        # 1. 裸公式 + 未闭合 $ 导图返回 WARN 且精准指出节点 uid
        warn_res = self._call("django_check_quality", {"model_name": "MindMap", "id": bare_map.id})
        self.assertEqual(warn_res["status"], "WARN")
        self.assertEqual(warn_res["nodes_affected"], 2)
        uids = {item["uid"] for item in warn_res["node_issues"]}
        self.assertEqual(uids, {"n-flat", "n-unclosed"})
        self.assertIn("django_mindmap_manage", warn_res["suggestion"])

        # 2. 规范 LaTeX 导图返回 PASS
        pass_res = self._call("django_check_quality", {"model_name": "MindMap", "id": clean_map.id})
        self.assertEqual(pass_res["status"], "PASS")
        self.assertEqual(inspect_mindmap_latex_quality(clean_map.structure_data), [])

        # 3. 越权拦截：其他学员无法质检他人私有导图
        denied_res = self._call(
            "django_check_quality",
            {"model_name": "MindMap", "id": bare_map.id},
            token=self.other_token,
        )
        self.assertEqual(denied_res.get("error_type"), "PERMISSION_DENIED")
