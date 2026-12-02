#!/usr/bin/env bash
# Reset demo data to a clean state and restart the backend.
set -euo pipefail

cd "$(dirname "$0")/.."
ROOT="$(pwd)"

if [ ! -f .env ]; then
  echo ".env not found. Run 'make demo' first." >&2
  exit 1
fi

stop_port() {
  local port="$1"
  if command -v taskkill >/dev/null 2>&1; then
    local pid
    pid="$(netstat -ano | grep ":$port" | grep LISTENING | awk '{print $5}' | head -1 || true)"
    if [ -n "$pid" ]; then
      taskkill //PID "$pid" //F >/dev/null 2>&1 || true
    fi
  else
    local pid
    pid="$(lsof -ti "tcp:$port" 2>/dev/null | head -1 || true)"
    if [ -n "$pid" ]; then
      kill "$pid" 2>/dev/null || true
    fi
  fi
}

if [ -f .demo/backend.pid ]; then
  kill "$(cat .demo/backend.pid)" 2>/dev/null || true
  rm -f .demo/backend.pid
fi
stop_port 8001

cd backend
uv run python -m app.demo_reset

mkdir -p ../.demo
nohup uv run uvicorn app.main:app --host 127.0.0.1 --port 8001 \
  > ../.demo/backend.log 2>&1 &
echo $! > ../.demo/backend.pid

cd ..
echo
echo "Demo data has been reset."
echo "  URL:   http://127.0.0.1:5173"
echo "  Login: admin / 123456 (re-login required)"
echo "  Logs:  .demo/backend.log"
