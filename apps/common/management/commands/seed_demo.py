# -*- coding: utf-8 -*-
"""
脱敏原创示例数据初始化命令 (seed_demo)

仅生成 1 个原创示例科目、少量章节与考点、5 道完全自编的数学/工科示例题
（含标准 LaTeX 公式）、1 条思维导图和 2 条示例错题，绝对不包含任何真实真题或教辅题。

用法：
  python manage.py seed_demo
  python manage.py seed_demo --username owner
  python manage.py seed_demo --reset
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import models, transaction

from apps.cartridges.models import (
    Cartridge,
    CartridgeRecipeItem,
    CartridgeRelease,
    UserCartridgeInstall,
)
from apps.cartridges.services.publish_service import publish_cartridge_release
from apps.common.services.single_user_service import get_owner_user
from apps.curriculum.models import (
    Chapter,
    KnowledgePoint,
    MindMap,
    Subject,
    SubjectQuestionType,
)
from apps.mistakes.models import MistakeRecord, MistakeSource
from apps.questions.models import ExamPaper, ExamPaperCategory, ExamQuestion
from apps.sparks.models import SubjectSpark

DEMO_SUBJECT_CODE = "demo-eng-math"
DEMO_SUBJECT_NAME = "工程数学基础（示例）"
DEMO_PAPER_CATEGORY_NAME = "原创教学示例卷"
DEMO_PAPER_SEQUENCE = "示例卷一"
DEMO_MISTAKE_SOURCE_CODE = "demo-mistakes"
DEMO_MISTAKE_SOURCE_NAME = "原创示例错题本"
DEMO_MINDMAP_TITLE = "工程数学基础（示例）：核心公式与错题联动导图"
DEMO_SPARK_TITLE = "工程数学基础（示例）：泰勒展开与传热建模避坑手记"
DEMO_CARTRIDGE_TITLE = "工程数学基础（示例）· 原创示范卡带"
DEMO_QUESTION_SOURCE = "轻灵题库 SpriteDeck 原创示例题"


def _resolve_target_owner(username: str):
    """解析示例数据归属用户；不自动创建弱口令账号。"""
    User = get_user_model()
    clean_username = (username or "").strip()
    if clean_username:
        user = User.objects.filter(username=clean_username).first()
        if user is None:
            raise CommandError(
                f"未找到用户 '{clean_username}'。请先创建该账号，或省略 --username 使用默认所有者账号。"
            )
        return user

    owner = get_owner_user()
    if owner is None:
        raise CommandError(
            "当前数据库尚未初始化任何账号，请先完成唯一账号创建后再运行 seed_demo：\n"
            "  方式 1：打开 Web 页面 /login 完成首次初始化向导；\n"
            "  方式 2：python manage.py init_single_user --username owner --password '<YourStrongPassword>'"
        )
    return owner


def _reset_demo_data() -> None:
    """按外键安全顺序清理示例数据，不影响用户的其他真实科目、笔记、卡带或错题本。"""
    demo_subject = Subject.objects.filter(code=DEMO_SUBJECT_CODE).first()
    demo_sources = MistakeSource.objects.filter(code=DEMO_MISTAKE_SOURCE_CODE)

    # 先清理示例卡带及其槽位/版本/配方
    demo_cartridges = Cartridge.objects.filter(
        models.Q(title=DEMO_CARTRIDGE_TITLE) | models.Q(subject_tag=DEMO_SUBJECT_CODE)
    )
    if demo_cartridges.exists():
        UserCartridgeInstall.objects.filter(cartridge__in=demo_cartridges).delete()
        demo_cartridges.update(latest_release=None)
        CartridgeRelease.objects.filter(cartridge__in=demo_cartridges).delete()
        CartridgeRecipeItem.objects.filter(cartridge__in=demo_cartridges).delete()
        demo_cartridges.delete()

    # 清理示例学科笔记
    SubjectSpark.objects.filter(title=DEMO_SPARK_TITLE).delete()
    if demo_subject is not None:
        SubjectSpark.objects.filter(subject=demo_subject).delete()

    # 先删 MistakeRecord（因 MistakeRecord.source 为 PROTECT 且 MistakeSource.delete() 有硬保护）
    MistakeRecord.objects.filter(source__in=demo_sources).delete()
    if demo_subject is not None:
        MistakeRecord.objects.filter(question__subject=demo_subject).delete()

    demo_sources.delete()
    MindMap.objects.filter(title=DEMO_MINDMAP_TITLE).delete()

    if demo_subject is not None:
        MindMap.objects.filter(subject=demo_subject).delete()
        ExamQuestion.objects.filter(subject=demo_subject).delete()
        ExamPaper.objects.filter(category__subject=demo_subject).delete()
        ExamPaperCategory.objects.filter(subject=demo_subject).delete()
        demo_subject.delete()


def _build_demo_mindmap_tree(kps: dict[str, KnowledgePoint], m1: MistakeRecord, m2: MistakeRecord) -> dict:
    """构建符合 LaTeX 规范的 4 分支原创示例思维导图树。"""
    return {
        "data": {
            "text": "工程数学基础（示例）：核心公式与错题联动导图",
            "uid": "demo-root",
            "node_type": "custom_root",
            "expand": True,
            "tag": ["原创示例", "公式联动"],
        },
        "children": [
            {
                "data": {
                    "text": "壹、微积分与极限分析",
                    "uid": "demo-branch-calc",
                    "node_type": "custom_block",
                    "expand": True,
                    "tag": ["核心基础"],
                },
                "children": [
                    {
                        "data": {
                            "text": (
                                "泰勒展开与高阶无穷小：\n"
                                r"$$\mathrm{e}^{u} = 1 + u + \frac{u^2}{2!} + o(u^2)$$"
                            ),
                            "uid": "demo-kp-taylor",
                            "node_type": "knowledge_point",
                            "db_id": kps["taylor"].id,
                            "mistake_ids": [m1.id],
                            "expand": True,
                            "tag": ["示例考点", "⭐5"],
                        },
                        "children": [],
                    },
                    {
                        "data": {
                            "text": (
                                "对称区间奇函数积分性质与分部积分：\n"
                                r"$$\int_{-a}^{a} g(x)\,\mathrm{d}x = 0 \quad (g(-x) = -g(x))$$"
                            ),
                            "uid": "demo-kp-integral",
                            "node_type": "knowledge_point",
                            "db_id": kps["integral"].id,
                            "mistake_ids": [],
                            "expand": True,
                            "tag": ["示例考点", "⭐4"],
                        },
                        "children": [],
                    },
                ],
            },
            {
                "data": {
                    "text": "贰、线性代数与特征分析",
                    "uid": "demo-branch-linalg",
                    "node_type": "custom_block",
                    "expand": True,
                    "tag": ["结构分析"],
                },
                "children": [
                    {
                        "data": {
                            "text": (
                                "实对称矩阵特征值速查：\n"
                                r"$$\sum \lambda_i = \operatorname{tr}(A), \quad \prod \lambda_i = \det(A)$$"
                            ),
                            "uid": "demo-kp-eigen",
                            "node_type": "knowledge_point",
                            "db_id": kps["eigen"].id,
                            "mistake_ids": [],
                            "expand": True,
                            "tag": ["示例考点", "⭐5"],
                        },
                        "children": [],
                    },
                    {
                        "data": {
                            "text": (
                                "实矩阵同解与秩等式：\n"
                                r"$$A^{\mathrm{T}} A \boldsymbol{x} = \boldsymbol{0} \iff A \boldsymbol{x} = \boldsymbol{0}$$"
                            ),
                            "uid": "demo-kp-rank",
                            "node_type": "knowledge_point",
                            "db_id": kps["rank"].id,
                            "mistake_ids": [],
                            "expand": True,
                            "tag": ["示例考点", "⭐4"],
                        },
                        "children": [],
                    },
                ],
            },
            {
                "data": {
                    "text": "叁、工程传递与微分方程建模",
                    "uid": "demo-branch-eng",
                    "node_type": "custom_block",
                    "expand": True,
                    "tag": ["工程应用"],
                },
                "children": [
                    {
                        "data": {
                            "text": (
                                "稳态平壁导热与牛顿冷却：\n"
                                r"$$q = \lambda \frac{t_1 - t_2}{\delta}, \quad T(\tau) = T_{\infty} + (T_0 - T_{\infty})\mathrm{e}^{-k\tau}$$"
                            ),
                            "uid": "demo-kp-heat",
                            "node_type": "knowledge_point",
                            "db_id": kps["heat"].id,
                            "mistake_ids": [m2.id],
                            "expand": True,
                            "tag": ["示例考点", "⭐5"],
                        },
                        "children": [],
                    },
                ],
            },
            {
                "data": {
                    "text": "肆、示例错题复盘清单",
                    "uid": "demo-branch-mistakes",
                    "node_type": "custom_block",
                    "expand": True,
                    "tag": ["复盘追踪"],
                },
                "children": [
                    {
                        "data": {
                            "text": r"复盘要点一：展开 $\mathrm{e}^{2x}$ 时莫忘系数平方项 $2x^2$",
                            "uid": "demo-mistake-1",
                            "node_type": "custom_block",
                            "mistake_ids": [m1.id],
                            "expand": True,
                            "tag": ["示例错题"],
                        },
                        "children": [],
                    },
                    {
                        "data": {
                            "text": r"复盘要点二：核对导热厚度 $\delta$ 的单位与温差符号，并代回初值 $T(0) = T_0$",
                            "uid": "demo-mistake-2",
                            "node_type": "custom_block",
                            "mistake_ids": [m2.id],
                            "expand": True,
                            "tag": ["示例错题"],
                        },
                        "children": [],
                    },
                ],
            },
        ],
    }


class Command(BaseCommand):
    help = "幂等生成脱敏原创示例数据（1 个科目、3 章 5 考点、5 道自编题、2 条错题、1 条导图、1 篇绑定笔记与 1 张 v1.0.0 示范卡带）"

    def add_arguments(self, parser):
        parser.add_argument(
            "--username",
            type=str,
            default="",
            help="示例错题与导图归属的用户名（留空则使用默认所有者账号）",
        )
        parser.add_argument(
            "--reset",
            action="store_true",
            help="仅清空旧的示例数据后重新生成（不影响其他业务数据）",
        )

    def handle(self, *args, **options):
        owner = _resolve_target_owner(options.get("username", ""))
        reset = bool(options.get("reset"))

        with transaction.atomic():
            if reset:
                _reset_demo_data()
                self.stdout.write("ℹ️ 已清理旧的原创示例数据，开始重新生成...")

            # 1. 创建 1 个原创示例科目（归属当前 owner）
            subject = Subject.objects.filter(owner=owner, code=DEMO_SUBJECT_CODE).first()
            if subject is None:
                subject = Subject.objects.filter(owner__isnull=True, code=DEMO_SUBJECT_CODE).first()
            if subject is None:
                subject, _ = Subject.objects.update_or_create(
                    owner=owner,
                    name=DEMO_SUBJECT_NAME,
                    defaults={
                        "code": DEMO_SUBJECT_CODE,
                        "description": (
                            "轻灵题库 SpriteDeck 完全原创、脱敏的数学与工科示例科目，"
                            "用于快速体验题库检索、公式渲染、错题复盘与思维导图联动。"
                        ),
                        "order": 900,
                    },
                )
            else:
                subject.owner = owner
                subject.name = DEMO_SUBJECT_NAME
                subject.description = (
                    "轻灵题库 SpriteDeck 完全原创、脱敏的数学与工科示例科目，"
                    "用于快速体验题库检索、公式渲染、错题复盘与思维导图联动。"
                )
                subject.order = 900
                subject.save()

            # 2. 初始化学科题型配置
            question_types_spec = [
                ("CHOICE", "单项选择题", 1, Decimal("5.0"), "基础概念与快速计算单选题（示例）"),
                ("FILL_BLANK", "填空题", 2, Decimal("5.0"), "结果化简与公式计算填空题（示例）"),
                ("CALCULATION", "计算解答题", 3, Decimal("10.0"), "带小问拆解的工程计算题（示例）"),
                ("PROOF", "推导证明题", 4, Decimal("10.0"), "理论推导与性质证明题（示例）"),
            ]
            for code, name, order, score_default, desc in question_types_spec:
                SubjectQuestionType.objects.update_or_create(
                    subject=subject,
                    code=code,
                    defaults={
                        "name": name,
                        "order": order,
                        "score_default": score_default,
                        "description": desc,
                        "is_active": True,
                    },
                )

            # 3. 创建 3 个章节
            ch1, _ = Chapter.objects.update_or_create(
                subject=subject,
                parent=None,
                name="第一章 微积分与极限分析",
                defaults={"order": 1},
            )
            ch2, _ = Chapter.objects.update_or_create(
                subject=subject,
                parent=None,
                name="第二章 线性代数与矩阵特征分析",
                defaults={"order": 2},
            )
            ch3, _ = Chapter.objects.update_or_create(
                subject=subject,
                parent=None,
                name="第三章 工程传递与微分方程建模",
                defaults={"order": 3},
            )

            # 4. 创建 5 个原创核心考点
            kp_specs = {
                "taylor": (
                    ch1,
                    "等价无穷小与泰勒展开求极限",
                    5,
                    r"$$\mathrm{e}^{u} = 1 + u + \frac{u^2}{2!} + \cdots + \frac{u^n}{n!} + o(u^n)$$",
                    "常考查复合指数函数展开到二阶或三阶后的系数匹配。",
                    "复合变量替换时，建议先把整体看作 $u$ 再统一代入 $u = 2x$，减少漏乘系数。",
                ),
                "integral": (
                    ch1,
                    "分部积分与对称区间积分化简",
                    4,
                    r"$$\int_{a}^{b} u\,\mathrm{d}v = \bigl[uv\bigr]_{a}^{b} - \int_{a}^{b} v\,\mathrm{d}u$$",
                    "常将对称区间上的奇偶性消项与非对称区间分部积分组合考察。",
                    "遇到 $[-a, a]$ 先判奇偶性，再对剩余项套用分部积分或换元法。",
                ),
                "eigen": (
                    ch2,
                    "实对称矩阵特征值与正交对角化",
                    5,
                    r"$$\operatorname{tr}(A) = \sum_{i=1}^{n} \lambda_i, \qquad \det(A) = \prod_{i=1}^{n} \lambda_i$$",
                    "二阶实对称矩阵可结合迹与行列式快速校验特征值结果。",
                    "实对称矩阵的特征值必为实数，不同特征值对应的特征向量两两正交。",
                ),
                "rank": (
                    ch2,
                    "线性方程组解的结构与矩阵秩判定",
                    4,
                    r"$$\operatorname{rank}(A) + \dim\ker(A) = n$$",
                    "常以同解方程组作为桥梁证明矩阵秩相等。",
                    "证明同解需双向推导；实矩阵条件下 $x^{\mathrm{T}} A^{\mathrm{T}} A x = \|Ax\|_2^2$ 是核心突破口。",
                ),
                "heat": (
                    ch3,
                    "稳态传热与流体能量守恒建模",
                    5,
                    r"$$q = -\lambda \frac{\mathrm{d}t}{\mathrm{d}x}, \qquad \frac{\mathrm{d}T}{\mathrm{d}\tau} = -k(T - T_{\infty})$$",
                    "将稳态傅里叶导热计算与一阶常微分方程初值求解结合考查。",
                    "先统一国际单位制，再检查热量传递方向与边界初值条件 $T(0) = T_0$。",
                ),
            }
            kps: dict[str, KnowledgePoint] = {}
            for key, (chapter, name, importance, formulas, style, notes) in kp_specs.items():
                kp, _ = KnowledgePoint.objects.update_or_create(
                    chapter=chapter,
                    name=name,
                    defaults={
                        "importance": importance,
                        "core_formulas": formulas,
                        "examiner_style": style,
                        "summary_notes": notes,
                    },
                )
                kps[key] = kp

            # 5. 创建 1 个试卷类别与 1 张示例卷（显式归属 owner）
            category, _ = ExamPaperCategory.objects.update_or_create(
                subject=subject,
                name=DEMO_PAPER_CATEGORY_NAME,
                defaults={"owner": owner},
            )
            paper, _ = ExamPaper.objects.update_or_create(
                category=category,
                sequence=DEMO_PAPER_SEQUENCE,
                defaults={"owner": owner},
            )

            # 6. 创建 5 道完全原创的数学/工科示例题
            questions_spec = [
                {
                    "number": "1",
                    "type": "CHOICE",
                    "score": Decimal("5.0"),
                    "difficulty": 2,
                    "chapter": ch1,
                    "kp_key": "taylor",
                    "content": (
                        r"当 $x \to 0$ 时，若函数 $f(x) = \mathrm{e}^{2x} - 1 - 2x - ax^2$ "
                        r"是比 $x^2$ 高阶的无穷小，则常数 $a$ 的值为（　　）。"
                    ),
                    "options": {
                        "A": "$1$",
                        "B": "$2$",
                        "C": r"$\frac{1}{2}$",
                        "D": "$4$",
                    },
                    "sub_questions": [],
                    "answer": "B",
                    "analysis": (
                        r"利用麦克劳林展开 $\mathrm{e}^{u} = 1 + u + \dfrac{u^2}{2!} + o(u^2)$，"
                        r"令 $u = 2x$ 得：$\mathrm{e}^{2x} = 1 + 2x + \dfrac{(2x)^2}{2} + o(x^2) = 1 + 2x + 2x^2 + o(x^2)$。"
                        r"因此 $f(x) = (2 - a)x^2 + o(x^2)$。要使其为 $x^2$ 的高阶无穷小，需满足 $2 - a = 0$，即 $a = 2$。"
                    ),
                    "trap_analysis": (
                        r"常见失误是把 $\dfrac{(2x)^2}{2!}$ 误算成 $\dfrac{2x^2}{2} = x^2$ 或漏除 $2!$ 误得 $4$。"
                    ),
                },
                {
                    "number": "2",
                    "type": "FILL_BLANK",
                    "score": Decimal("5.0"),
                    "difficulty": 3,
                    "chapter": ch1,
                    "kp_key": "integral",
                    "content": (
                        r"计算定积分 $\displaystyle \int_{-1}^{1} \left(x^3 \cos x + 2x \mathrm{e}^{x^2}\right)\,\mathrm{d}x "
                        r"+ \int_{0}^{1} x \mathrm{e}^{x}\,\mathrm{d}x =$ ________。"
                    ),
                    "options": {},
                    "sub_questions": [],
                    "answer": "$1$",
                    "analysis": (
                        r"第一项被积函数 $g(x) = x^3 \cos x + 2x \mathrm{e}^{x^2}$ 在对称区间 $[-1, 1]$ 上满足 $g(-x) = -g(x)$，"
                        r"为连续奇函数，故第一项积分为 $0$。对第二项使用分部积分："
                        r"$\displaystyle \int_{0}^{1} x\,\mathrm{d}(\mathrm{e}^{x}) = \bigl[x \mathrm{e}^{x}\bigr]_{0}^{1} - \int_{0}^{1} \mathrm{e}^{x}\,\mathrm{d}x = \mathrm{e} - (\mathrm{e} - 1) = 1$。"
                    ),
                    "trap_analysis": (
                        r"若未先观察奇偶性而直接计算 $\int_{-1}^{1} 2x \mathrm{e}^{x^2}\,\mathrm{d}x$ 容易绕远路；"
                        r"分部积分代入下限 $x = 0$ 时注意 $\mathrm{e}^{0} = 1$ 而非 $0$。"
                    ),
                },
                {
                    "number": "3",
                    "type": "CHOICE",
                    "score": Decimal("5.0"),
                    "difficulty": 3,
                    "chapter": ch2,
                    "kp_key": "eigen",
                    "content": (
                        r"设二阶实对称矩阵 $A = \begin{pmatrix} 5 & 2 \\ 2 & 2 \end{pmatrix}$，"
                        r"则矩阵 $A$ 的全部特征值为（　　）。"
                    ),
                    "options": {
                        "A": "$1$ 与 $6$",
                        "B": "$2$ 与 $5$",
                        "C": "$3$ 与 $4$",
                        "D": "$0$ 与 $7$",
                    },
                    "sub_questions": [],
                    "answer": "A",
                    "analysis": (
                        r"特征多项式为 $|\lambda E - A| = \begin{vmatrix} \lambda - 5 & -2 \\ -2 & \lambda - 2 \end{vmatrix} "
                        r"= (\lambda - 5)(\lambda - 2) - 4 = \lambda^2 - 7\lambda + 6 = (\lambda - 1)(\lambda - 6)$。"
                        r"解得特征值为 $\lambda_1 = 1$，$\lambda_2 = 6$。"
                        r"核验：$\lambda_1 + \lambda_2 = 7 = \operatorname{tr}(A)$，$\lambda_1 \lambda_2 = 6 = \det(A)$。"
                    ),
                    "trap_analysis": (
                        r"直接用迹等于 $7$ 无法区分四个选项，必须同时核验行列式 $\det(A) = 5 \times 2 - 2 \times 2 = 6$。"
                    ),
                },
                {
                    "number": "4",
                    "type": "PROOF",
                    "score": Decimal("10.0"),
                    "difficulty": 4,
                    "chapter": ch2,
                    "kp_key": "rank",
                    "content": (
                        r"设 $A$ 为 $m \times n$ 实矩阵，证明：齐次线性方程组 $A^{\mathrm{T}} A \boldsymbol{x} = \boldsymbol{0}$ "
                        r"与 $A \boldsymbol{x} = \boldsymbol{0}$ 同解，并由此说明 $\operatorname{rank}(A^{\mathrm{T}} A) = \operatorname{rank}(A)$。"
                    ),
                    "options": {},
                    "sub_questions": [],
                    "answer": (
                        r"（1）若 $A \boldsymbol{x} = \boldsymbol{0}$，左乘 $A^{\mathrm{T}}$ 即得 $A^{\mathrm{T}} A \boldsymbol{x} = \boldsymbol{0}$。"
                        r"（2）反之，若 $A^{\mathrm{T}} A \boldsymbol{x} = \boldsymbol{0}$，左乘 $\boldsymbol{x}^{\mathrm{T}}$ 得 "
                        r"$\boldsymbol{x}^{\mathrm{T}} A^{\mathrm{T}} A \boldsymbol{x} = (A\boldsymbol{x})^{\mathrm{T}}(A\boldsymbol{x}) = \|A\boldsymbol{x}\|_2^2 = 0$。"
                        r"由于 $A$ 与 $\boldsymbol{x}$ 为实矩阵/实向量，故 $A\boldsymbol{x} = \boldsymbol{0}$。"
                        r"综上两方程组同解，因而基础解系维数相同。"
                        r"由秩—零化度定理：$n - \operatorname{rank}(A^{\mathrm{T}} A) = n - \operatorname{rank}(A)$，"
                        r"故 $\operatorname{rank}(A^{\mathrm{T}} A) = \operatorname{rank}(A)$。"
                    ),
                    "analysis": (
                        r"证明两齐次方程组同解的标准套路是双向包含；将 $A^{\mathrm{T}} A \boldsymbol{x} = \boldsymbol{0}$ "
                        r"左乘 $\boldsymbol{x}^{\mathrm{T}}$ 转化为实向量内积为零，是线性代数中极具通用性的构造技巧。"
                    ),
                    "trap_analysis": (
                        r"本结论依赖“实矩阵”条件；若在复数域上一般不成立，需改用共轭转置 $A^{\mathrm{H}} A$。"
                    ),
                },
                {
                    "number": "5",
                    "type": "CALCULATION",
                    "score": Decimal("10.0"),
                    "difficulty": 4,
                    "chapter": ch3,
                    "kp_key": "heat",
                    "content": (
                        r"某均质平壁保温层厚度 $\delta = 0.20\,\mathrm{m}$，导热系数 $\lambda = 0.40\,\mathrm{W/(m \cdot K)}$，"
                        r"两侧壁面维持稳态恒温 $t_1 = 120\,^\circ\mathrm{C}$、$t_2 = 40\,^\circ\mathrm{C}$。"
                        r"另有一冷却槽内流体温度 $T(\tau)$ 满足牛顿冷却方程 "
                        r"$\dfrac{\mathrm{d}T}{\mathrm{d}\tau} = -k(T - T_{\infty})$（$k > 0$，初始温度 $T(0) = T_0$）。"
                    ),
                    "options": {},
                    "sub_questions": [
                        {
                            "num": "(1)",
                            "content": r"求稳态一维导热时通过该平壁的热通量 $q$；",
                            "score": 5.0,
                        },
                        {
                            "num": "(2)",
                            "content": r"求解冷却槽流体温度随时间变化的解析表达式 $T(\tau)$。",
                            "score": 5.0,
                        },
                    ],
                    "answer": (
                        r"(1) 由傅里叶稳态平壁导热定律：$q = \lambda \dfrac{t_1 - t_2}{\delta} "
                        r"= 0.40 \times \dfrac{120 - 40}{0.20} = 160\,\mathrm{W/m^2}$。"
                        r"(2) 令 $\theta = T - T_{\infty}$，方程化为 $\dfrac{\mathrm{d}\theta}{\mathrm{d}\tau} = -k\theta$，"
                        r"分离变量并积分得 $\theta(\tau) = \theta(0)\mathrm{e}^{-k\tau}$，"
                        r"代回初值 $\theta(0) = T_0 - T_{\infty}$，得 $T(\tau) = T_{\infty} + (T_0 - T_{\infty})\mathrm{e}^{-k\tau}$。"
                    ),
                    "analysis": (
                        r"第 (1) 问直接应用一维稳态导热公式，注意温差数值在摄氏度与开尔文下相同；"
                        r"第 (2) 问通过平移变量 $\theta = T - T_{\infty}$ 将非齐次一阶线性微分方程化为可分离变量齐次方程。"
                    ),
                    "trap_analysis": (
                        r"工程计算易把 $\delta$ 的单位与数值抄错（若为厘米需先换算为米）；"
                        r"微分方程求解后务必代回 $\tau = 0$ 验证 $T(0) = T_0$ 以及 $\tau \to +\infty$ 时 $T \to T_{\infty}$。"
                    ),
                },
            ]

            created_questions: dict[str, ExamQuestion] = {}
            for spec in questions_spec:
                q_obj, _ = ExamQuestion.objects.update_or_create(
                    subject=subject,
                    paper=paper,
                    question_number=spec["number"],
                    defaults={
                        "owner": owner,
                        "created_by": owner,
                        "year": None,
                        "source": DEMO_QUESTION_SOURCE,
                        "question_type": spec["type"],
                        "chapter": spec["chapter"],
                        "chapter_name": spec["chapter"].name,
                        "score": spec["score"],
                        "truncation_type": "NONE",
                        "content": spec["content"],
                        "options": spec["options"],
                        "sub_questions": spec["sub_questions"],
                        "answer": spec["answer"],
                        "analysis": spec["analysis"],
                        "trap_analysis": spec["trap_analysis"],
                        "difficulty": spec["difficulty"],
                        "is_active": True,
                    },
                )
                q_obj.knowledge_points.set([kps[spec["kp_key"]]])
                q_obj.full_clean()
                q_obj.save()
                created_questions[spec["number"]] = q_obj

            # 确保考点频次与关联题目严格同步
            for kp in kps.values():
                kp.sync_frequency_from_exams()

            # 7. 创建 1 个示例错题本与 2 条示例错题
            demo_source, _ = MistakeSource.objects.update_or_create(
                user=owner,
                name=DEMO_MISTAKE_SOURCE_NAME,
                defaults={
                    "code": DEMO_MISTAKE_SOURCE_CODE,
                    "subject": subject,
                    "icon": "🧪",
                    "badge_color": "#2563eb",
                    "description": "轻灵题库 SpriteDeck 原创示例错题本，用于演示错因复盘与思维导图联动。",
                    "order": 900,
                    "is_active": True,
                },
            )

            m1, _ = MistakeRecord.objects.update_or_create(
                user=owner,
                source=demo_source,
                question=created_questions["1"],
                defaults={
                    "subject": subject,
                    "source_category": demo_source.name,
                    "error_reason_type": "TRAP",
                    "my_mistake_detail": (
                        r"展开 $\mathrm{e}^{2x}$ 时误写成了 $1 + 2x + x^2 + o(x^2)$，"
                        r"忘记把内层系数 $2$ 一起平方，误选了 A。"
                    ),
                    "takeaway_notes": (
                        r"遇到复合泰勒展开 $\mathrm{e}^{kx}$ 时，先写出标准模板 $\mathrm{e}^{u} = 1 + u + \frac{u^2}{2!} + o(u^2)$，"
                        r"再整体把 $u$ 替换为 $kx$，最后合并同类项。"
                    ),
                    "mastery_level": 1,
                    "error_count": 2,
                    "review_count": 1,
                    "is_starred": True,
                    "is_resolved": False,
                },
            )
            m1.knowledge_points.set([kps["taylor"]])
            m1.full_clean()
            m1.save()

            m2, _ = MistakeRecord.objects.update_or_create(
                user=owner,
                source=demo_source,
                question=created_questions["5"],
                defaults={
                    "subject": subject,
                    "source_category": demo_source.name,
                    "error_reason_type": "CALCULATION",
                    "my_mistake_detail": (
                        r"第 (1) 问计算热通量时漏除以厚度 $\delta = 0.20\,\mathrm{m}$，"
                        r"第 (2) 问分离变量积分后忘了加回稳态环境温度 $T_{\infty}$。"
                    ),
                    "takeaway_notes": (
                        r"工程计算题做完必须做两步校验：① 量纲与数量级校验（如 $\mathrm{W/m^2}$）；"
                        r"② 微分方程代回 $\tau = 0$ 与 $\tau \to +\infty$ 极限边界校验。"
                    ),
                    "mastery_level": 0,
                    "error_count": 1,
                    "review_count": 0,
                    "is_starred": True,
                    "is_resolved": False,
                },
            )
            m2.knowledge_points.set([kps["heat"]])
            m2.full_clean()
            m2.save()

            # 8. 创建 1 条示例思维导图并挂接 2 条示例错题
            structure_data = _build_demo_mindmap_tree(kps, m1, m2)
            mindmap, _ = MindMap.objects.update_or_create(
                user=owner,
                title=DEMO_MINDMAP_TITLE,
                defaults={
                    "subject": subject,
                    "description": "使用原创示例题与示例错题构建的四分支知识导图，展示公式渲染与错题联动。",
                    "is_default": False,
                    "structure_data": structure_data,
                },
            )

            # 9. 创建 1 篇多维绑定的原创示例学科笔记（考点 + 错题 + 题目双向联动）
            spark_content = (
                "## 一、复合泰勒展开检查清单\n\n"
                r"展开复合指数函数 $\mathrm{e}^{kx}$ 时，切勿直接把一次项系数抄入二次项，建议采用整体替换法："
                "\n\n"
                r"$$\mathrm{e}^{u} = 1 + u + \frac{u^2}{2!} + o(u^2) \xrightarrow{u=2x} 1 + 2x + 2x^2 + o(x^2)$$"
                "\n\n"
                "- **自检步骤**：把内层括号整体平方后再除以 $2!$；\n"
                "- **易错对照**：对比系数时留意符号与阶乘分母。\n\n"
                "## 二、稳态导热与冷却微分方程边界核验\n\n"
                r"完成传热或常微分方程建模计算后，务必执行两项快速检验："
                "\n\n"
                r"1. **量纲校验**：热通量 $q = \lambda \frac{t_1 - t_2}{\delta}$ 的单位为 $\mathrm{W/m^2}$，厚度 $\delta$ 需换算为米；"
                "\n"
                r"2. **极限边界校验**：将 $\tau = 0$ 与 $\tau \to +\infty$ 代入 $T(\tau) = T_{\infty} + (T_0 - T_{\infty})\mathrm{e}^{-k\tau}$，"
                r"确认满足 $T(0) = T_0$ 且 $T(+\infty) = T_{\infty}$。"
            )
            demo_spark, _ = SubjectSpark.objects.update_or_create(
                user=owner,
                subject=subject,
                title=DEMO_SPARK_TITLE,
                defaults={
                    "chapter": ch1,
                    "note_type": "ARTICLE",
                    "spark_type": "EUREKA",
                    "content": spark_content,
                    "spark_rating": 4,
                    "status": "CRYSTALLIZED",
                },
            )
            demo_spark.knowledge_points.set([kps["taylor"], kps["heat"]])
            demo_spark.related_mistakes.set([m1, m2])
            demo_spark.related_questions.set([created_questions["1"], created_questions["5"]])

            # 10. 创建 1 张原创示例卡带并幂等发布 v1.0.0 快照（方便体验热插拔与 .spritedeck 导出）
            demo_cartridge, _ = Cartridge.objects.update_or_create(
                owner=owner,
                title=DEMO_CARTRIDGE_TITLE,
                defaults={
                    "summary": "轻灵题库 SpriteDeck 原创脱敏示范卡带，收录示例试卷、绑定笔记与公式导图，可一键导出为 .spritedeck 离线包。",
                    "subject_tag": DEMO_SUBJECT_CODE,
                    "subject_name": DEMO_SUBJECT_NAME,
                    "cover_icon": "📚",
                    "cover_color": "#2563eb",
                    "visibility": "PRIVATE",
                    "allow_fork": True,
                    "is_archived": False,
                },
            )
            recipe_specs = [
                ("PAPER_CATEGORY", category.id, 0),
                ("NOTE", demo_spark.id, 1),
                ("MINDMAP", mindmap.id, 2),
            ]
            for item_type, obj_id, sort_order in recipe_specs:
                CartridgeRecipeItem.objects.update_or_create(
                    cartridge=demo_cartridge,
                    item_type=item_type,
                    object_id=obj_id,
                    defaults={"sort_order": sort_order},
                )
            if demo_cartridge.latest_release_id is None:
                demo_release = publish_cartridge_release(
                    demo_cartridge,
                    version="1.0.0",
                    changelog="轻灵题库 SpriteDeck 原创示例卡带初始版本",
                    actor=owner,
                )
            else:
                demo_release = demo_cartridge.latest_release

        self.stdout.write(
            self.style.SUCCESS(
                f"✅ 原创示例数据已就绪（归属账号: {owner.username}）：\n"
                f"   - 科目: {subject.name} (code={subject.code})\n"
                f"   - 章节: {Chapter.objects.filter(subject=subject).count()} 个 / 考点: {KnowledgePoint.objects.filter(chapter__subject=subject).count()} 个\n"
                f"   - 示例题: {ExamQuestion.objects.filter(subject=subject).count()} 道（{category.name} / {paper.sequence}）\n"
                f"   - 错题本: {demo_source.name}（示例错题 {MistakeRecord.objects.filter(source=demo_source).count()} 条）\n"
                f"   - 思维导图: {mindmap.title} (ID={mindmap.id})\n"
                f"   - 学科笔记: {demo_spark.title} (ID={demo_spark.id})\n"
                f"   - 示例卡带: {demo_cartridge.title} (ID={demo_cartridge.id}, v{demo_release.version})"
            )
        )
