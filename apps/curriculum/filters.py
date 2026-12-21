# -*- coding: utf-8 -*-
"""
课程与章节体系专用后台过滤器 (Curriculum Admin Filters)
提供支持大章级联汇总与小节精准匹配的多级章节过滤器
"""
from django.contrib import admin
from django.db import models
from .models import Chapter


class ChapterCascadeListFilter(admin.SimpleListFilter):
    """支持大章级联（整章及全部子小节汇总）与小节精准筛选的章节过滤器"""
    title = "所属章节 (含大章整章汇总)"
    parameter_name = "chapter_cascade"

    def lookups(self, request, model_admin):
        chapters = Chapter.objects.select_related("subject", "parent").order_by("subject__order", "order", "id")
        options = []
        for ch in chapters:
            if ch.parent is None:
                options.append((f"top_{ch.id}", f"📘 【大章】{ch.subject.name} - {ch.name} (整章汇总)"))
            else:
                options.append((str(ch.id), f"　　└── {ch.name}"))
        return options

    def queryset(self, request, queryset):
        val = self.value()
        if not val:
            return queryset
        if val.startswith("top_"):
            try:
                top_id = int(val.replace("top_", ""))
                child_ids = list(Chapter.objects.filter(parent_id=top_id).values_list("id", flat=True))
                return queryset.filter(models.Q(chapter_id=top_id) | models.Q(chapter_id__in=child_ids))
            except ValueError:
                return queryset
        else:
            try:
                ch_id = int(val)
                child_ids = list(Chapter.objects.filter(parent_id=ch_id).values_list("id", flat=True))
                if child_ids:
                    return queryset.filter(models.Q(chapter_id=ch_id) | models.Q(chapter_id__in=child_ids))
                return queryset.filter(chapter_id=ch_id)
            except ValueError:
                return queryset
