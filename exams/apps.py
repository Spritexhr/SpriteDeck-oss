from django.apps import AppConfig


class ExamsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'exams'
    verbose_name = 'Exams'

    def ready(self):
        """
        为 Django 自动生成的多对多中间表注入可读的 __str__ 方法，
        解决 Admin 删除确认页面显示 "XXX_subjects object N" 等不可读名称的问题。
        """
        self._patch_m2m_through_str()

    def _patch_m2m_through_str(self):
        """遍历本 app 所有模型的 M2M 字段，为自动中间表添加人类可读的 __str__"""
        from django.apps import apps

        for model in apps.get_app_config(self.name).get_models():
            for field in model._meta.get_fields():
                if not hasattr(field, 'remote_field') or not hasattr(field, 'm2m_field_name'):
                    continue
                # 只处理 ManyToManyField
                if not field.many_to_many or field.related_model is None:
                    continue
                through_model = getattr(field.remote_field, 'through', None)
                if through_model is None:
                    continue
                # 仅为 Django 自动生成的中间表注入（auto_created=True），不干预用户自定义 through
                if not through_model._meta.auto_created:
                    continue
                # 避免重复注入
                if getattr(through_model, '_str_patched', False):
                    continue

                # 找到中间表上指向源模型和目标模型的两个外键字段名
                source_field_name = field.m2m_column_name().replace('_id', '')
                target_field_name = field.m2m_reverse_name().replace('_id', '')

                # 使用闭包捕获字段名
                def make_str(src_fk, tgt_fk):
                    def __str__(self):
                        src_obj = getattr(self, src_fk, None)
                        tgt_obj = getattr(self, tgt_fk, None)
                        src_name = str(src_obj) if src_obj else '?'
                        tgt_name = str(tgt_obj) if tgt_obj else '?'
                        return f'{src_name} ↔ {tgt_name}'
                    return __str__

                # 获取中间表上实际的 ForeignKey 字段名（Django 用 model 小写名 + _id 命名）
                through_fk_fields = [
                    f.name for f in through_model._meta.get_fields()
                    if hasattr(f, 'related_model') and f.related_model is not None
                    and f.many_to_one
                ]
                if len(through_fk_fields) >= 2:
                    through_model.__str__ = make_str(through_fk_fields[0], through_fk_fields[1])
                    through_model._str_patched = True
