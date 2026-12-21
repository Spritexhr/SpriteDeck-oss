#!/usr/bin/env bash
# 一键快捷启动前后端服务
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$DIR/dev.sh" start
