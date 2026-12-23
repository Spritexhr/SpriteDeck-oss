#!/usr/bin/env bash

# ==============================================================================
# 轻灵题库 SpriteDeck 前后端一体化服务管理脚本 (Server Manager)
# 支持: start (后台启动), stop (停止), restart (重启), status (状态), logs (日志), dev (前台调试)
# ==============================================================================

set -e

# 项目路径配置
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 加载本地 .env（若存在，仅填充未设置的变量）
if [ -f "$ROOT_DIR/.env" ]; then
    set -a
    # shellcheck disable=SC1091
    source "$ROOT_DIR/.env"
    set +a
fi

BACKEND_DIR="$ROOT_DIR"
FRONTEND_DIR="$ROOT_DIR/frontend"
LOG_DIR="$ROOT_DIR/logs"
PID_DIR="$ROOT_DIR/.pids"

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"
MCP_PORT="${MCP_PORT:-48084}"

BACKEND_PID_FILE="$PID_DIR/backend.pid"
FRONTEND_PID_FILE="$PID_DIR/frontend.pid"
MCP_PID_FILE="$PID_DIR/mcp.pid"
BACKEND_LOG_FILE="$LOG_DIR/backend.log"
FRONTEND_LOG_FILE="$LOG_DIR/frontend.log"
MCP_LOG_FILE="$LOG_DIR/mcp.log"


# Python 解释器检测（优先环境变量 PYTHON_EXEC，其次项目虚拟环境，最后系统 python3）
if [ -n "${PYTHON_EXEC:-}" ] && [ -x "$PYTHON_EXEC" ]; then
    :
elif [ -x "$ROOT_DIR/.venv/bin/python" ]; then
    PYTHON_EXEC="$ROOT_DIR/.venv/bin/python"
elif [ -x "$ROOT_DIR/venv/bin/python" ]; then
    PYTHON_EXEC="$ROOT_DIR/venv/bin/python"
elif command -v python3 &>/dev/null; then
    PYTHON_EXEC="$(command -v python3)"
elif command -v python &>/dev/null; then
    PYTHON_EXEC="$(command -v python)"
else
    echo "❌ 错误: 未找到可用的 Python 解释器！" >&2
    exit 1
fi

# 确保目录存在
mkdir -p "$LOG_DIR" "$PID_DIR"

# 终端彩色输出定义
BOLD='\033[1m'
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# 辅助输出函数
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}
log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}
log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}
log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查指定 PID 是否在运行
is_running() {
    local pid=$1
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
        return 0
    else
        return 1
    fi
}

# 根据端口查找 PID
get_pid_by_port() {
    local port=$1
    if command -v lsof &>/dev/null; then
        lsof -ti :"$port" 2>/dev/null | head -n 1
    elif command -v fuser &>/dev/null; then
        fuser "$port"/tcp 2>/dev/null | awk '{print $1}'
    elif command -v ss &>/dev/null; then
        ss -lptn "sport = :$port" 2>/dev/null | grep -o 'pid=[0-9]*' | cut -d= -f2 | head -n 1
    else
        echo ""
    fi
}

# 杀死占用指定端口的残留进程
kill_port_process() {
    local port=$1
    local name=$2
    local port_pid
    port_pid=$(get_pid_by_port "$port")
    if [ -n "$port_pid" ]; then
        log_warn "检测到端口 :$port 被进程 PID $port_pid 占用，正在释放..."
        kill "$port_pid" 2>/dev/null || true
        sleep 1
        if kill -0 "$port_pid" 2>/dev/null; then
            kill -9 "$port_pid" 2>/dev/null || true
        fi
    fi
}

# ================= 启动服务 =================
start_backend() {
    if [ -f "$BACKEND_PID_FILE" ]; then
        local pid
        pid=$(cat "$BACKEND_PID_FILE")
        if is_running "$pid"; then
            log_warn "后端 Django 已经在运行中 (PID: $pid, 端口: $BACKEND_PORT)"
            return 0
        fi
    fi

    kill_port_process "$BACKEND_PORT" "Django"
    log_info "正在启动后端服务 (Django @ 0.0.0.0:$BACKEND_PORT)..."

    cd "$BACKEND_DIR"
    setsid "$PYTHON_EXEC" manage.py runserver 0.0.0.0:$BACKEND_PORT >> "$BACKEND_LOG_FILE" 2>&1 </dev/null &
    local new_pid=$!
    disown $new_pid 2>/dev/null || true
    echo "$new_pid" > "$BACKEND_PID_FILE"

    sleep 1.5
    if is_running "$new_pid"; then
        log_success "后端 Django 启动成功 (PID: $new_pid)"
    else
        log_error "后端 Django 启动失败，请检查日志: $BACKEND_LOG_FILE"
        tail -n 15 "$BACKEND_LOG_FILE"
        return 1
    fi
}

start_frontend() {
    if [ -f "$FRONTEND_PID_FILE" ]; then
        local pid
        pid=$(cat "$FRONTEND_PID_FILE")
        if is_running "$pid"; then
            log_warn "前端 Vite 已经在运行中 (PID: $pid, 端口: $FRONTEND_PORT)"
            return 0
        fi
    fi

    kill_port_process "$FRONTEND_PORT" "Vite"
    log_info "正在启动前端服务 (Vite @ 0.0.0.0:$FRONTEND_PORT)..."

    cd "$FRONTEND_DIR"
    setsid npm run dev -- --host 0.0.0.0 --port $FRONTEND_PORT >> "$FRONTEND_LOG_FILE" 2>&1 </dev/null &
    local new_pid=$!
    disown $new_pid 2>/dev/null || true
    echo "$new_pid" > "$FRONTEND_PID_FILE"

    sleep 1.5
    if is_running "$new_pid"; then
        log_success "前端 Vite 启动成功 (PID: $new_pid)"
    else
        log_error "前端 Vite 启动失败，请检查日志: $FRONTEND_LOG_FILE"
        tail -n 15 "$FRONTEND_LOG_FILE"
        return 1
    fi
}

start_mcp() {
    if [ -f "$MCP_PID_FILE" ]; then
        local pid
        pid=$(cat "$MCP_PID_FILE")
        if is_running "$pid"; then
            log_warn "智能体 MCP 已经在运行中 (PID: $pid, 端口: $MCP_PORT)"
            return 0
        fi
    fi

    kill_port_process "$MCP_PORT" "MCP"
    log_info "正在启动智能体 MCP 服务 (Streamable HTTP @ 0.0.0.0:$MCP_PORT/mcp，兼容 /sse)..."

    cd "$ROOT_DIR"
    setsid "$PYTHON_EXEC" "$ROOT_DIR/mcp_server/run.py" --transport sse --host 0.0.0.0 --port $MCP_PORT >> "$MCP_LOG_FILE" 2>&1 </dev/null &
    local new_pid=$!
    disown $new_pid 2>/dev/null || true
    echo "$new_pid" > "$MCP_PID_FILE"



    sleep 1.5
    if is_running "$new_pid"; then
        log_success "智能体 MCP 启动成功 (PID: $new_pid)"
    else
        log_error "智能体 MCP 启动失败，请检查日志: $MCP_LOG_FILE"
        tail -n 15 "$MCP_LOG_FILE"
        return 1
    fi
}


# ================= 停止服务 =================
stop_service() {
    local name=$1
    local pid_file=$2
    local port=$3

    if [ -f "$pid_file" ]; then
        local pid
        pid=$(cat "$pid_file")
        if is_running "$pid"; then
            log_info "正在停止 $name (PID: $pid)..."
            kill "$pid" 2>/dev/null || true
            for _ in {1..5}; do
                if ! is_running "$pid"; then break; fi
                sleep 0.5
            done
            if is_running "$pid"; then
                kill -9 "$pid" 2>/dev/null || true
            fi
            log_success "$name 已安全停止"
        else
            log_warn "$name (PID: $pid) 未在运行"
        fi
        rm -f "$pid_file"
    else
        log_warn "未找到 $name 的 PID 记录"
    fi

    # 兜底清理可能遗留的端口占用
    kill_port_process "$port" "$name"
}

stop_all() {
    stop_service "智能体 MCP" "$MCP_PID_FILE" "$MCP_PORT"
    stop_service "前端 Vite" "$FRONTEND_PID_FILE" "$FRONTEND_PORT"
    stop_service "后端 Django" "$BACKEND_PID_FILE" "$BACKEND_PORT"
    log_success "前后端及 MCP 服务均已停止！"
}

# ================= 状态查看 =================
status_all() {
    echo -e "\n${BOLD}============== 🚀 服务运行状态 (轻灵题库 SpriteDeck) ==============${NC}"
    
    # 后端状态
    local b_pid=""
    if [ -f "$BACKEND_PID_FILE" ]; then b_pid=$(cat "$BACKEND_PID_FILE"); fi
    if is_running "$b_pid"; then
        echo -e "🔹 ${BOLD}后端 Django${NC} : ${GREEN}● 运行中${NC}  (PID: $b_pid, 端口: $BACKEND_PORT)"
        echo -e "   - Admin 后台 : ${CYAN}http://localhost:$BACKEND_PORT/admin/${NC}"
        echo -e "   - API 根路径 : ${CYAN}http://localhost:$BACKEND_PORT/api/${NC}"
    else
        echo -e "🔹 ${BOLD}后端 Django${NC} : ${RED}○ 已停止${NC}"
    fi

    # 前端状态
    local f_pid=""
    if [ -f "$FRONTEND_PID_FILE" ]; then f_pid=$(cat "$FRONTEND_PID_FILE"); fi
    if is_running "$f_pid"; then
        echo -e "🔹 ${BOLD}前端 Vite  ${NC} : ${GREEN}● 运行中${NC}  (PID: $f_pid, 端口: $FRONTEND_PORT)"
        echo -e "   - Web 应用   : ${CYAN}http://localhost:$FRONTEND_PORT/${NC}"
    else
        echo -e "🔹 ${BOLD}前端 Vite  ${NC} : ${RED}○ 已停止${NC}"
    fi

    # MCP 状态
    local m_pid=""
    if [ -f "$MCP_PID_FILE" ]; then m_pid=$(cat "$MCP_PID_FILE"); fi
    if is_running "$m_pid"; then
        echo -e "🔹 ${BOLD}智能体 MCP ${NC} : ${GREEN}● 运行中${NC}  (PID: $m_pid, 端口: $MCP_PORT, 协议: Streamable HTTP)"
        echo -e "   - 正式端点   : ${CYAN}http://localhost:$MCP_PORT/mcp${NC}"
        echo -e "   - 兼容端点   : ${CYAN}http://localhost:$MCP_PORT/sse${NC}"
    else
        echo -e "🔹 ${BOLD}智能体 MCP ${NC} : ${RED}○ 已停止${NC}"
    fi

    echo -e "------------------------------------------------------------"
    echo -e "📁 日志路径 : $LOG_DIR/ (backend.log / frontend.log / mcp.log)"
    echo -e "${BOLD}============================================================${NC}\n"
}

# ================= 查看日志 =================
show_logs() {
    local target=${1:-"all"}
    case "$target" in
        backend|django|be)
            log_info "正在实时查看后端日志 (Ctrl+C 退出)..."
            tail -f -n 50 "$BACKEND_LOG_FILE"
            ;;
        frontend|vite|fe)
            log_info "正在实时查看前端日志 (Ctrl+C 退出)..."
            tail -f -n 50 "$FRONTEND_LOG_FILE"
            ;;
        mcp)
            log_info "正在实时查看智能体 MCP 日志 (Ctrl+C 退出)..."
            tail -f -n 50 "$MCP_LOG_FILE"
            ;;
        all|*)
            log_info "正在实时合并查看全部服务日志 (Ctrl+C 退出)..."
            tail -f -n 20 "$BACKEND_LOG_FILE" "$FRONTEND_LOG_FILE" "$MCP_LOG_FILE"
            ;;
    esac
}

# ================= 前台调试模式 =================
run_dev_foreground() {
    log_info "启动前台联合调试模式 (按 Ctrl+C 可同时停止全部服务)..."
    
    # 捕获退出信号
    cleanup() {
        echo -e "\n"
        log_info "正在退出前台调试模式并关闭服务..."
        if [ -n "$BG_BACKEND_PID" ]; then kill "$BG_BACKEND_PID" 2>/dev/null || true; fi
        if [ -n "$BG_FRONTEND_PID" ]; then kill "$BG_FRONTEND_PID" 2>/dev/null || true; fi
        if [ -n "$BG_MCP_PID" ]; then kill "$BG_MCP_PID" 2>/dev/null || true; fi
        kill_port_process "$BACKEND_PORT" "Django"
        kill_port_process "$FRONTEND_PORT" "Vite"
        kill_port_process "$MCP_PORT" "MCP"
        log_success "所有服务已安全退出。"
        exit 0
    }
    trap cleanup INT TERM

    kill_port_process "$BACKEND_PORT" "Django"
    kill_port_process "$FRONTEND_PORT" "Vite"
    kill_port_process "$MCP_PORT" "MCP"

    cd "$BACKEND_DIR"
    "$PYTHON_EXEC" manage.py runserver 0.0.0.0:$BACKEND_PORT &
    BG_BACKEND_PID=$!

    cd "$FRONTEND_DIR"
    npm run dev -- --host 0.0.0.0 --port $FRONTEND_PORT &
    BG_FRONTEND_PID=$!

    cd "$ROOT_DIR"
    "$PYTHON_EXEC" "$ROOT_DIR/mcp_server/run.py" --transport sse --host 0.0.0.0 --port $MCP_PORT &
    BG_MCP_PID=$!


    echo -e "\n${GREEN}✨ 前后端与 MCP 均已在前台启动！${NC}"
    echo -e "👉 前端地址: ${CYAN}http://localhost:$FRONTEND_PORT/${NC}"
    echo -e "👉 后端后台: ${CYAN}http://localhost:$BACKEND_PORT/admin/${NC}"
    echo -e "👉 MCP 端点: ${CYAN}http://localhost:$MCP_PORT/mcp${NC}（兼容 ${CYAN}/sse${NC}）\n"

    wait
}

# ================= 打印帮助 =================
show_help() {
    echo -e "${BOLD}轻灵题库 SpriteDeck 一体化服务器管理指令:${NC}"
    echo -e "  ${CYAN}./dev.sh start${NC}            - 后台启动前后端及 MCP 服务 (默认)"
    echo -e "  ${CYAN}./dev.sh stop${NC}             - 停止全部服务并释放端口 (8000, 5173, 48084)"
    echo -e "  ${CYAN}./dev.sh restart${NC}          - 重启全部服务"
    echo -e "  ${CYAN}./dev.sh status${NC}           - 查看服务运行状态与访问链接"
    echo -e "  ${CYAN}./dev.sh logs [fe|be|mcp]${NC} - 实时跟踪查看前端/后端/MCP日志"
    echo -e "  ${CYAN}./dev.sh dev${NC}              - 前台联合调试模式 (Ctrl+C 同时关闭)"
    echo -e "  ${CYAN}./dev.sh help${NC}             - 显示此帮助信息"
}

# ================= 主流程分发 =================
COMMAND=${1:-"start"}

case "$COMMAND" in
    start)
        start_backend
        start_frontend
        start_mcp
        status_all
        ;;
    stop)
        stop_all
        ;;
    restart)
        stop_all
        sleep 1
        start_backend
        start_frontend
        start_mcp
        status_all
        ;;
    status)
        status_all
        ;;
    logs)
        show_logs "$2"
        ;;
    dev|fg|foreground)
        run_dev_foreground
        ;;
    help|-h|--help)
        show_help
        ;;
    *)
        log_error "未知指令: $COMMAND"
        show_help
        exit 1
        ;;
esac

