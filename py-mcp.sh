#!/data/data/com.termux/files/usr/bin/bash

SOURCE="${BASH_SOURCE[0]:-$0}"
while [ -h "$SOURCE" ]; do
  DIR="$( cd -P "$( dirname "$SOURCE" )" >/dev/null 2>&1 && pwd )"
  SOURCE="$(readlink "$SOURCE")"
  [[ $SOURCE != /* ]] && SOURCE="$DIR/$SOURCE"
done
DIR="$( cd -P "$( dirname "$SOURCE" )" >/dev/null 2>&1 && pwd )"

if [ "$DIR" = "/data/data/com.termux/files/usr/bin" ]; then
    DIR="/data/data/com.termux/files/home/PyPhone-MCP-Server"
fi

PYTHON_BIN="/data/data/com.termux/files/usr/bin/python3"
PID_FILE="$DIR/py-mcp.pid"
LOG_FILE="$DIR/py-mcp.log"
PORT="$( cd "$DIR" && "$PYTHON_BIN" -c 'from src.config import PORT; print(PORT)' 2>/dev/null || echo 3000 )"

# 访问令牌：优先环境变量，其次 ~/.bashrc 中的导出，最后 ~/.mcp_auth/mcp_token
if [ -z "${MCP_AUTH_TOKEN:-}" ] && [ -f "$HOME/.bashrc" ]; then
    MCP_AUTH_TOKEN="$(grep -E '^[[:space:]]*(export[[:space:]]+)?MCP_AUTH_TOKEN=' "$HOME/.bashrc" 2>/dev/null | tail -n 1 | sed -E 's/^[[:space:]]*(export[[:space:]]+)?MCP_AUTH_TOKEN=//; s/^["'\'']//; s/["'\'']$//')"
fi
if [ -z "${MCP_AUTH_TOKEN:-}" ] && [ -f "$HOME/.mcp_auth/mcp_token" ]; then
    MCP_AUTH_TOKEN="$(tr -d '\r\n' < "$HOME/.mcp_auth/mcp_token")"
fi
export MCP_AUTH_TOKEN

get_ip() {
    "$PYTHON_BIN" -c "import socket; s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(('8.8.8.8', 80)); print(s.getsockname()[0]); s.close()" 2>/dev/null || echo "127.0.0.1"
}

print_endpoints() {
    local pid="${1:-}"
    local ip
    ip="$(get_ip)"
    echo "[py-mcp] 状态: 运行中${pid:+ (pid $pid)}"
    echo "[py-mcp] 端点: http://127.0.0.1:${PORT}/mcp"
    echo "[py-mcp] 端点: http://${ip}:${PORT}/mcp"
    if [ -n "${MCP_AUTH_TOKEN:-}" ]; then
        echo "[py-mcp] 鉴权: 已启用 Bearer 令牌"
    else
        echo "[py-mcp] 鉴权: 未设令牌，仅回环地址可访问"
    fi
}

# 列出属于本目录的 src.server 进程
server_pids() {
    local p
    for p in $(pgrep -f "python3 -m src.server" 2>/dev/null); do
        if [ "$(readlink -f "/proc/$p/cwd" 2>/dev/null)" = "$DIR" ]; then
            echo "$p"
        fi
    done
}

is_running() {
    if [ -f "$PID_FILE" ]; then
        local pid
        pid=$(cat "$PID_FILE" 2>/dev/null)
        if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
            return 0
        fi
    fi
    if [ -n "$(server_pids)" ]; then
        return 0
    fi
    return 1
}

start() {
    # 1. 启动 MCP 主服务
    if is_running; then
        local pid
        pid=$(cat "$PID_FILE" 2>/dev/null || server_pids | head -n 1)
        print_endpoints "$pid" >>"$LOG_FILE" 2>&1
    else
        if ! command -v daemonize >/dev/null 2>&1; then
            echo "[py-mcp] 缺少 daemonize，请先安装: pkg install daemonize" >>"$LOG_FILE" 2>&1
            return 1
        fi
        daemonize -c "$DIR" -o "$LOG_FILE" -e "$LOG_FILE" -p "$PID_FILE" "$PYTHON_BIN" -m src.server
        sleep 1
        if is_running; then
            local pid
            pid=$(cat "$PID_FILE" 2>/dev/null)
            print_endpoints "$pid" >>"$LOG_FILE" 2>&1
        else
            echo "[py-mcp] 启动失败，请检查日志: $LOG_FILE" >>"$LOG_FILE" 2>&1
            [ -f "$LOG_FILE" ] && tail -n 15 "$LOG_FILE" >>"$LOG_FILE" 2>&1
        fi
    fi
    return 0
}

stop() {
    # 1. 停止 MCP 主服务
    if ! is_running; then
        echo "[py-mcp] 服务未运行"
        rm -f "$PID_FILE" 2>/dev/null
    else
        echo "[py-mcp] 正在停止 Python MCP 服务..."
        if [ -f "$PID_FILE" ]; then
            local pid
            pid=$(cat "$PID_FILE" 2>/dev/null)
            if [ -n "$pid" ]; then
                kill "$pid" 2>/dev/null || true
            fi
            rm -f "$PID_FILE" 2>/dev/null
        fi
        local p
        for p in $(server_pids); do
            kill "$p" 2>/dev/null || true
        done

        local count=0
        while is_running && [ $count -lt 30 ]; do
            sleep 0.1
            count=$((count + 1))
        done

        if is_running; then
            for p in $(server_pids); do
                kill -9 "$p" 2>/dev/null || true
            done
            sleep 0.1
        fi
        echo "[py-mcp] 服务已停止"
    fi

    return 0
}

restart() {
    stop
    start
}

status() {
    if is_running; then
        local pid
        pid=$(cat "$PID_FILE" 2>/dev/null || server_pids | head -n 1)
        print_endpoints "$pid"
    else
        echo "[py-mcp] 状态: 服务未运行"
    fi
    return 0
}

logs() {
    if [ -f "$LOG_FILE" ]; then
        tail -n "${1:-30}" -f "$LOG_FILE"
    else
        echo "[py-mcp] 暂无日志文件: $LOG_FILE"
    fi
}

case "$1" in
    start)
        start
        ;;
    stop)
        stop
        ;;
    restart)
        restart
        ;;
    status)
        status
        ;;
    log|logs)
        logs "${2:-30}"
        ;;
    *)
        echo "用法: py-mcp {start|stop|restart|status|logs}"
        exit 1
        ;;
esac
