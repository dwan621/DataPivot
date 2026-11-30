#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

(
  cd backend
  APP_ENV=test \
  SECRET_KEY=openapi-generation-secret-key-32-chars \
  DATABASE_URL=postgresql+psycopg://datapivot:datapivot@127.0.0.1:55434/datapivot_test \
  TEST_DATABASE_URL=postgresql+psycopg://datapivot:datapivot@127.0.0.1:55434/datapivot_test \
  REDIS_URL=redis://localhost:6379/15 \
  CORS_ORIGINS='["http://localhost:5173"]' \
  uv run python -m app.openapi > ../openapi.json
)

if [ "${OS:-}" = "Windows_NT" ]; then
  PNPM=pnpm.cmd
else
  PNPM=pnpm
fi

cd frontend
$PNPM exec openapi-typescript ../openapi.json -o src/api/generated.ts
