#!/usr/bin/env bash
# One-command DataPivot demo: infrastructure, seed data, backend and frontend.
set -euo pipefail

cd "$(dirname "$0")/.."
ROOT="$(pwd)"

if [ ! -f .env ]; then
  cp .env.example .env
fi

COMPOSE=(docker compose
  -f infra/compose/compose.yaml
  -f infra/compose/compose.lite.yaml
  -f infra/compose/compose.full.yaml
  --env-file .env
  --env-file infra/versions.env)

make minio-image
"${COMPOSE[@]}" up -d --wait postgres redis mysql minio doris-fe doris-be

stop_port() {
  local port="$1"
  if command -v taskkill >/dev/null 2>&1; then
    local pid
    pid="$(netstat -ano | grep ":$port" | grep LISTENING | awk '{print $5}' | head -1)"
    if [ -n "$pid" ]; then
      taskkill //PID "$pid" //F >/dev/null 2>&1 || true
    fi
  else
    local pid
    pid="$(lsof -ti "tcp:$port" 2>/dev/null | head -1)"
    if [ -n "$pid" ]; then
      kill "$pid" 2>/dev/null || true
    fi
  fi
}

stop_port 8001
stop_port 5173
rm -f .demo/backend.pid .demo/frontend.pid

cd backend
uv sync --extra dev
uv run alembic upgrade head
uv run python -m app.seed
export MYSQL_SOURCE_URL="$(grep -m1 '^MYSQL_SOURCE_URL=' ../.env | cut -d= -f2-)"
uv run python ../scripts/generate_seed.py --scale "${DEMO_SCALE:-0.2}"
uv run python -m app.demo_seed

mkdir -p ../.demo
if ! curl -sf http://127.0.0.1:8001/healthz >/dev/null 2>&1; then
  nohup uv run uvicorn app.main:app --host 127.0.0.1 --port 8001 \
    > ../.demo/backend.log 2>&1 &
  echo $! > ../.demo/backend.pid
fi

cd ../frontend
if ! curl -sf http://127.0.0.1:5173 >/dev/null 2>&1; then
  pnpm install
  nohup pnpm dev --host 127.0.0.1 > ../.demo/frontend.log 2>&1 &
  echo $! > ../.demo/frontend.pid
fi

cd ..
echo
echo "DataPivot demo is ready"
echo "  URL:   http://127.0.0.1:5173"
echo "  Login: admin / 123456"
echo "  Logs:  .demo/backend.log, .demo/frontend.log"
echo "  Stop:  make demo-stop"
