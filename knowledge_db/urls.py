"""
URL configuration for knowledge_db project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, re_path, include
from django.views.static import serve
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView
from django.contrib.staticfiles.urls import staticfiles_urlpatterns

from apps.common.views_sso import admin_sso_login
from exams import views_api

admin.site.site_header = "轻灵题库 SpriteDeck"
admin.site.site_title = "轻灵题库 SpriteDeck 管理后台"
admin.site.index_title = "轻灵题库 SpriteDeck 后台管理"

urlpatterns = [
    # 根路径重定向到 admin 管理后台
    path('', RedirectView.as_view(url='/admin/', permanent=False), name='index_redirect'),
    # 一次性 SSO 自动登录入口须置于 admin.site.urls 之前
    path('admin/sso/', admin_sso_login, name='admin_sso_login'),
    path('admin/', admin.site.urls),
    
    # 现代化 RESTful JSON API (供 Vue 3 前端调用)
    path('api/v1/', include('exams.urls_api')),
    
    # 兼容老版错题录入与考点检索开放 API
    path('api/mistakes/intake/', views_api.api_intake_mistake, name='api_legacy_intake_mistake'),
    path('api/knowledge-points/', views_api.api_list_knowledge_points, name='api_legacy_knowledge_points'),
]


if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += staticfiles_urlpatterns()
elif getattr(settings, 'SERVE_MEDIA_VIA_DJANGO', False):
    media_prefix = settings.MEDIA_URL.lstrip('/')
    urlpatterns += [
        re_path(rf'^{media_prefix}(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
    ]
