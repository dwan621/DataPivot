> **范围变更（2026-12-01）**：项目已收缩为纯数据中台，M2/M3 的 AI/Agent 内容已移除；本文中的 AI 相关表述仅作历史记录。

# DataPivot M1 Data Platform Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the M1 data-platform vertical slice: synthetic telecom project-operations source data flows through MySQL/CSV ingestion into Doris ODS/DWD/DWS/ADS, with catalog, lineage, quality, metrics, data services and a preset dashboard, all visible in the frontend.

**Architecture:** Extend the existing modular-monolith FastAPI app with `catalog`, `ingestion`, `warehouse`, `governance`, `metrics`, `service_gateway`, and `dashboard` modules; add `integrations/` adapters for MySQL source, Doris, object storage, SQL guard and a scheduler protocol; add Celery workers for ingestion/ETL/quality. PostgreSQL stores metadata; Doris stores the warehouse layers; MinIO is the target object store, with a `LocalObjectStore` fallback so M1 tests and lite development work while the MinIO image is blocked.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Celery, Pydantic 2, sqlglot, pandas, openpyxl, Faker, httpx, cryptography; PostgreSQL 16 + pgvector, MySQL 8.4, Apache Doris 3.1.4, Redis 7, MinIO (S3 API); React 19, Ant Design 5, ECharts, React Flow.

**Spec:** `docs/requirements.md` §5.1–5.6, `docs/architecture.md` §4–5, `docs/data-model.md`, `docs/ui-pages.md` §4.7–4.14, `.taskmaster/tasks/tasks.json` tasks 4–16.

## Global Constraints

- Python 3.12 in containers; Node 24; pnpm 11; no new runtime language.
- PostgreSQL 16 + pgvector, MySQL 8.4, Apache Doris 3.1.4, Redis 7, MinIO (S3 API).
- **MinIO is currently unavailable.** All object-storage code goes through an `ObjectStore` protocol; `OBJECT_STORE=local` is the default for M1 local tests, `OBJECT_STORE=minio` is used when the user supplies `MINIO_IMAGE`. No code may import the MinIO client outside `MinioObjectStore`.
- Money `DECIMAL(18,2)`; rates `DECIMAL(9,4)` (0–1); dates `YYYY-MM-DD`; timestamps `YYYY-MM-DD HH:MM:SS` UTC.
- Synthetic data only; seed `20261130`; generic organization/customer names.
- All API routes under `/api/v1`; errors use `application/problem+json` with `code`, `message`, `details`, `trace_id`.
- Existing M0 contracts must not break: `/healthz`, `/readyz`, `/api/v1/auth/*`, `/api/v1/users`, `/api/v1/roles`.
- Doris SQL is read-only in preview/agent paths; ETL allows only `INSERT INTO <target> SELECT ...`; DDL is executed only by the warehouse module.
- Every write endpoint requires an existing RBAC permission code; add `catalog:read`, `catalog:write`, `metric:read` in the M1 seed update.
- Tests use fakes for Doris/MySQL source/object storage; tests marked `@pytest.mark.integration` may use real Docker services.
- Do not commit secrets; `.env` stays gitignored. The MinIO blocker must remain visible in `/readyz` until a real MinIO image is configured.

## Review Focus

1. **Incremental watermark gaps/duplicates** — a source row updated during extraction must not be lost or double-loaded on rerun; test in Task 4.
2. **SQL guard bypass** — preview must reject DDL/DML/multi-statement; ETL must accept only `INSERT INTO ... SELECT`; test in Task 6.
3. **Lineage alias/CTE misresolution** — `WITH x AS (...) SELECT ...` and aliased joins must resolve to the real tables; test in Task 7.
4. **Metric filter injection** — arbitrary SQL in dimension/filter values must be rejected; test in Task 8.
5. **File encoding/schema inference** — UTF-8 BOM, GBK CSV and Excel files must parse with correct column types; test in Task 5.

---

## File Structure (M1)

```text
backend/
  app/
    demo_data/
      __init__.py
      generator.py             # deterministic synthetic source data
      names.py                 # generic Chinese org/customer/project name pools
    integrations/
      __init__.py
      mysql_source.py          # source DB introspection + extraction
      doris.py                 # Doris SQL + Stream Load
      doris_ddl.py             # ODS/DWD/DWS/ADS DDL builders
      object_store.py          # ObjectStore protocol + Local/Minio implementations
      sql_guard.py             # read-only / ETL SQL validation
      lineage.py               # sqlglot lineage parsing
      scheduler/
        __init__.py
        base.py                # SchedulerAdapter protocol + models
        local.py               # lite adapter (Celery + DB)
    modules/
      catalog/
        __init__.py
        models.py              # datasources, table_assets, column_assets, lineage_edges
        schemas.py
        service.py
        lineage_service.py
        router.py
      ingestion/
        __init__.py
        models.py              # ingestion_tasks, runs, watermarks, file_assets
        schemas.py
        service.py
        file_service.py
        router.py
      warehouse/
        __init__.py
        models.py              # warehouse_models, etl_tasks
        schemas.py
        service.py
        etl_service.py
        router.py
      governance/
        __init__.py
        models.py              # quality_rules, runs, results, standard_dicts/items
        schemas.py
        service.py
        quality.py
        router.py
      metrics/
        __init__.py
        models.py              # metrics, versions, dimensions, joins
        schemas.py
        service.py
        query.py
        router.py
      service_gateway/
        __init__.py
        models.py              # data_apis, api_keys, api_call_logs
        schemas.py
        service.py
        router.py
      dashboard/
        __init__.py
        models.py              # dashboards, dashboard_widgets
        schemas.py
        service.py
        router.py
    workers/
      __init__.py
      celery_app.py
      tasks_ingestion.py
      tasks_etl.py
      tasks_quality.py
  alembic/versions/
    0002_catalog_ingestion.py
    0003_warehouse_scheduler.py
    0004_governance_metrics_services.py
  tests/
    unit/
      test_demo_data.py
      test_object_store.py
      test_catalog.py
      test_doris_ddl.py
      test_doris_client.py
      test_sql_guard.py
      test_ingestion_service.py
      test_file_ingestion.py
      test_warehouse_etl.py
      test_lineage.py
      test_quality.py
      test_metric_query.py
      test_data_service.py
    integration/
      test_source_mysql.py
      test_doris_ingestion.py
      test_m1_e2e.py
scripts/
  generate_seed.py
infra/
  mysql/init/001_source_db.sql
frontend/src/features/
  integration/...
  warehouse/...
  catalog/...
  quality/...
  metrics/...
  services/...
  dashboard/...
frontend/tests/e2e/m1.spec.ts
docs/runbooks/m1-verification.md
```

---

## Task 1: Source MySQL Schema and Deterministic Seed

**Files:**
- Create: `infra/mysql/init/001_source_db.sql`
- Create: `backend/app/demo_data/__init__.py`, `backend/app/demo_data/names.py`, `backend/app/demo_data/generator.py`
- Create: `scripts/generate_seed.py`
- Create: `backend/tests/unit/test_demo_data.py`
- Modify: `backend/pyproject.toml` (add `faker>=30`)

**Interfaces:**
- `SeedConfig(scale: float = 1.0, months: int = 24, seed: int = 20261130)` dataclass.
- `SeedStats(orgs, customers, suppliers, projects, contracts, progress, settlements, payments, costs)`.
- `generate_seed(config: SeedConfig) -> tuple[dict[str, list[dict]], SeedStats]` returns rows keyed by source table name.
- `scripts/generate_seed.py --dsn <mysql-url> --scale 1.0 --months 24 --seed 20261130` truncates and reloads source tables.

- [ ] **Step 1: Write the failing seed test**

```python
from app.demo_data.generator import SeedConfig, generate_seed

def test_seed_is_reproducible_and_consistent():
    rows_a, stats_a = generate_seed(SeedConfig(scale=0.01, months=6, seed=20261130))
    rows_b, stats_b = generate_seed(SeedConfig(scale=0.01, months=6, seed=20261130))
    assert rows_a == rows_b
    assert stats_a == stats_b
    assert stats_a.projects >= 1
    assert all(float(row["budget_cost"]) >= 0 for row in rows_a["project"])
    project_ids = {row["project_id"] for row in rows_a["project"]}
    assert all(row["project_id"] in project_ids for row in rows_a["contract"])
    assert all(row["amount"] > 0 for row in rows_a["cost"])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && uv run pytest tests/unit/test_demo_data.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.demo_data'`.

- [ ] **Step 3: Create source DDL and generator**

`infra/mysql/init/001_source_db.sql` creates `datapivot_source` and the tables from `docs/data-model.md` §2: `org`, `customer`, `supplier`, `project`, `contract`, `subcontract`, `project_progress`, `settlement`, `payment`, `cost`. Use `VARCHAR` business IDs, `DECIMAL(18,2)` amounts, `DECIMAL(9,4)` progress, `DATE`/`DATETIME`, unique business keys, and FK indexes. All `CREATE TABLE` statements use `IF NOT EXISTS`.

`generator.py` uses only seeded `random` and the name pools in `names.py`. It generates:
- 5 regions, 20 orgs, 120 customers, 40 suppliers at scale 1.
- 100 projects, 500 contracts, 300 subcontracts, 50,000 progress rows, 20,000 settlements, 80,000 payments, 150,000 costs.
- `scale` multiplies entity counts (minimum 1 for dimension tables).
- `months` controls the date window ending at `2026-11-30`.
- `SeedConfig` is frozen; `generate_seed` must not use global random state.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && uv run pytest tests/unit/test_demo_data.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add infra/mysql/init/001_source_db.sql backend/app/demo_data backend/tests/unit/test_demo_data.py backend/pyproject.toml scripts/generate_seed.py
git commit -m "feat: add telecom project source schema and deterministic seed"
```

---

## Task 2: Catalog, Data Sources, Encryption and Object Store

**Files:**
- Create: `backend/app/security/secrets.py`
- Create: `backend/app/integrations/object_store.py`
- Create: `backend/app/modules/catalog/models.py`, `schemas.py`, `service.py`, `router.py`, `__init__.py`
- Create: `backend/alembic/versions/0002_catalog_ingestion.py`
- Create: `backend/tests/unit/test_object_store.py`, `backend/tests/unit/test_catalog.py`
- Modify: `backend/app/main.py`, `backend/app/seed.py`

**Interfaces:**
- `encrypt_secret(value: str) -> str`; `decrypt_secret(token: str) -> str` using Fernet derived from `SECRET_KEY` (SHA-256 → urlsafe base64).
- `ObjectStore` protocol: `put(key, data, content_type) -> str`, `get(key) -> bytes`, `delete(key) -> None`, `exists(key) -> bool`.
- `LocalObjectStore(root: Path)`; `MinioObjectStore(endpoint, access_key, secret_key, bucket, secure=False)`.
- `get_object_store() -> ObjectStore` selects `OBJECT_STORE` (`local` default, `minio` when configured).
- Endpoints:
  - `POST /api/v1/datasources` (catalog:write)
  - `GET /api/v1/datasources` (catalog:read)
  - `POST /api/v1/datasources/{id}/test` (catalog:write)
  - `POST /api/v1/catalog/sync` (catalog:write) — inspect MySQL information_schema and upsert `table_assets`/`column_assets`.
  - `GET /api/v1/catalog/tables`, `GET /api/v1/catalog/tables/{id}`, `GET /api/v1/catalog/search`.
- Models/tables: `datasources`, `table_assets`, `column_assets`, `lineage_edges`.

- [ ] **Step 1: Write the failing tests**

```python
from app.security.secrets import decrypt_secret, encrypt_secret

def test_secret_roundtrip():
    token = encrypt_secret("mysql-password")
    assert token != "mysql-password"
    assert decrypt_secret(token) == "mysql-password"

def test_local_object_store_roundtrip(tmp_path):
    from app.integrations.object_store import LocalObjectStore
    store = LocalObjectStore(tmp_path)
    key = store.put("a/b.csv", b"x,y\n1,2\n", "text/csv")
    assert store.exists(key)
    assert store.get(key) == b"x,y\n1,2\n"

def test_datasource_password_is_encrypted(client, admin_token):
    response = client.post("/api/v1/datasources", headers={"Authorization": f"Bearer {admin_token}"}, json={...})
    assert response.status_code == 201
    assert "password" not in response.json()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/unit/test_object_store.py tests/unit/test_catalog.py -q`
Expected: FAIL with missing modules/routes.

- [ ] **Step 3: Implement encryption, object store, catalog models/service/router**

Implement the interfaces above. `datasources.password_enc` is never returned. `POST /catalog/sync` uses `MySqlSource` (Task 4) or a minimal `information_schema` query in this task; if Task 4 is not landed, use a `MySqlIntrospector` function in `integrations/mysql_source.py` with `list_tables`/`get_columns` so Task 4 can extend it. Add `catalog:read`/`catalog:write` permission codes and role assignments in `app/seed.py`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/unit/test_object_store.py tests/unit/test_catalog.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/security/secrets.py backend/app/integrations/object_store.py backend/app/modules/catalog backend/alembic/versions/0002_catalog_ingestion.py backend/app/main.py backend/app/seed.py backend/tests
git commit -m "feat: add catalog, datasource encryption and object store"
```

---

## Task 3: Doris Client and ODS DDL/Stream Load

**Files:**
- Create: `backend/app/integrations/doris.py`, `backend/app/integrations/doris_ddl.py`
- Create: `backend/tests/unit/test_doris_ddl.py`, `backend/tests/unit/test_doris_client.py`

**Interfaces:**
- `DorisClient(settings: Settings)`:
  - `execute(sql: str, params: dict | None = None) -> list[dict]`
  - `execute_many(sql: str, rows: list[dict]) -> None`
  - `stream_load(table: str, rows: list[dict], columns: list[str]) -> int`
  - `table_exists(table: str) -> bool`
  - `create_table(ddl: str) -> None`
- `OdsColumnSpec(name: str, dtype: str, nullable: bool)`.
- `build_ods_ddl(table_name: str, columns: list[OdsColumnSpec], partition_column: str = "dt") -> str`.
- ODS DDL includes `ods_load_time DATETIME`, `ods_batch_id VARCHAR(64)`, `ods_source VARCHAR(64)`, `dt DATE NOT NULL`; `DUPLICATE KEY`, monthly dynamic partition, 4 buckets, `replication_num=1`.

- [ ] **Step 1: Write the failing tests**

```python
def test_ods_ddl_contains_required_metadata():
    ddl = build_ods_ddl("ods_project", [OdsColumnSpec("project_id", "VARCHAR(32)", False)])
    assert "ods_load_time" in ddl
    assert "ods_batch_id" in ddl
    assert "DUPLICATE KEY" in ddl
    assert "dynamic_partition" in ddl

def test_stream_load_posts_to_doris(httpx_mock):
    ...  # assert URL /api/{db}/{table}/_stream_load and label header
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/unit/test_doris_ddl.py tests/unit/test_doris_client.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement Doris client and DDL builder**

Use `httpx.Client` with `base_url=f"http://{settings.doris_host}:{settings.doris_http_port}"` for Stream Load, and `pymysql` for SQL on port 9030. Stream Load sends CSV/JSON with label `datapivot_{table}_{batch_id}` and returns the Doris response; raise `DorisError` when `Status != "Success"`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/unit/test_doris_ddl.py tests/unit/test_doris_client.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/integrations/doris.py backend/app/integrations/doris_ddl.py backend/tests/unit
git commit -m "feat: add Doris client and ODS DDL builder"
```

---

## Task 4: MySQL Full/Incremental Ingestion

**Files:**
- Create: `backend/app/integrations/mysql_source.py`
- Create: `backend/app/modules/ingestion/models.py`, `schemas.py`, `service.py`, `router.py`, `__init__.py`
- Create: `backend/app/workers/celery_app.py`, `backend/app/workers/tasks_ingestion.py`
- Modify: `backend/alembic/versions/0002_catalog_ingestion.py`
- Create: `backend/tests/unit/test_ingestion_service.py`, `backend/tests/integration/test_source_mysql.py`
- Modify: `backend/pyproject.toml` (`celery[redis]>=5.4`)

**Interfaces:**
- `SourceTable(name, columns)`; `SourceColumn(name, dtype, nullable, is_primary_key)`.
- `MySqlSource.list_tables() -> list[SourceTable]`; `get_columns(table)`; `extract(table, columns, watermark_column=None, watermark_value=None, limit=None) -> Iterator[list[dict]]`.
- `IngestionService.create_task(payload) -> IngestionTask`; `run_task(task_id, triggered_by) -> IngestionRun`; `run_incremental(task_id) -> IngestionRun`.
- Models: `ingestion_tasks`, `ingestion_runs`, `ingestion_watermarks`.
- Endpoints: `POST/GET /api/v1/ingestion/tasks`, `POST /api/v1/ingestion/tasks/{id}/run`, `GET /api/v1/ingestion/runs`.
- Celery task `ingestion.run_task`.

- [ ] **Step 1: Write the failing tests**

```python
def test_full_ingestion_batches_and_writes_ods(fake_source, fake_doris):
    service = IngestionService(fake_source, fake_doris, db_session)
    task = service.create_task(...)
    run = service.run_task(task.id, triggered_by="test")
    assert run.status == "succeeded"
    assert run.rows_written == 3
    assert fake_doris.streamed_tables == ["ods_project"]

def test_incremental_ingestion_advances_watermark(fake_source, fake_doris, db_session):
    ...
    assert watermark == "2026-11-30 10:00:00"
    # rerun with no new rows must write 0 rows
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/unit/test_ingestion_service.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement source adapter and ingestion service**

Extraction uses `SELECT ... WHERE watermark_column > :watermark ORDER BY watermark_column LIMIT :batch`; batch size 5,000. Mapping applies `trim`, type cast, null handling and dedup by primary key. ODS table is created via `build_ods_ddl` if missing. `ingestion_runs` records `rows_read`, `rows_written`, `error`, `log_ref`. Watermark advances only after a successful stream load; rerun with the same watermark is idempotent at the ODS table level.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/unit/test_ingestion_service.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/integrations/mysql_source.py backend/app/modules/ingestion backend/app/workers backend/alembic/versions/0002_catalog_ingestion.py backend/tests
git commit -m "feat: add MySQL full and incremental ingestion"
```

---

## Task 5: CSV/Excel File Ingestion

**Files:**
- Create: `backend/app/modules/ingestion/file_service.py`
- Modify: `backend/app/modules/ingestion/schemas.py`, `router.py`
- Create: `backend/tests/unit/test_file_ingestion.py`
- Modify: `backend/pyproject.toml` (`pandas>=2.2`, `openpyxl>=3.1`)

**Interfaces:**
- `FileSchema(columns: list[FileColumn], encoding: str, row_count: int)`.
- `infer_file_schema(data: bytes, filename: str) -> FileSchema` — UTF-8, UTF-8 BOM, GBK fallback; `.csv`, `.xlsx`, `.xls`.
- `FileService.upload(filename, data, content_type, uploaded_by) -> FileAsset`.
- `FileService.preview(file_id, limit=50) -> list[dict]`.
- `FileService.import_to_ods(file_id, mapping: dict[str, str], target_table: str) -> IngestionRun`.
- Endpoints: `POST /api/v1/ingestion/files`, `GET /api/v1/ingestion/files/{id}/preview`, `POST /api/v1/ingestion/files/{id}/import`.

- [ ] **Step 1: Write the failing tests**

```python
def test_infer_utf8_bom_csv():
    schema = infer_file_schema(b"\xef\xbb\xbfproject_code,name\nP1,Alpha\n", "a.csv")
    assert schema.columns[0].name == "project_code"
    assert schema.encoding in {"utf-8-sig", "utf-8"}

def test_infer_gbk_csv():
    schema = infer_file_schema("项目编码,名称\nP1,测试\n".encode("gbk"), "a.csv")
    assert schema.encoding == "gbk"
    assert schema.columns[0].name == "项目编码"

def test_import_csv_to_ods(local_store, fake_doris, db_session):
    ...
    assert run.rows_written == 2
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/unit/test_file_ingestion.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement file service**

Use `pandas.read_csv` with `encoding="utf-8-sig"` and fallback to `gbk`; `pandas.read_excel` with `openpyxl`. Infer `int`, `float`, `date`, `datetime`, `string` from non-null sample values. Store the original file via `ObjectStore` and persist `file_assets`. Import writes to the mapped ODS table via the same batch loader as Task 4.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/unit/test_file_ingestion.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/modules/ingestion/file_service.py backend/app/modules/ingestion/schemas.py backend/app/modules/ingestion/router.py backend/tests/unit/test_file_ingestion.py backend/pyproject.toml
git commit -m "feat: add CSV and Excel ingestion"
```

---

## Task 6: Warehouse Modeling, SQL Guard, ETL and Local Scheduler

**Files:**
- Create: `backend/app/integrations/sql_guard.py`
- Create: `backend/app/integrations/scheduler/__init__.py`, `base.py`, `local.py`
- Create: `backend/app/modules/warehouse/models.py`, `schemas.py`, `service.py`, `etl_service.py`, `router.py`, `__init__.py`
- Create: `backend/app/workers/tasks_etl.py`
- Create: `backend/alembic/versions/0003_warehouse_scheduler.py`
- Create: `backend/tests/unit/test_sql_guard.py`, `backend/tests/unit/test_warehouse_etl.py`

**Interfaces:**
- `validate_readonly(sql, allowed_tables) -> str` — returns normalized SQL; raises `SqlGuardError` for non-SELECT, multi-statement, non-allowlisted tables, or missing LIMIT (adds `LIMIT 200`).
- `validate_etl(sql) -> str` — allows exactly one `INSERT INTO <target> SELECT ...`; rejects DDL/DML/UPDATE/DELETE.
- `SchedulerAdapter` protocol: `publish(workflow) -> str`, `trigger(workflow_id, params) -> str`, `get_run(run_id)`, `get_logs(run_id)`, `pause(id)`, `resume(id)`, `backfill(id, start, end)`.
- `LocalSchedulerAdapter` persists workflows/runs in PostgreSQL and executes via Celery; dependency order is topological.
- Models: `warehouse_models`, `etl_tasks`, `scheduler_workflows`, `scheduler_runs`.
- Endpoints: `/api/v1/warehouse/models`, `/api/v1/warehouse/etl-tasks`, `/api/v1/scheduler/workflows`, `/api/v1/scheduler/runs`.

- [ ] **Step 1: Write the failing tests**

```python
def test_readonly_guard_rejects_ddl():
    with pytest.raises(SqlGuardError):
        validate_readonly("DROP TABLE dwd_project", {"dwd_project"})

def test_readonly_guard_adds_limit():
    assert validate_readonly("SELECT * FROM dwd_project", {"dwd_project"}).endswith("LIMIT 200")

def test_etl_guard_accepts_insert_select():
    validate_etl("INSERT INTO dws_project_monthly SELECT * FROM dwd_project")

def test_etl_guard_rejects_multi_statement():
    with pytest.raises(SqlGuardError):
        validate_etl("INSERT INTO a SELECT * FROM b; DROP TABLE b")

def test_local_scheduler_runs_dependencies_in_order():
    ...
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/unit/test_sql_guard.py tests/unit/test_warehouse_etl.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement guard, warehouse and scheduler**

Use `sqlglot.parse` to enforce one statement; use `sqlglot.exp` to classify. `WarehouseService` builds DDL for DWD/DWS/ADS and creates tables in Doris. `EtlService.publish` stores the task and calls `SchedulerAdapter.publish`; local runs are recorded in `scheduler_runs` with status/error/log. Celery task `etl.run_task`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/unit/test_sql_guard.py tests/unit/test_warehouse_etl.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/integrations/sql_guard.py backend/app/integrations/scheduler backend/app/modules/warehouse backend/app/workers/tasks_etl.py backend/alembic/versions/0003_warehouse_scheduler.py backend/tests
git commit -m "feat: add warehouse modeling, ETL and local scheduler"
```

---

## Task 7: Lineage, Metadata Catalog, Standards and Quality

**Files:**
- Create: `backend/app/integrations/lineage.py`
- Create: `backend/app/modules/catalog/lineage_service.py`
- Create: `backend/app/modules/governance/models.py`, `schemas.py`, `service.py`, `quality.py`, `router.py`, `__init__.py`
- Create: `backend/app/workers/tasks_quality.py`
- Create: `backend/alembic/versions/0004_governance_metrics_services.py`
- Create: `backend/tests/unit/test_lineage.py`, `backend/tests/unit/test_quality.py`

**Interfaces:**
- `LineageResult(tables: list[str], edges: list[LineageEdge])`; `parse_lineage(sql) -> LineageResult`.
- `LineageService.record(sql, job_id)`; `upstream(table, depth=3) -> Graph`; `downstream(table, depth=3) -> Graph`.
- `QualityRule` types: `not_null`, `unique`, `range`, `enum`, `regex`, `custom_sql`, `row_count`, `freshness`.
- `evaluate_rule(rule, doris) -> QualityResult(passed, failed_rows, total_rows, sample, error)`.
- Endpoints: `GET /api/v1/catalog/lineage/{table}`, `GET /api/v1/catalog/impact/{table}`; CRUD `/api/v1/quality/rules`, `POST /api/v1/quality/rules/{id}/run`, `GET /api/v1/quality/results`; CRUD `/api/v1/standards/dicts`.

- [ ] **Step 1: Write the failing tests**

```python
def test_lineage_resolves_cte_and_aliases():
    result = parse_lineage(
        "WITH p AS (SELECT project_id FROM ods_project) "
        "INSERT INTO dwd_project SELECT p.project_id FROM p JOIN ods_contract c ON c.project_id=p.project_id"
    )
    assert {"ods_project", "ods_contract", "dwd_project"} <= set(result.tables)

def test_not_null_rule_sql():
    rule = QualityRule(rule_type="not_null", table="dwd_project", column="project_id")
    assert "project_id IS NULL" in build_rule_sql(rule)

def test_quality_rule_failure_records_sample(fake_doris):
    result = evaluate_rule(rule, fake_doris)
    assert result.passed is False
    assert result.sample
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/unit/test_lineage.py tests/unit/test_quality.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement lineage and governance**

`parse_lineage` uses `sqlglot.parse_one` and walks `exp.Table` nodes; `INSERT INTO` targets are included. Persist edges with `ON CONFLICT` upsert. Quality SQL is built with identifier quoting; custom SQL must pass `validate_readonly`. Quality runs are async via Celery; results store sample rows (limit 10).

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/unit/test_lineage.py tests/unit/test_quality.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/integrations/lineage.py backend/app/modules/catalog/lineage_service.py backend/app/modules/governance backend/app/workers/tasks_quality.py backend/alembic/versions/0004_governance_metrics_services.py backend/tests
git commit -m "feat: add lineage, catalog and quality governance"
```

---

## Task 8: Metrics Platform and Lightweight Semantic Layer

**Files:**
- Create: `backend/app/modules/metrics/models.py`, `schemas.py`, `service.py`, `query.py`, `router.py`, `__init__.py`
- Create: `backend/tests/unit/test_metric_query.py`

**Interfaces:**
- `MetricCreate(code, name, type, description, formula, sql_template, source_tables, owner, dimensions)`.
- `MetricQueryService.query(metric_code, dimensions, filters, start, end) -> MetricResult`.
- `build_metric_sql(metric, dimensions, filters, start, end) -> tuple[str, dict]` — only allowlisted dimensions and parameterized filters.
- Endpoints: `POST/GET /api/v1/metrics`, `POST /api/v1/metrics/{code}/versions`, `POST /api/v1/metrics/{code}/query`.

- [ ] **Step 1: Write the failing tests**

```python
def test_metric_query_uses_semantic_dimensions():
    sql, params = build_metric_sql(metric, ["region_code"], {}, date(2026,1,1), date(2026,3,31))
    assert "region_code" in sql
    assert ":start_month" in sql

def test_metric_query_rejects_unknown_dimension():
    with pytest.raises(MetricQueryError):
        build_metric_sql(metric, ["region_code; DROP TABLE x"], {}, ...)

def test_metric_query_rejects_injection_filter():
    with pytest.raises(MetricQueryError):
        build_metric_sql(metric, ["region_code"], {"region_code": "x' OR 1=1 --"}, ...)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/unit/test_metric_query.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement metric models, query builder and API**

Metric SQL templates use named parameters (`:start_month`, `:end_month`, `:region_code`). Dimensions must exist in `dimensions` and be linked to the metric; filter values are always parameters, never interpolated. `MetricQueryService` runs the SQL through `validate_readonly` and `DorisClient.execute`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/unit/test_metric_query.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/modules/metrics backend/tests/unit/test_metric_query.py
git commit -m "feat: add metrics platform and semantic query layer"
```

---

## Task 9: Data Service Gateway and Preset Dashboard

**Files:**
- Create: `backend/app/modules/service_gateway/models.py`, `schemas.py`, `service.py`, `router.py`, `__init__.py`
- Create: `backend/app/modules/dashboard/models.py`, `schemas.py`, `service.py`, `router.py`, `__init__.py`
- Create: `backend/tests/unit/test_data_service.py`
- Modify: `backend/alembic/versions/0004_governance_metrics_services.py`

**Interfaces:**
- `DataApiCreate(name, code, type, metric_code, sql_template, cache_ttl, rate_limit_per_min)`.
- `invoke_api(code, params, api_key) -> DataApiResult`; API key hashed in `api_keys`, checked via `X-API-Key`.
- Rate limit with Redis `INCR` + `EXPIRE`; cache key `datapivot:api:{code}:{hash(params)}`.
- `DashboardService.project_ops(filters) -> DashboardResponse` with cards for 合同额、产值、营业收入、毛利率、回款率、在建/逾期项目数.
- Endpoints: `POST/GET /api/v1/data-apis`, `POST /api/v1/data-apis/{code}/invoke`, `GET /api/v1/data-apis/{code}/logs`, `GET /api/v1/dashboards/project-ops`.

- [ ] **Step 1: Write the failing tests**

```python
def test_api_key_required(client, published_api):
    assert client.post("/api/v1/data-apis/metric_collection_rate/invoke").status_code == 401

def test_rate_limit_returns_429(client, published_api, api_key, fake_redis):
    ...
    assert response.status_code == 429

def test_dashboard_returns_required_cards(client, admin_token, fake_doris):
    body = client.get("/api/v1/dashboards/project-ops", headers=...).json()
    assert {"contract_amount", "output_value", "revenue", "gross_margin", "collection_rate"} <= set(body["cards"])
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && uv run pytest tests/unit/test_data_service.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement gateway and dashboard**

Metric-mode APIs delegate to `MetricQueryService`; SQL-mode APIs must pass `validate_readonly`. Call logs record api/key/status/latency/rows/cache_hit. Dashboard widgets are seeded from `docs/data-model.md` §6 and query metrics through the same service.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && uv run pytest tests/unit/test_data_service.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/modules/service_gateway backend/app/modules/dashboard backend/alembic/versions/0004_governance_metrics_services.py backend/tests/unit/test_data_service.py
git commit -m "feat: add data service gateway and project operations dashboard"
```

---

## Task 10: M1 Frontend Pages and E2E Acceptance

**Files:**
- Create: `frontend/src/features/integration/IntegrationPage.tsx`
- Create: `frontend/src/features/warehouse/WarehousePage.tsx`, `SqlEditorPage.tsx`
- Create: `frontend/src/features/catalog/CatalogPage.tsx`, `LineagePage.tsx`
- Create: `frontend/src/features/quality/QualityPage.tsx`
- Create: `frontend/src/features/metrics/MetricsPage.tsx`, `MetricEditorPage.tsx`
- Create: `frontend/src/features/services/ServicesPage.tsx`
- Create: `frontend/src/features/dashboard/DashboardPage.tsx`
- Modify: `frontend/src/app/router.tsx`
- Create: `frontend/tests/e2e/m1.spec.ts`
- Create: `docs/runbooks/m1-verification.md`

**Interfaces:**
- Every page uses the generated OpenAPI client (`src/api/generated.ts`) and `apiFetch` for auth token injection.
- Required UI states: loading, empty, error, permission-denied.
- `DashboardPage` uses ECharts; `LineagePage` uses React Flow; `SqlEditorPage` uses CodeMirror 6.
- E2E: create a datasource + ingestion task, view ODS table, preview SQL, view lineage, quality result, metric preview, API invoke, dashboard.

- [ ] **Step 1: Write failing frontend tests**

```tsx
it("renders the metrics list and opens the editor", async () => {
  render(<MetricsPage />, { wrapper: TestProviders });
  await screen.findByText("回款率");
  await userEvent.click(screen.getByText("回款率"));
  expect(screen.getByLabelText("指标编码")).toHaveValue("collection_rate");
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && pnpm.cmd test --run src/features/metrics`
Expected: FAIL (page missing).

- [ ] **Step 3: Implement the M1 pages and wire routes**

Keep pages focused: list + drawer/editor + preview. Use the shared `DataTable`, `PageHeader`, `StatCard`, `MetricChart`, `LineageGraph` components from `docs/ui-pages.md`. Do not build drag-and-drop BI.

- [ ] **Step 4: Run tests and E2E**

Run: `cd frontend && pnpm.cmd test --run && pnpm.cmd exec playwright test --config=tests/playwright.config.ts tests/e2e/m1.spec.ts`
Expected: unit tests pass; E2E passes with local backend/MySQL/Doris.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/features frontend/src/app/router.tsx frontend/tests/e2e/m1.spec.ts docs/runbooks/m1-verification.md
git commit -m "feat: add M1 data platform pages and acceptance"
```

---

## Self-Review

**Spec coverage:**

- Source schema + seed: Task 1.
- Data source/catalog/object store: Task 2.
- Doris/ODS: Task 3.
- MySQL ingestion: Task 4.
- File ingestion: Task 5.
- Warehouse/SQL/ETL/scheduler: Task 6.
- Lineage/quality/standards: Task 7.
- Metrics/semantic layer: Task 8.
- Data services/dashboard: Task 9.
- Frontend + E2E: Task 10.

**Deferred:** M2 Agent runtime, M3 model gateway/RAG/Q&A, M4 DolphinScheduler, MinIO real-image integration until the user supplies `MINIO_IMAGE`.

**Open risk:** Doris Stream Load behavior and `sqlglot` dialect differences must be verified against Doris 3.1.4 before Task 3/6 are marked done; the integration tests are the gate.
