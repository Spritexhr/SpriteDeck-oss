#!/usr/bin/env bash
set -e

echo "==> [Backend] 正在检查与执行数据库迁移 (migrate)..."
python manage.py migrate --noinput

echo "==> [Backend] 正在收集静态资源文件 (collectstatic)..."
python manage.py collectstatic --noinput --clear || true

echo "==> [Backend] 正在检查单用户初始化状态..."
python manage.py init_single_user --from-env

echo "==> [Backend] 正在启动服务: $@"
exec "$@"
