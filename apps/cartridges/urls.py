# -*- coding: utf-8 -*-
"""
卡带系统 (Cartridges) URL 路由配置
"""
from django.urls import path

from apps.cartridges import views

urlpatterns = [
    # 静态路径务必置前，避免被 <str:identifier>/ 捕获
    path("standard-tags/", views.api_standard_tags, name="cartridges_standard_tags"),
    path("my-slots/", views.api_my_slots, name="cartridges_my_slots"),
    path("authored/", views.api_authored_cartridges, name="cartridges_authored"),
    path("catalog/", views.api_catalog, name="cartridges_catalog"),
    path("create/", views.api_create_cartridge, name="cartridges_create"),
    path("redeem/", views.api_redeem_share_code, name="cartridges_redeem"),
    path("fork/", views.api_fork_item, name="cartridges_fork"),

    # 分享口令撤销
    path("share-codes/<int:code_id>/revoke/", views.api_revoke_share_code, name="cartridges_share_code_revoke"),

    # 用户卡带槽位操作
    path("slots/<int:slot_id>/toggle/", views.api_toggle_slot, name="cartridges_slot_toggle"),
    path("slots/<int:slot_id>/upgrade/", views.api_upgrade_slot, name="cartridges_slot_upgrade"),
    path("slots/<int:slot_id>/delete/", views.api_delete_slot, name="cartridges_slot_delete"),

    # 离线归档包 (.spritedeck) 导入（务必置于 <str:identifier>/ 之前）
    path("import/inspect/", views.api_import_inspect, name="cartridges_import_inspect"),
    path("import/upload/init/", views.api_import_upload_init, name="cartridges_import_upload_init"),
    path("import/upload/<str:staging_token>/chunk/", views.api_import_upload_chunk, name="cartridges_import_upload_chunk"),
    path("import/upload/<str:staging_token>/complete/", views.api_import_upload_complete, name="cartridges_import_upload_complete"),
    path("import/upload/<str:staging_token>/", views.api_import_upload_delete, name="cartridges_import_upload_delete"),
    path("import/commit/", views.api_import_commit, name="cartridges_import_commit"),

    # 单卡带操作
    path("<int:cartridge_id>/export-estimate/", views.api_export_estimate, name="cartridges_export_estimate"),
    path("<int:cartridge_id>/export/", views.api_export_cartridge, name="cartridges_export"),
    path("<int:cartridge_id>/update/", views.api_update_cartridge, name="cartridges_update"),
    path("<int:cartridge_id>/delete/", views.api_delete_cartridge, name="cartridges_delete"),
    path("<int:cartridge_id>/publish/", views.api_publish_cartridge, name="cartridges_publish"),
    path("<int:cartridge_id>/share-codes/", views.api_share_codes, name="cartridges_share_codes"),
    path("<int:cartridge_id>/install/", views.api_install_cartridge, name="cartridges_install"),

    # 卡带详情（支持数字 ID 或 UUID）
    path("<str:identifier>/", views.api_cartridge_detail, name="cartridges_detail"),
]
