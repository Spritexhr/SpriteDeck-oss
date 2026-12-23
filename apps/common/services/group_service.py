# -*- coding: utf-8 -*-
"""
用户组与 RBAC 权限管理核心服务模块 (Group & Permission RBAC Service)
支持：
1. 预设用户组定义与 ContentType 权限一键同步绑定；
2. 灵活分配用户至指定用户组；
3. 用户组及成员状态审计查询。
"""
from typing import Dict, List, Tuple, Optional
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType

User = get_user_model()

# ==============================================================================
# 系统预设用户组定义 (基于角色职责细分)
# ==============================================================================
ROLE_GROUPS = {
    "curriculum_editors": {
        "name": "学科教研组",
        "code": "curriculum_editors",
        "description": "负责课程知识树、考点精讲、思维导图以及标准真题库的数字化录入与校对维护",
        "permissions": [
            # curriculum: 课程体系与考点
            ("curriculum", "subject", "view"),
            ("curriculum", "subject", "add"),
            ("curriculum", "subject", "change"),
            ("curriculum", "chapter", "view"),
            ("curriculum", "chapter", "add"),
            ("curriculum", "chapter", "change"),
            ("curriculum", "knowledgepoint", "view"),
            ("curriculum", "knowledgepoint", "add"),
            ("curriculum", "knowledgepoint", "change"),
            ("curriculum", "mindmap", "view"),
            ("curriculum", "mindmap", "add"),
            ("curriculum", "mindmap", "change"),
            ("curriculum", "mindmap", "delete"),
            # questions: 真题库
            ("questions", "examquestion", "view"),
            ("questions", "examquestion", "add"),
            ("questions", "examquestion", "change"),
            # mistakes: 错题复盘
            ("mistakes", "mistakerecord", "view"),
            ("mistakes", "mistakerecord", "add"),
            ("mistakes", "mistakerecord", "change"),
            ("mistakes", "mistakerecord", "delete"),
            # study_logs: 学习打卡
            ("study_logs", "studydailylog", "view"),
            ("study_logs", "studydailylog", "add"),
            ("study_logs", "studydailylog", "change"),
            ("study_logs", "studydailylog", "delete"),
            ("study_logs", "examcountdownconfig", "view"),
            ("study_logs", "examcountdownconfig", "add"),
            ("study_logs", "examcountdownconfig", "change"),
            ("study_logs", "pomodorosubject", "view"),
            ("study_logs", "pomodorosubject", "add"),
            ("study_logs", "pomodorosubject", "change"),
            ("study_logs", "pomodorosubject", "delete"),
            ("study_logs", "pomodorosession", "view"),
            # sparks: 灵感火花
            ("sparks", "subjectspark", "view"),
            ("sparks", "subjectspark", "add"),
            ("sparks", "subjectspark", "change"),
            ("sparks", "subjectspark", "delete"),
        ],
    },
    "students": {
        "name": "备考学员组",
        "code": "students",
        "description": "真题与考点体系只读浏览，全权自主管理个人错题、复盘日记、灵感与思维导图",
        "permissions": [
            # curriculum: 考纲只读，个人思维导图全权限
            ("curriculum", "subject", "view"),
            ("curriculum", "chapter", "view"),
            ("curriculum", "knowledgepoint", "view"),
            ("curriculum", "mindmap", "view"),
            ("curriculum", "mindmap", "add"),
            ("curriculum", "mindmap", "change"),
            ("curriculum", "mindmap", "delete"),
            # questions: 题库只读。试卷和类别也要能看，否则无法按类别筛题。
            ("questions", "examquestion", "view"),
            ("questions", "exampaper", "view"),
            ("questions", "exampapercategory", "view"),
            # mistakes: 个人错题全权限
            ("mistakes", "mistakerecord", "view"),
            ("mistakes", "mistakerecord", "add"),
            ("mistakes", "mistakerecord", "change"),
            ("mistakes", "mistakerecord", "delete"),
            # study_logs: 个人打卡全权限
            ("study_logs", "studydailylog", "view"),
            ("study_logs", "studydailylog", "add"),
            ("study_logs", "studydailylog", "change"),
            ("study_logs", "studydailylog", "delete"),
            ("study_logs", "examcountdownconfig", "view"),
            ("study_logs", "examcountdownconfig", "add"),
            ("study_logs", "examcountdownconfig", "change"),
            ("study_logs", "pomodorosubject", "view"),
            ("study_logs", "pomodorosubject", "add"),
            ("study_logs", "pomodorosubject", "change"),
            ("study_logs", "pomodorosubject", "delete"),
            ("study_logs", "pomodorosession", "view"),
            # sparks: 个人灵感全权限
            ("sparks", "subjectspark", "view"),
            ("sparks", "subjectspark", "add"),
            ("sparks", "subjectspark", "change"),
            ("sparks", "subjectspark", "delete"),
        ],
    },
    "observers": {
        "name": "教务观察员组",
        "code": "observers",
        "description": "全站数据只读审计与督学，无任何新增、修改与删除权限",
        "permissions": [
            ("curriculum", "subject", "view"),
            ("curriculum", "chapter", "view"),
            ("curriculum", "knowledgepoint", "view"),
            ("curriculum", "mindmap", "view"),
            ("questions", "examquestion", "view"),
            ("questions", "exampaper", "view"),
            ("questions", "exampapercategory", "view"),
            ("mistakes", "mistakerecord", "view"),
            ("study_logs", "studydailylog", "view"),
            ("study_logs", "examcountdownconfig", "view"),
            ("study_logs", "pomodorosubject", "view"),
            ("study_logs", "pomodorosession", "view"),
            ("sparks", "subjectspark", "view"),
        ],
    },
}

# 别名映射：支持中文名与英文代码双向匹配
GROUP_ALIAS_MAP = {
    "curriculum_editors": "curriculum_editors",
    "editors": "curriculum_editors",
    "教研组": "curriculum_editors",
    "学科教研组": "curriculum_editors",
    "students": "students",
    "student": "students",
    "学员组": "students",
    "备考学员组": "students",
    "observers": "observers",
    "observer": "observers",
    "观察员组": "observers",
    "教务观察员组": "observers",
}


def normalize_group_key(name_or_code: str) -> Optional[str]:
    """标准化用户组标识，返回对应的内部 code，未匹配则返回 None"""
    cleaned = (name_or_code or "").strip().lower()
    if cleaned in GROUP_ALIAS_MAP:
        return GROUP_ALIAS_MAP[cleaned]
    # 中文不区分大小写匹配
    raw = (name_or_code or "").strip()
    return GROUP_ALIAS_MAP.get(raw)


def setup_all_groups() -> List[Dict]:
    """
    一键幂等初始化所有预设用户组及权限配置。
    若用户组已存在则自动比对并补齐缺失的权限。
    """
    results = []

    for role_code, conf in ROLE_GROUPS.items():
        group_name = conf["name"]
        group, created = Group.objects.get_or_create(name=group_name)

        # 搜集所有目标权限
        perm_objs = []
        missing_perms = []

        for app_label, model_name, action in conf["permissions"]:
            codename = f"{action}_{model_name}"
            try:
                ct = ContentType.objects.get(app_label=app_label, model=model_name)
                perm = Permission.objects.get(content_type=ct, codename=codename)
                perm_objs.append(perm)
            except (ContentType.DoesNotExist, Permission.DoesNotExist):
                missing_perms.append(f"{app_label}.{codename}")

        # 设置权限 (保持同步)
        group.permissions.set(perm_objs)
        group.save()

        results.append({
            "code": role_code,
            "name": group_name,
            "description": conf["description"],
            "created": created,
            "assigned_permissions_count": len(perm_objs),
            "missing_permissions": missing_perms,
            "member_count": group.user_set.count(),
        })

    return results


def assign_user_to_group(username: str, group_key: str, set_staff: bool = True) -> Tuple[bool, str]:
    """
    将指定用户分配至特定用户组。
    参数：
      - username: 用户名
      - group_key: 用户组中文名或代码（如 'students' 或 '备考学员组'）
      - set_staff: 是否同时激活 is_staff=True（以便登录 Admin 后台）
    """
    role_code = normalize_group_key(group_key)
    if not role_code:
        valid_keys = list(ROLE_GROUPS.keys()) + [v["name"] for v in ROLE_GROUPS.values()]
        return False, f"未知的用户组标识: '{group_key}'。可选值: {valid_keys}"

    conf = ROLE_GROUPS[role_code]
    group_name = conf["name"]

    try:
        user = User.objects.get(username=username)
    except User.DoesNotExist:
        return False, f"用户 '{username}' 不存在"

    group, _ = Group.objects.get_or_create(name=group_name)
    user.groups.add(group)

    if set_staff and not user.is_staff:
        user.is_staff = True
        user.save(update_fields=["is_staff"])

    return True, f"成功将用户 '{username}' 加入用户组 '{group_name}' (is_staff={user.is_staff})"


def get_groups_summary() -> List[Dict]:
    """获取全站所有用户组及其关联成员和权限概要"""
    setup_all_groups()  # 确保预设组已建立
    summary = []

    for group in Group.objects.all().order_by("id"):
        members = list(group.user_set.values_list("username", flat=True))
        permissions = list(group.permissions.values_list("codename", flat=True))
        summary.append({
            "id": group.id,
            "name": group.name,
            "member_count": len(members),
            "members": members,
            "permission_count": len(permissions),
            "permissions": permissions,
        })

    return summary
