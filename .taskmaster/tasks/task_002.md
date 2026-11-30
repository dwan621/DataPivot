# Task ID: 2

**Title:** Compose lite stack: six services with healthchecks, init SQL and smoke

**Status:** blocked

**Dependencies:** 1 ⛔

**Priority:** high

**Description:** Implement the Docker Compose lite profile containing PostgreSQL+pgvector, MySQL, Redis, MinIO, Doris FE and Doris BE, with preflight checks, volumes, initialization scripts and a smoke test.

**Details:**

Create deploy/compose/docker-compose.lite.yml (profile `lite`) with services: postgres (pgvector image, POSTGRES_DB=datapivot, init SQL enabling vector/pgcrypto), mysql (8.4, init schema mount, utf8mb4), redis (appendonly, healthcheck redis-cli ping), minio (server + `mc` init job creating buckets datapivot-raw/datapivot-artifacts), doris-fe and doris-be (FE config with priority_networks, BE registered to FE, persistent volumes). Add scripts/preflight.sh checking required env vars, free ports (5432,3306,6379,9000,9001,8030,9030,8040), docker compose version and available memory. Every service gets a healthcheck; compose `depends_on: condition: service_healthy`. Add `make up-infra-lite`, `make down-infra-lite`, `make smoke-infra` calling scripts/smoke_infra.py that checks TCP/Doris FE HTTP 8030, MySQL SELECT 1, Redis PING, MinIO bucket existence, Postgres `SELECT extversion FROM pg_extension WHERE extname='vector'`. Initialization must be idempotent on restart with existing volumes.

**Test Strategy:**

From a clean state run `make up-infra-lite` and assert all containers become healthy within 5 minutes. Run `make smoke-infra` -> all checks pass. Run `docker compose restart` and the smoke again to prove idempotent init. Test preflight failure when a port is occupied by starting a dummy listener on 5432 first.
