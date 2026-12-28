# -*- coding: utf-8 -*-
"""
思维导图 (Mind Map) 专属 Web API 视图

参数校验收口至 apps.curriculum.schemas_mindmap，树构建与聚合检索下沉至
apps.curriculum.services.mindmap_web_service，本模块仅保留薄 HTTP 编排。
"""
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from apps.common.schemas import SchemaValidationError, parse_json_body, parse_query_params
from apps.common.services.recycle_service import recycle_delete
from apps.curriculum.models import KnowledgePoint, MindMap
from apps.curriculum.schemas_mindmap import (
    MindMapCandidateQuery,
    MindMapCreatePayload,
    MindMapLinkMistakePayload,
    MindMapNodeMistakesQuery,
    MindMapSavePayload,
    MindMapTreeQuery,
)
from apps.curriculum.services.mindmap_web_service import (
    create_user_mindmap,
    get_web_mindmap_tree,
    list_candidate_mistakes,
    list_user_visible_mindmaps,
    resolve_node_mistakes,
)
from apps.mistakes.models import MistakeRecord


# ==============================================================================
# API 1: 获取思维导图列表 (系统默认全景导图 + 用户新建导图)
# ==============================================================================
@require_http_methods(["GET"])
def api_mindmap_list(request):
    """获取全部思维导图列表 (个人考纲导图 + 个人自定义导图 + 已插卡带只读导图)"""
    user = request.user if request.user.is_authenticated else None
    return JsonResponse(list_user_visible_mindmaps(user, request=request))


# ==============================================================================
# API 2: 新建思维导图 (支持空白或从章节模板导入)
# ==============================================================================
@csrf_exempt
@require_http_methods(["POST"])
def api_mindmap_create(request):
    """新建自定义思维导图"""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "未登录或登录已过期，请先登录"}, status=401)

    try:
        payload = parse_json_body(request, MindMapCreatePayload, allow_empty=False)
    except SchemaValidationError as exc:
        return exc.to_response()

    try:
        mind_map = create_user_mindmap(request.user, payload)
    except LookupError as exc:
        return JsonResponse({"error": str(exc)}, status=404)

    return JsonResponse({
        "success": True,
        "id": str(mind_map.id),
        "title": mind_map.title,
        "subject_id": mind_map.subject_id,
        "structure_data": mind_map.structure_data,
    })


# ==============================================================================
# API 3: 获取特定思维导图详情 (支持系统默认大纲与自定义导图)
# ==============================================================================
@require_http_methods(["GET"])
def api_mindmap_tree(request):
    """获取指定思维导图树状数据"""
    try:
        query = parse_query_params(request, MindMapTreeQuery)
    except SchemaValidationError as exc:
        return exc.to_response()

    user = request.user if request.user.is_authenticated else None
    try:
        data = get_web_mindmap_tree(user, query)
    except LookupError as exc:
        return JsonResponse({"error": str(exc)}, status=404)

    return JsonResponse(data)


# ==============================================================================
# API 4: 保存/同步思维导图结构 (用户添加板块、重命名、拖拽层级、挂接错题持久化)
# ==============================================================================
@csrf_exempt
@require_http_methods(["POST"])
def api_mindmap_save(request, map_id):
    """保存用户自定义思维导图树状数据"""
    map_id_str = str(map_id)
    if map_id_str.startswith("crm-"):
        return JsonResponse(
            {"error": "卡带中的只读思维导图不允许直接覆盖修改，请先复刻到我的导图后再编辑"},
            status=400,
        )
    if map_id_str.startswith("system-"):
        return JsonResponse(
            {"error": "默认全景导图由考纲自动生成，不允许直接覆盖，请点击【另存为我的导图】"},
            status=400,
        )

    if not request.user.is_authenticated:
        return JsonResponse({"error": "未登录或登录已过期，请先登录"}, status=401)

    try:
        mind_map = MindMap.objects.get(id=int(map_id), user=request.user)
    except (MindMap.DoesNotExist, ValueError):
        return JsonResponse({"error": "思维导图不存在或无权修改"}, status=404)

    try:
        payload = parse_json_body(request, MindMapSavePayload, allow_empty=False)
    except SchemaValidationError as exc:
        return exc.to_response()

    fields = payload.model_fields_set
    if "title" in fields and payload.title:
        mind_map.title = payload.title
    if "description" in fields and payload.description is not None:
        mind_map.description = payload.description
    if "structure_data" in fields and payload.structure_data is not None:
        mind_map.structure_data = payload.structure_data

    mind_map.updated_at = timezone.now()
    mind_map.save()

    return JsonResponse({
        "success": True,
        "id": str(mind_map.id),
        "title": mind_map.title,
        "updated_at": mind_map.updated_at.strftime("%Y-%m-%d %H:%M"),
    })


# ==============================================================================
# API 5: 删除用户自定义思维导图
# ==============================================================================
@csrf_exempt
@require_http_methods(["POST", "DELETE"])
def api_mindmap_delete(request, map_id):
    """删除思维导图"""
    map_id_str = str(map_id)
    if map_id_str.startswith("crm-"):
        return JsonResponse(
            {"error": "卡带中的只读思维导图不可直接删除；如需移除请在卡槽中拔出对应卡带"},
            status=400,
        )
    if map_id_str.startswith("system-"):
        return JsonResponse({"error": "默认学科大纲导图不可删除"}, status=400)

    if not request.user.is_authenticated:
        return JsonResponse({"error": "未登录或登录已过期，请先登录"}, status=401)

    try:
        mind_map = MindMap.objects.get(id=int(map_id), user=request.user)
    except (MindMap.DoesNotExist, ValueError):
        return JsonResponse({"error": "思维导图不存在或无权删除"}, status=404)

    title = mind_map.title
    batch = recycle_delete(mind_map, user=request.user, source="web")
    return JsonResponse({
        "success": True,
        "message": f"导图「{title}」已成功删除",
        "recycle_batch_id": batch.id,
    })


# ==============================================================================
# API 6: 获取指定板块节点下的完整错题详细列表 (用于侧滑抽屉展示)
# ==============================================================================
@require_http_methods(["GET"])
def api_mindmap_node_mistakes(request):
    """获取指定板块节点下的完整错题详细列表 (仅展示当前用户的错题)"""
    try:
        query = parse_query_params(request, MindMapNodeMistakesQuery)
    except SchemaValidationError as exc:
        return exc.to_response()

    try:
        data = resolve_node_mistakes(request.user, query)
    except LookupError as exc:
        return JsonResponse({"error": str(exc)}, status=404)

    return JsonResponse(data)


# ==============================================================================
# API 7: 动态为考点连接错题或解除连接 (知识库底层关联)
# ==============================================================================
@csrf_exempt
@require_http_methods(["POST"])
def api_mindmap_link_mistake(request):
    """动态为考点连接错题或解除连接 (仅限本人错题)"""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "未登录或登录已过期，请先登录"}, status=401)

    try:
        payload = parse_json_body(request, MindMapLinkMistakePayload, allow_empty=False)
    except SchemaValidationError as exc:
        return exc.to_response()

    try:
        kp = KnowledgePoint.objects.get(id=payload.kp_id, chapter__subject__owner=request.user)
    except KnowledgePoint.DoesNotExist:
        return JsonResponse({"error": "考点不存在或无权操作"}, status=404)

    try:
        mistake = MistakeRecord.objects.get(id=payload.mistake_id, user=request.user)
    except MistakeRecord.DoesNotExist:
        return JsonResponse({"error": "错题记录不存在或无权操作"}, status=404)

    if payload.action == "link":
        mistake.knowledge_points.add(kp)
        linked = True
    else:
        mistake.knowledge_points.remove(kp)
        linked = False

    current_count = kp.mistakes.filter(user=request.user).count()
    return JsonResponse({
        "success": True,
        "linked": linked,
        "kp_id": kp.id,
        "mistake_id": mistake.id,
        "mistake_count": current_count,
    })


# ==============================================================================
# API 8: 候选错题检索 (用于在导图任意板块挂载错题)
# ==============================================================================
@require_http_methods(["GET"])
def api_mindmap_candidate_mistakes(request):
    """获取供考点/板块选择关联的候选错题列表 (仅检索属于当前用户的错题)"""
    try:
        query = parse_query_params(request, MindMapCandidateQuery)
    except SchemaValidationError as exc:
        return exc.to_response()

    return JsonResponse(list_candidate_mistakes(request.user, query))
