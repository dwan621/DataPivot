> **范围变更（2026-12-01）**：项目已收缩为纯数据中台，后续 M2/M3 的 AI/Agent 内容已移除；本文中的 AI 相关表述仅作历史记录。

# DataPivot M0 Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up the DataPivot repository, local infrastructure, backend skeleton, authentication/RBAC, audit foundation, frontend shell, and quality gates so that `make up-infra-lite` starts local infrastructure and five seeded roles can log in through the locally-run backend/frontend.

**Architecture:** A modular-monolith FastAPI backend with PostgreSQL/Redis, a React/AntD frontend, and Docker Compose lite infrastructure (PostgreSQL, MySQL, Doris, MinIO, Redis). M0 deliberately excludes domain modules (ingestion/warehouse/metrics/agent) except for the auth/RBAC/audit foundation they will use.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic 2, psycopg 3, Redis, structlog, argon2; React 19, TypeScript, Vite, Ant Design 5, React Router 7, TanStack Query, Zustand; PostgreSQL 16, MySQL 8.4, Redis 7, MinIO, Apache Doris 3.x.

**Spec:** `docs/requirements.md`, `docs/architecture.md`, `docs/data-model.md`, `docs/ui-pages.md`, `docs/superpowers/plans/2026-11-30-datapivot-roadmap.md`

## Global Constraints

- Python 3.12 inside containers; Node 24; pnpm 11.
- PostgreSQL 16, MySQL 8.4, Redis 7, MinIO; Apache Doris 3.x latest stable (verify and pin in Task 2).
- No floating `latest` image tags in committed Compose files; all images pinned in `infra/versions.env`.
- UI text and docs in Chinese; code identifiers/API fields/DB columns in English.
- All secrets via `.env`; `.env.example` contains placeholders only. Never log passwords, JWT secrets, API keys, or full connection strings.
- Local accounts + JWT (access 15 min, refresh 7 days). No SSO in v1.
- Password hashing: Argon2id.
- All tests run without network access; infrastructure tests use the lite Compose stack.
- Windows 11 + Docker Desktop (WSL2) must work; use named volumes and forward-slash paths in scripts.
- The repo is independent; do not modify `../pa` or any sibling project.

## Review Focus

Each line must be covered by a test in the owning task:

1. **Docker Desktop resource/port conflicts** — `make up-infra-lite` must fail fast with a clear message if required ports are occupied or Docker memory is below the documented floor. (Task 3)
2. **Secret leakage** — readiness errors, login failures, and audit records must not contain passwords, JWT secrets, or full DB URLs; logs must mask credentials. (Tasks 4, 6, 8)
3. **JWT expiry/refresh misuse** — an expired access token and a refresh token used as an access token must both be rejected with 401. (Task 6)
4. **Migration idempotency/rollback** — running `alembic upgrade head` twice is a no-op; `alembic downgrade base` then `upgrade head` succeeds. (Task 5)
5. **Permission bypass** — a viewer calling an admin endpoint must receive 403, and direct API calls must not rely on the UI hiding buttons. (Task 7)

## Prerequisites (verified on the target machine)

- Docker 27.5+ and Docker Compose v2.32+ (Docker Desktop, WSL2 backend).
- Node 24.16+ and pnpm 11.21+.
- uv 0.11+ (manages Python 3.12; host Python may be newer).
- GNU Make 4.4+, jq 1.6+, curl 8+ (Git Bash on Windows).
- Docker Desktop memory: ≥ 8 GB for lite; ≥ 14 GB for full.

---

## File Structure (M0)

```text
DataPivot/
  .editorconfig
  .env.example
  .gitignore
  Makefile
  README.md
  backend/
    pyproject.toml
    alembic.ini
    alembic/
      env.py
      script.py.mako
      versions/0001_base_auth.py
    app/
      __init__.py
      main.py
      config.py
      db.py
      redis.py
      logging.py
      errors.py
      openapi.py
      deps.py
      models/
        __init__.py
        base.py
        user.py
        role.py
        permission.py
        audit.py
        system_setting.py
      security/
        __init__.py
        passwords.py
        jwt.py
        rbac.py
      modules/
        __init__.py
        admin/
          __init__.py
          router.py
          health.py
        auth/
          __init__.py
          schemas.py
          service.py
          router.py
        users/
          __init__.py
          schemas.py
          service.py
          router.py
      audit/
        __init__.py
        service.py
        middleware.py
      seed.py
    tests/
      conftest.py
      unit/
        test_placeholder.py
        test_health.py
        test_auth.py
        test_rbac.py
        test_audit.py
        test_migrations.py
  frontend/
    package.json
    tsconfig.json
    tsconfig.node.json
    vite.config.ts
    eslint.config.js
    .prettierrc
    index.html
    src/
      main.tsx
      app/
        router.tsx
        providers.tsx
        layout/
          AppLayout.tsx
          Sidebar.tsx
          Topbar.tsx
      api/
        client.ts
        generated.ts
        contract.test.ts
      features/
        auth/
          LoginPage.tsx
          authStore.ts
          ProtectedRoute.tsx
          LoginPage.test.tsx
      styles/
        theme.ts
        global.css
    tests/
      e2e/m0.spec.ts
      playwright.config.ts
  infra/
    versions.env
    compose/
      compose.yaml
      compose.lite.yaml
    postgres/init/001_extensions.sql
    mysql/init/001_source_db.sql
    doris/fe.conf
    doris/be.conf
  scripts/
    check-versions.sh
    wait-for.sh
    smoke-infra.sh
    smoke-m0.sh
    gen-api.sh
    preflight.sh
  docs/
    adr/0001-infrastructure-versions.md
    runbooks/m0-verification.md
```

---

## Task 1: Repository Toolchain and Quality Gates

**Files:**
- Create: `.gitignore`, `.editorconfig`, `.env.example`, `Makefile`
- Create: `backend/pyproject.toml`
- Create: `frontend/package.json`, `frontend/tsconfig.json`, `frontend/tsconfig.node.json`, `frontend/vite.config.ts`, `frontend/eslint.config.js`, `frontend/.prettierrc`, `frontend/index.html`
- Create: `backend/app/__init__.py`, `backend/tests/unit/test_placeholder.py`, `frontend/src/main.tsx`

**Interfaces:**
- Make targets: `bootstrap`, `lint`, `typecheck`, `test-backend`, `test-frontend`, `test`, `up-infra-lite`, `down`, `api-client`, `smoke-m0`, `e2e-m0`, `ci`.
- Backend dependencies: `fastapi`, `uvicorn[standard]`, `sqlalchemy>=2`, `alembic`, `psycopg[binary]`, `pydantic>=2`, `pydantic-settings`, `redis`, `structlog`, `argon2-cffi`, `python-multipart`, `httpx`.
- Dev dependencies: `pytest`, `pytest-asyncio`, `pytest-cov`, `ruff`, `mypy`.
- Frontend scripts: `dev`, `build`, `lint`, `format`, `typecheck`, `test`.

- [ ] **Step 1: Create the root and backend toolchain files**

`.gitignore` must include: `.env`, `__pycache__/`, `.venv/`, `node_modules/`, `dist/`, `coverage/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `*.pyc`, `openapi.json`, `playwright-report/`, `test-results/`, `infra/data/`.

`backend/pyproject.toml` must declare `requires-python = ">=3.12,<3.13"`, the dependencies above, and `[tool.ruff]` with `line-length = 100`, `target-version = "py312"`, `select = ["E","F","I","UP","B","SIM"]`.

`Makefile` targets:

```make
bootstrap: ## install backend + frontend deps
	cd backend && uv sync --all-extras
	cd frontend && pnpm install

lint:
	cd backend && uv run ruff check app tests
	cd frontend && pnpm lint

typecheck:
	cd backend && uv run mypy app
	cd frontend && pnpm typecheck

test-backend:
	cd backend && uv run pytest -q

test-frontend:
	cd frontend && pnpm test --run

test: test-backend test-frontend

up-infra-lite:
	docker compose -f infra/compose/compose.yaml -f infra/compose/compose.lite.yaml --env-file .env up -d

down:
	docker compose -f infra/compose/compose.yaml -f infra/compose/compose.lite.yaml --env-file .env down

api-client:
	bash scripts/gen-api.sh

smoke-m0:
	bash scripts/smoke-m0.sh

e2e-m0:
	cd frontend && pnpm exec playwright test --config=tests/playwright.config.ts tests/e2e/m0.spec.ts

ci: lint typecheck test
```

- [ ] **Step 2: Create the frontend toolchain files**

`frontend/package.json` must pin React 19, AntD 5, React Router 7, TanStack Query 5, Zustand 5, Vite, TypeScript, ESLint, Prettier, Vitest, Testing Library, Playwright, `openapi-typescript`, `openapi-fetch`.

`frontend/vite.config.ts` must set `server.port = 5173`, `server.proxy = { "/api": "http://localhost:8000" }`, and the React plugin.

- [ ] **Step 3: Install dependencies**

Run: `make bootstrap`
Expected: `uv sync` and `pnpm install` both exit 0.

- [ ] **Step 4: Verify lint and test commands**

Run: `make lint`
Expected: exit 0.

Run: `make test-backend` and `make test-frontend`
Expected: exit 0; `test_placeholder.py` contains `def test_placeholder(): assert True`.

- [ ] **Step 5: Commit**

```bash
git add .
git commit -m "chore: bootstrap DataPivot toolchain"
```

---

## Task 2: Pin Infrastructure Versions

**Files:**
- Create: `infra/versions.env`
- Create: `docs/adr/0001-infrastructure-versions.md`
- Create: `scripts/check-versions.sh`

**Interfaces:**
- `infra/versions.env` exports: `POSTGRES_IMAGE`, `MYSQL_IMAGE`, `REDIS_IMAGE`, `MINIO_IMAGE`, `DORIS_FE_IMAGE`, `DORIS_BE_IMAGE`, `DOLPHINSCHEDULER_IMAGE`.
- `scripts/check-versions.sh` exits 0 only when every image can be inspected via `docker manifest inspect`.

- [ ] **Step 1: Probe candidate stable images**

Run:

```bash
docker manifest inspect postgres:16-alpine >/dev/null
docker manifest inspect mysql:8.4 >/dev/null
docker manifest inspect redis:7-alpine >/dev/null
docker manifest inspect minio/minio:latest >/dev/null
```

For Doris and DolphinScheduler, consult the official Docker Hub tags and pick the latest stable 3.x tags. Record the exact tags and the date checked.

- [ ] **Step 2: Write `infra/versions.env`**

```bash
POSTGRES_IMAGE=postgres:16-alpine
MYSQL_IMAGE=mysql:8.4
REDIS_IMAGE=redis:7-alpine
MINIO_IMAGE=minio/minio:REPLACE_WITH_PINNED_RELEASE
DORIS_FE_IMAGE=apache/doris:REPLACE_WITH_PINNED_FE_TAG
DORIS_BE_IMAGE=apache/doris:REPLACE_WITH_PINNED_BE_TAG
DOLPHINSCHEDULER_IMAGE=apache/dolphinscheduler:REPLACE_WITH_PINNED_DS_TAG
```

- [ ] **Step 3: Write the ADR**

`docs/adr/0001-infrastructure-versions.md` must record: image tags, source (Docker Hub/official docs), why chosen, known constraints (amd64, memory), and the upgrade procedure (probe → update versions.env → run compose smoke → update ADR).

- [ ] **Step 4: Verify version pins**

Run: `bash scripts/check-versions.sh`
Expected: each image prints `OK <image>` and the script exits 0.

- [ ] **Step 5: Commit**

```bash
git add infra/versions.env docs/adr/0001-infrastructure-versions.md scripts/check-versions.sh
git commit -m "chore: pin local infrastructure image versions"
```

---

## Task 3: Compose Lite Infrastructure

**Files:**
- Create: `infra/compose/compose.yaml`
- Create: `infra/compose/compose.lite.yaml`
- Create: `infra/postgres/init/001_extensions.sql`
- Create: `infra/mysql/init/001_source_db.sql`
- Create: `infra/doris/fe.conf`
- Create: `infra/doris/be.conf`
- Create: `scripts/wait-for.sh`
- Create: `scripts/smoke-infra.sh`
- Create: `scripts/preflight.sh`
- Modify: `.env.example`

**Interfaces:**
- Services: `postgres` (5432), `mysql` (3306), `redis` (6379), `minio` (9000/9001), `doris-fe` (8030/9030), `doris-be` (8040).
- Named volumes: `pgdata`, `mysqldata`, `miniodata`, `doris-fe-meta`, `doris-be-storage`.
- `scripts/smoke-infra.sh` checks: `pg_isready`, `mysqladmin ping`, `redis-cli ping`, MinIO `/minio/health/live`, Doris FE `/api/bootstrap`, Doris BE `/api/health`.

- [ ] **Step 1: Write preflight checks**

`scripts/preflight.sh` must:

- Verify `docker --version` and `docker compose version` succeed.
- Read Docker memory from `docker info`; require `>= 8` GB for lite and `>= 14` GB for full; print a clear Chinese error and exit 1 otherwise.
- Check ports 5432, 3306, 6379, 9000, 9001, 8030, 9030, 8040 are free (or owned by this Compose project).

- [ ] **Step 2: Write Compose files**

`compose.yaml` defines the shared network and volumes. `compose.lite.yaml` defines the six services with pinned images (via `${POSTGRES_IMAGE}` etc.), healthchecks, restart policies, and the named volumes.

Doris requires a fixed network with static addresses so FE and BE can register. Use a dedicated bridge network with a documented subnet (for example `172.28.0.0/24`), `doris-fe` at `172.28.0.10`, `doris-be` at `172.28.0.11`, and environment variables:

```yaml
doris-fe:
  environment:
    - FE_SERVERS=fe1:172.28.0.10:9010
    - FE_ID=1
doris-be:
  environment:
    - FE_SERVERS=fe1:172.28.0.10:9010
    - BE_ADDR=172.28.0.11:9050
```

If the pinned Doris image uses different variable names, document the actual names in the ADR and update this task before committing.

- [ ] **Step 3: Write init SQL**

`infra/postgres/init/001_extensions.sql`:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE DATABASE datapivot_test;
```

`infra/mysql/init/001_source_db.sql` creates `datapivot_source` and a `datapivot_src` user with the password from `MYSQL_SOURCE_PASSWORD`.

- [ ] **Step 4: Start and verify infrastructure**

Run: `cp .env.example .env && bash scripts/preflight.sh && make up-infra-lite`
Expected: all six services become healthy within 5 minutes.

Run: `bash scripts/smoke-infra.sh`
Expected: every check prints `OK <service>`; exit 0.

- [ ] **Step 5: Verify teardown and restart**

Run: `make down && make up-infra-lite && bash scripts/smoke-infra.sh`
Expected: same checks pass; no orphan containers (`docker compose ps` shows only the six services).

- [ ] **Step 6: Commit**

```bash
git add infra scripts/preflight.sh scripts/wait-for.sh scripts/smoke-infra.sh .env.example
git commit -m "feat: add lite infrastructure compose stack"
```

---

## Task 4: Backend Skeleton and Health Endpoints

**Files:**
- Create: `backend/app/main.py`, `backend/app/config.py`, `backend/app/db.py`, `backend/app/redis.py`, `backend/app/logging.py`, `backend/app/errors.py`, `backend/app/deps.py`
- Create: `backend/app/modules/admin/router.py`, `backend/app/modules/admin/health.py`
- Create: `backend/tests/conftest.py`, `backend/tests/unit/test_health.py`

**Interfaces:**
- `Settings` (pydantic-settings) fields: `app_env`, `app_version`, `secret_key`, `database_url`, `redis_url`, `cors_origins`, `jwt_access_ttl_minutes`, `jwt_refresh_ttl_days`, `doris_host`, `doris_port`, `doris_user`, `doris_password`, `mysql_source_url`, `minio_endpoint`, `minio_access_key`, `minio_secret_key`, `minio_bucket`, `scheduler_adapter`.
- `get_settings() -> Settings` is `lru_cache`d.
- `get_db() -> Generator[Session, None, None]`.
- `get_redis() -> Redis`.
- `create_app() -> FastAPI`.
- `GET /healthz -> {"status":"ok","service":"datapivot-api","version":str}`.
- `GET /readyz -> {"status":"ok","checks":{...}}` or 503 with failing checks.

- [ ] **Step 1: Write the failing health tests**

`backend/tests/unit/test_health.py`:

```python
from fastapi.testclient import TestClient
from app.main import create_app

def test_healthz():
    client = TestClient(create_app())
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_readyz_reports_dependencies(monkeypatch):
    client = TestClient(create_app())
    response = client.get("/readyz")
    assert response.status_code in (200, 503)
    body = response.json()
    assert "checks" in body
    assert "database" in body["checks"]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/unit/test_health.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.main'`.

- [ ] **Step 3: Implement config, DB, Redis, logging, errors, and app factory**

Requirements:

- `Settings` reads `.env` from the repo root and environment variables; `secret_key` has no default and must be at least 32 characters.
- `logging.py` configures structlog JSON output with `trace_id`, `user_id`, `agent_run_id` fields when present; a redaction filter replaces password/secret/token values with `***`.
- `errors.py` defines `ProblemDetail` and an exception handler returning `application/problem+json` with `code`, `message`, `details`, `trace_id`.
- `create_app()` registers CORS from `cors_origins`, the admin router, and the exception handler.
- `/readyz` checks PostgreSQL (`SELECT 1`), Redis (`PING`), Doris (`SELECT 1` via a small MySQL-protocol client or `httpx` to FE), MinIO (`bucket_exists`). In `app_env=test`, dependency checks may be overridden via dependency injection; production code must perform real checks.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/unit/test_health.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app backend/tests
git commit -m "feat: add backend skeleton and health endpoints"
```

---

## Task 5: Base Database Models and Migration

**Files:**
- Create: `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako`, `backend/alembic/versions/0001_base_auth.py`
- Create: `backend/app/models/base.py`, `user.py`, `role.py`, `permission.py`, `audit.py`, `system_setting.py`, `__init__.py`
- Create: `backend/tests/unit/test_migrations.py`

**Interfaces:**
- `Base` is SQLAlchemy `DeclarativeBase` with `created_at`/`updated_at` mixin.
- Tables: `users`, `roles`, `permissions`, `role_permissions`, `user_roles`, `audit_logs`, `system_settings`.
- `users`: `id` UUID PK, `username` unique, `password_hash`, `display_name`, `email`, `is_active`, timestamps.
- `audit_logs`: `id`, `actor_type`, `actor_id`, `action`, `resource_type`, `resource_id`, `before` JSONB, `after` JSONB, `ip`, `user_agent`, `trace_id`, `created_at`.

- [ ] **Step 1: Write the failing migration test**

`backend/tests/unit/test_migrations.py` uses a dedicated PostgreSQL database from `TEST_DATABASE_URL` and an `alembic_runner` fixture defined in `backend/tests/conftest.py`. The fixture must create a dedicated test database/schema, run Alembic migrations with the test URL, expose `upgrade(rev)`, `downgrade(rev)`, and `table_names()`, and drop the test database/schema on teardown.

```python
def test_upgrade_creates_auth_tables(alembic_runner):
    alembic_runner.upgrade("head")
    tables = alembic_runner.table_names()
    assert {"users", "roles", "permissions", "role_permissions", "user_roles",
            "audit_logs", "system_settings"} <= set(tables)

def test_upgrade_is_idempotent(alembic_runner):
    alembic_runner.upgrade("head")
    alembic_runner.upgrade("head")

def test_downgrade_then_upgrade(alembic_runner):
    alembic_runner.upgrade("head")
    alembic_runner.downgrade("base")
    alembic_runner.upgrade("head")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && uv run pytest tests/unit/test_migrations.py -q`
Expected: FAIL because the migration and fixture do not exist.

- [ ] **Step 3: Implement models and migration**

Create the models with the exact columns above. Add indexes on `users.username`, `audit_logs.created_at`, `audit_logs.trace_id`. The migration must also `CREATE EXTENSION IF NOT EXISTS vector` and `pg_trgm`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/unit/test_migrations.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/alembic backend/alembic.ini backend/app/models backend/tests
git commit -m "feat: add base auth and audit schema"
```

---

## Task 6: Authentication and JWT

**Files:**
- Create: `backend/app/security/passwords.py`, `jwt.py`, `rbac.py`
- Create: `backend/app/modules/auth/schemas.py`, `service.py`, `router.py`
- Modify: `backend/app/main.py`
- Create: `backend/tests/unit/test_auth.py`

**Interfaces:**
- `hash_password(password: str) -> str` (Argon2id).
- `verify_password(password: str, password_hash: str) -> bool`.
- `create_access_token(subject: str, roles: list[str], permissions: list[str]) -> str`.
- `create_refresh_token(subject: str) -> str`.
- `decode_token(token: str, expected_type: Literal["access","refresh"]) -> TokenPayload`.
- `POST /api/v1/auth/login` body `{"username": str, "password": str}` → `{"access_token": str, "refresh_token": str, "token_type": "bearer", "expires_in": int}`.
- `POST /api/v1/auth/refresh` body `{"refresh_token": str}` → same token response.
- `GET /api/v1/auth/me` → `{"id","username","display_name","roles":[],"permissions":[]}`.

- [ ] **Step 1: Write failing auth tests**

Tests must cover:

```python
def test_login_success(client, seeded_user):
    response = client.post("/api/v1/auth/login", json={"username": "ops", "password": "123456"})
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"

def test_login_wrong_password(client, seeded_user):
    response = client.post("/api/v1/auth/login", json={"username": "ops", "password": "wrong"})
    assert response.status_code == 401

def test_access_token_required(client):
    assert client.get("/api/v1/auth/me").status_code == 401

def test_refresh_token_cannot_be_used_as_access(client, seeded_user):
    tokens = login(client, "ops")
    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"})
    assert response.status_code == 401

def test_expired_access_token_rejected(client, expired_access_token):
    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_access_token}"})
    assert response.status_code == 401
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/unit/test_auth.py -q`
Expected: FAIL (routes/security not implemented).

- [ ] **Step 3: Implement security and auth endpoints**

Requirements:

- Argon2id via `argon2-cffi`; never log passwords or hashes.
- JWT claims: `sub`, `type`, `roles`, `permissions`, `iat`, `exp`, `jti`.
- Access TTL from settings (default 15 min); refresh TTL default 7 days.
- Login looks up the user, verifies password, rejects inactive users with 401, and records an audit entry (Task 8 provides the service; use a no-op stub if Task 8 is not yet implemented, then replace).
- `/auth/me` loads the user and their roles/permissions from the database, not just the token.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/unit/test_auth.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/security backend/app/modules/auth backend/tests/unit/test_auth.py
git commit -m "feat: add JWT authentication"
```

---

## Task 7: RBAC, Users, Roles, and Seed

**Files:**
- Create: `backend/app/security/rbac.py` (extend from Task 6)
- Create: `backend/app/modules/users/schemas.py`, `service.py`, `router.py`
- Create: `backend/app/seed.py`
- Create: `backend/tests/unit/test_rbac.py`

**Interfaces:**
- Permission codes: `ops:read`, `ops:approve`, `dev:write`, `governance:write`, `metric:write`, `service:write`, `system:admin`, `qa:ask`, `knowledge:write`.
- `require_permission(code: str)` FastAPI dependency → 403 when missing.
- `GET /api/v1/users` (system:admin), `POST /api/v1/users` (system:admin), `GET /api/v1/roles` (system:admin).
- `python -m app.seed` creates roles/permissions and five users from env/seed defaults.

- [ ] **Step 1: Write failing RBAC tests**

```python
def test_viewer_cannot_list_users(client, viewer_token):
    response = client.get("/api/v1/users", headers={"Authorization": f"Bearer {viewer_token}"})
    assert response.status_code == 403

def test_admin_can_list_users(client, admin_token):
    response = client.get("/api/v1/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    assert {u["username"] for u in response.json()["items"]} >= {"admin", "ops", "engineer", "analyst", "viewer"}

def test_seed_is_idempotent(seed_runner):
    seed_runner()
    seed_runner()
    assert seed_runner.user_count() == 5
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/unit/test_rbac.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement RBAC and seed**

Role → permission mapping (v1):

| Role | Permissions |
|---|---|
| `admin` | all |
| `ops` | `ops:read`, `ops:approve`, `qa:ask` |
| `engineer` | `dev:write`, `governance:write`, `metric:write`, `service:write`, `qa:ask` |
| `analyst` | `metric:write`, `service:write`, `qa:ask` |
| `viewer` | `qa:ask` |

Seed users: `admin`, `ops`, `engineer`, `analyst`, `viewer`, all with password `123456` by default; allow `SEED_PASSWORD` override. Seed must be idempotent (upsert by username/role code).

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/unit/test_rbac.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/security/rbac.py backend/app/modules/users backend/app/seed.py backend/tests/unit/test_rbac.py
git commit -m "feat: add RBAC and seed users"
```

---

## Task 8: Audit Logging and Trace IDs

**Files:**
- Create: `backend/app/audit/service.py`, `backend/app/audit/middleware.py`
- Modify: `backend/app/main.py`, `backend/app/modules/auth/service.py`
- Create: `backend/tests/unit/test_audit.py`

**Interfaces:**
- `AuditService.record(actor_type, actor_id, action, resource_type, resource_id, before=None, after=None, ip=None, user_agent=None, trace_id=None) -> None`.
- `TraceIdMiddleware` reads `X-Request-ID` or generates a UUID, sets `request.state.trace_id`, and returns the header.
- Login success/failure and user creation write audit records.

- [ ] **Step 1: Write failing audit tests**

```python
def test_login_writes_audit(client, seeded_user, db_session):
    client.post("/api/v1/auth/login", json={"username": "ops", "password": "123456"})
    rows = db_session.execute(text("SELECT action, actor_type FROM audit_logs")).all()
    assert ("auth.login", "user") in rows

def test_trace_id_header(client):
    response = client.get("/healthz", headers={"X-Request-ID": "trace-123"})
    assert response.headers["X-Request-ID"] == "trace-123"

def test_audit_redacts_secrets(client, seeded_user, db_session):
    client.post("/api/v1/auth/login", json={"username": "ops", "password": "123456"})
    payload = db_session.execute(text("SELECT after FROM audit_logs WHERE action='auth.login'")).scalar_one()
    assert "123456" not in str(payload)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/unit/test_audit.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement audit and middleware**

- Audit writes are synchronous within the request transaction; failures must not break the business action but must be logged.
- `before`/`after` payloads pass through a redaction function that removes keys matching `password`, `secret`, `token`, `key`, `authorization`.
- Add indexes on `audit_logs.created_at` and `trace_id` (already in Task 5).

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/unit/test_audit.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/audit backend/app/main.py backend/app/modules/auth/service.py backend/tests/unit/test_audit.py
git commit -m "feat: add audit logging and trace ids"
```

---

## Task 9: Frontend Shell and Login

**Files:**
- Create: `frontend/src/main.tsx`, `frontend/src/app/router.tsx`, `frontend/src/app/providers.tsx`, `frontend/src/app/layout/AppLayout.tsx`, `Sidebar.tsx`, `Topbar.tsx`
- Create: `frontend/src/api/client.ts`
- Create: `frontend/src/features/auth/LoginPage.tsx`, `authStore.ts`, `ProtectedRoute.tsx`, `LoginPage.test.tsx`
- Create: `frontend/src/styles/theme.ts`, `global.css`
- Modify: `frontend/index.html`

**Interfaces:**
- Routes: `/login`, `/ops`, `/dev/integration`, `/assets/dashboard`; `/` redirects by role.
- `useAuthStore`: `{ user, accessToken, refreshToken, login(username, password), logout(), loadMe() }`.
- `ProtectedRoute` redirects unauthenticated users to `/login` and unauthorized users to `/403`.
- Login failure shows a Chinese error; success stores tokens and routes by role.

- [ ] **Step 1: Write the failing login component test**

`frontend/src/features/auth/LoginPage.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { LoginPage } from "./LoginPage";

it("submits username and password", async () => {
  const onSubmit = vi.fn();
  render(<MemoryRouter><LoginPage onSubmit={onSubmit} /></MemoryRouter>);
  await userEvent.type(screen.getByLabelText("用户名"), "ops");
  await userEvent.type(screen.getByLabelText("密码"), "123456");
  await userEvent.click(screen.getByRole("button", { name: "登录" }));
  expect(onSubmit).toHaveBeenCalledWith({ username: "ops", password: "123456" });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && pnpm test --run src/features/auth/LoginPage.test.tsx`
Expected: FAIL (component missing).

- [ ] **Step 3: Implement the frontend shell**

Requirements:

- AntD `ConfigProvider` with the theme tokens from `docs/ui-pages.md` §3.2 (primary `#0F6B5C`, dark sider `#0B1F1A`).
- Login page: product name, subtitle, username/password, error alert, demo account hint only when `VITE_SHOW_DEMO_ACCOUNTS=true`.
- `AppLayout`: dark sider with menu groups (运维/数据开发/数据治理/数据资产/AI 中台/系统); topbar with breadcrumb and user menu (退出登录); content area with placeholder pages.
- `api/client.ts`: `openapi-fetch` client with base URL `/api/v1`, attaches Bearer token, on 401 clears auth and redirects to `/login`.
- Token storage in `localStorage` for the reference implementation; document the XSS tradeoff in `docs/architecture.md` (follow-up note).

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && pnpm test --run src/features/auth/LoginPage.test.tsx`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src frontend/index.html
git commit -m "feat: add frontend shell and login"
```

---

## Task 10: OpenAPI Client Generation and Quality Gate

**Files:**
- Create: `backend/app/openapi.py`
- Create: `scripts/gen-api.sh`
- Create: `frontend/src/api/generated.ts` (generated)
- Create: `frontend/src/api/contract.test.ts`
- Create: `.github/workflows/ci.yml` (optional but recommended)
- Modify: `Makefile`

**Interfaces:**
- `python -m app.openapi` writes `openapi.json` to stdout.
- `scripts/gen-api.sh` produces `frontend/src/api/generated.ts` and fails if the backend OpenAPI export fails.
- `make api-client` runs the script; `make ci` runs lint/typecheck/test.

- [ ] **Step 1: Write the failing contract check**

`frontend/src/api/contract.test.ts`:

```ts
import { describe, expect, it, expectTypeOf } from "vitest";
import type { paths } from "./generated";

describe("generated API contract", () => {
  it("exposes auth login", () => {
    expectTypeOf<paths["/api/v1/auth/login"]["post"]>().not.toBeNever();
  });
});
```

Run: `cd frontend && pnpm test --run src/api/contract.test.ts`
Expected: FAIL because `generated.ts` is empty.

- [ ] **Step 2: Implement OpenAPI export and generation**

`backend/app/openapi.py`:

```python
from app.main import create_app
import json, sys

def main() -> None:
    app = create_app()
    json.dump(app.openapi(), sys.stdout, ensure_ascii=False, indent=2)
```

`scripts/gen-api.sh`:

```bash
set -euo pipefail
cd "$(dirname "$0")/.."
(cd backend && uv run python -m app.openapi > ../openapi.json)
cd frontend && pnpm exec openapi-typescript ../openapi.json -o src/api/generated.ts
```

- [ ] **Step 3: Run generation and typecheck**

Run: `make api-client && make typecheck`
Expected: exit 0; `generated.ts` contains auth paths.

- [ ] **Step 4: Run the contract test**

Run: `cd frontend && pnpm test --run src/api/contract.test.ts`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/openapi.py scripts/gen-api.sh frontend/src/api/generated.ts frontend/src/api/contract.test.ts Makefile
git commit -m "chore: generate typed API client from OpenAPI"
```

---

## Task 11: M0 Smoke and E2E Acceptance

**Files:**
- Create: `scripts/smoke-m0.sh`
- Create: `frontend/tests/playwright.config.ts`, `frontend/tests/e2e/m0.spec.ts`

**Interfaces:**
- `make smoke-m0` requires `make up-lite` running; checks `/healthz`, `/readyz`, login for all five roles, `/auth/me`, frontend HTTP 200.
- Playwright test: login as `ops`, see 运维驾驶舱 placeholder, logout.

- [ ] **Step 1: Write the Playwright test**

```ts
import { test, expect } from "@playwright/test";

test("ops can log in and log out", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("用户名").fill("ops");
  await page.getByLabel("密码").fill("123456");
  await page.getByRole("button", { name: "登录" }).click();
  await expect(page).toHaveURL(/\/ops/);
  await expect(page.getByText("运维驾驶舱")).toBeVisible();
  await page.getByRole("button", { name: /ops/ }).click();
  await page.getByText("退出登录").click();
  await expect(page).toHaveURL(/\/login/);
});
```

- [ ] **Step 2: Write the smoke script**

`scripts/smoke-m0.sh` uses `curl` and `jq`:

1. `GET http://localhost:8000/healthz` → 200, `status=ok`.
2. `GET http://localhost:8000/readyz` → 200.
3. For each user in `admin ops engineer analyst viewer`: login, assert 200 and non-empty `access_token`; call `/auth/me`, assert username.
4. `GET http://localhost:5173/` → 200.
5. Print `M0 SMOKE OK`.

- [ ] **Step 3: Run the full M0 stack and smoke**

Run:

```bash
make up-infra-lite
cd backend && uv run alembic upgrade head && uv run python -m app.seed
cd .. && (cd backend && uv run uvicorn app.main:app --port 8000 &) && (cd frontend && pnpm dev &)
bash scripts/smoke-m0.sh
```

Expected: `M0 SMOKE OK`.

- [ ] **Step 4: Run Playwright**

Run: `make e2e-m0`
Expected: 1 passed.

- [ ] **Step 5: Commit**

```bash
git add scripts/smoke-m0.sh frontend/tests
git commit -m "test: add M0 smoke and login e2e"
```

---

## Task 12: M0 Final Verification and Tag

**Files:**
- Modify: `README.md` status (implementation started; M0 done)
- Create: `docs/runbooks/m0-verification.md`

**Steps:**

- [ ] **Step 1: Clean-slate verification**

Run:

```bash
make down
cp .env.example .env
make up-infra-lite
cd backend && uv run alembic upgrade head && uv run python -m app.seed
cd .. && make smoke-m0 && make ci
```

Expected: all commands exit 0; smoke prints `M0 SMOKE OK`; `make ci` green.

- [ ] **Step 2: Record verification evidence**

`docs/runbooks/m0-verification.md` must include: date, Docker/OS versions, commands run, outputs (redacted), known warnings (Doris startup time, WSL memory), and the next step (M1 plan).

- [ ] **Step 3: Commit and tag**

```bash
git add README.md docs/runbooks/m0-verification.md
git commit -m "docs: record M0 verification"
git tag m0-foundation
```

---

## Self-Review

**Spec coverage (M0):**

- Repo independence: Task 1 + root `.gitignore`; parent repo already ignores `DataPivot/`.
- Local infrastructure: Tasks 2–3.
- Backend skeleton/health: Task 4.
- Auth/RBAC/audit: Tasks 5–8.
- Frontend shell/login: Task 9.
- API contract/quality gates: Tasks 1, 10.
- Smoke/E2E: Task 11.
- M0 acceptance: Task 12.

**Deferred to later plans:** ingestion, warehouse, governance, metrics, data services, dashboards, agent runtime, model gateway, RAG, Q&A, DolphinScheduler adapter.

**Open risk:** Doris image environment variables and health endpoints vary by version; Task 2/3 must verify against the pinned image before committing. If the official image cannot start reliably on Docker Desktop, fall back to the documented all-in-one/test configuration and record the decision in the ADR; do not silently switch to ClickHouse or DuckDB because the user explicitly chose Doris.
