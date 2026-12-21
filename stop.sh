#!/usr/bin/env bash
# 一键快捷停止前后端服务
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$DIR/dev.sh" stop
