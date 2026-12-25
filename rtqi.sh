#!/usr/bin/env bash
# ==============================================================================
# RTQI_SW Linux / Raspberry Pi 5 Launcher (start | stop | restart | status)
# Logs lifecycle events and stdout/stderr to results/logs/runtime.log
# ==============================================================================

set -u

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

LOG_DIR="$ROOT_DIR/results/logs"
LOG_FILE="$LOG_DIR/runtime.log"
PID_FILE="$LOG_DIR/rtqi.pid"
mkdir -p "$LOG_DIR"

ACTION="${1:-start}"
MODE="${2:-headless}"
DEFAULT_CONFIG="config/settings.rpi5.yaml"
if [[ "$MODE" == "gui" ]]; then
    DEFAULT_CONFIG="config/settings.yaml"
fi
CONFIG="${3:-$DEFAULT_CONFIG}"

# Prefer local virtual environment if present
if [[ -x "$ROOT_DIR/venv/bin/python" ]]; then
    PYTHON_BIN="$ROOT_DIR/venv/bin/python"
elif [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
    PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
else
    PYTHON_BIN="$(command -v python3 || command -v python)"
fi

log_event() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" >> "$LOG_FILE"
}

is_running() {
    if [[ ! -f "$PID_FILE" ]]; then
        return 1
    fi
    local pid
    pid="$(cat "$PID_FILE" 2>/dev/null || true)"
    if [[ -z "$pid" ]]; then
        return 1
    fi
    if kill -0 "$pid" 2>/dev/null; then
        return 0
    fi
    rm -f "$PID_FILE"
    return 1
}

do_start() {
    if is_running; then
        local pid
        pid="$(cat "$PID_FILE")"
        echo "[INFO] RTQI_SW is already running (PID=$pid). Use './rtqi.sh restart' to restart."
        return 0
    fi

    local args=(--config "$CONFIG")
    if [[ "$MODE" == "headless" ]]; then
        args=(--headless "${args[@]}")
    fi

    log_event "START mode=$MODE config=$CONFIG python=$PYTHON_BIN"
    nohup "$PYTHON_BIN" -u "$ROOT_DIR/main.py" "${args[@]}" >> "$LOG_FILE" 2>&1 &
    local pid=$!
    echo "$pid" > "$PID_FILE"

    sleep 1
    if kill -0 "$pid" 2>/dev/null; then
        log_event "STARTED PID=$pid mode=$MODE"
        echo "[OK] RTQI_SW started (PID=$pid, mode=$MODE)."
        echo "     Logs: $LOG_FILE"
        return 0
    else
        rm -f "$PID_FILE"
        log_event "ERROR failed to start mode=$MODE"
        echo "[ERROR] RTQI_SW failed to start. Check $LOG_FILE"
        return 1
    fi
}

do_stop() {
    if ! is_running; then
        echo "[INFO] RTQI_SW is not running."
        log_event "STOP requested (not running)"
        return 0
    fi

    local pid
    pid="$(cat "$PID_FILE")"
    log_event "STOP PID=$pid"
    kill -TERM "$pid" 2>/dev/null || true

    for _ in 1 2 3 4 5; do
        if ! kill -0 "$pid" 2>/dev/null; then
            break
        fi
        sleep 1
    done

    if kill -0 "$pid" 2>/dev/null; then
        log_event "FORCE_KILL PID=$pid"
        kill -KILL "$pid" 2>/dev/null || true
    fi

    rm -f "$PID_FILE"
    log_event "STOPPED PID=$pid"
    echo "[OK] RTQI_SW stopped (PID=$pid)."
    return 0
}

do_status() {
    if is_running; then
        local pid
        pid="$(cat "$PID_FILE")"
        echo "[RUNNING] RTQI_SW PID=$pid | Log: $LOG_FILE"
        return 0
    else
        echo "[STOPPED] RTQI_SW is not running. | Log: $LOG_FILE"
        return 1
    fi
}

case "$ACTION" in
    start)
        do_start
        ;;
    stop)
        do_stop
        ;;
    restart)
        log_event "RESTART requested mode=$MODE config=$CONFIG"
        do_stop
        sleep 1
        do_start
        ;;
    status)
        do_status
        ;;
    *)
        echo "Usage: ./rtqi.sh [start|stop|restart|status] [headless|gui] [config_path]"
        exit 1
        ;;
esac
